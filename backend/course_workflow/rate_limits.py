"""Persistent, process-shared admission control for local API callers (POSIX)."""

import fcntl
import json
import math
import os
import time
from contextlib import contextmanager
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from pathlib import Path


class LocalQuotaError(RuntimeError):
    """No request was sent; the configured budget cannot admit this request."""

    http_status = 429
    transport_attempts = []


def status_code(exc):
    for candidate in (
        getattr(exc, "code", None),
        getattr(exc, "status_code", None),
        getattr(exc, "http_status", None),
        getattr(getattr(exc, "response", None), "status_code", None),
    ):
        if isinstance(candidate, int):
            return candidate
    return None


def retry_after(exc, fallback=60):
    """Read numeric/date Retry-After or Google's structured RetryInfo, safely."""
    response = getattr(exc, "response", None)
    headers = getattr(response, "headers", None) or getattr(exc, "headers", {}) or {}
    value = headers.get("retry-after")
    try:
        seconds = float(value)
    except (TypeError, ValueError):
        try:
            seconds = parsedate_to_datetime(value).timestamp() - time.time()
        except (TypeError, ValueError, OverflowError):
            seconds = fallback
    details = getattr(exc, "details", None)
    if isinstance(details, dict):
        details = details.get("error", details)
        details = details.get("details", []) if isinstance(details, dict) else []
    if isinstance(details, list):
        for detail in details:
            if isinstance(detail, dict) and "retryDelay" in detail:
                try:
                    seconds = max(seconds, float(str(detail["retryDelay"]).rstrip("s")))
                except (TypeError, ValueError):
                    pass
    return max(1, seconds) if math.isfinite(seconds) else fallback


class RequestLimiter:
    """One in-flight request/provider; smooth RPM plus rolling TPM/RPD/TPD.

    Reserves a conservative estimate before sending, including failed attempts. Daily
    budgets use a rolling 24h window, so restarting a run cannot reset them.
    Provider-wide scope intentionally shares budget across models and keys.
    """

    def __init__(self, provider, *, state_dir=None):
        prefix = provider.upper()
        defaults = {
            "gemini": (10, 250000, 1000, 0),
            "groq": (20, 6000, 500, 100000),
            "nvidia": (35, 64000, 1000, 0),
        }[provider]
        values = []
        for name, default in zip(("RPM", "TPM", "RPD", "TPD"), defaults, strict=True):
            value = float(os.getenv(f"{prefix}_{name}", str(default)))
            if not math.isfinite(value) or value < 0 or (name in ("RPM", "TPM") and value == 0):
                raise ValueError(f"{prefix}_{name} must be positive (daily limits may be 0)")
            values.append(value)
        self.rpm, self.tpm, self.rpd, self.tpd = values
        self.interval = 60 / self.rpm * 1.05
        directory = Path(
            state_dir
            or os.getenv("API_RATE_LIMIT_DIR")
            or Path(__file__).resolve().parents[1] / ".rate-limits"
        )
        directory.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.path = directory / f"{provider}.json"

    @staticmethod
    def save(handle, state):
        # The separate lock inode stays stable even after an interrupted write.
        target = Path(handle)
        temp = target.with_suffix(f".{os.getpid()}.tmp")
        temp.write_text(json.dumps(state))
        os.chmod(temp, 0o600)
        temp.replace(target)

    def record_usage(self, usage):
        """Use server-reported total usage for a completed, successful request."""
        total = (usage or {}).get("total_token_count")
        if isinstance(total, int) and total > 0:
            self._reported_tokens = total

    @contextmanager
    def attempt(self, tokens):
        if tokens > self.tpm or (self.tpd and tokens > self.tpd):
            raise LocalQuotaError(
                "Request exceeds configured token budget; reduce context/output or set the "
                "provider TPM/TPD to your account's actual limit. No request sent."
            )
        started = time.perf_counter()
        with self.path.with_suffix(".lock").open("a+") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            state = json.loads(self.path.read_text()) if self.path.exists() else {}
            while True:
                now = time.time()
                events = [e for e in state.get("events", []) if e[0] > now - 86400 - 1]
                if (self.rpd and len(events) >= self.rpd) or (
                    self.tpd and sum(e[1] for e in events) + tokens > self.tpd
                ):
                    raise LocalQuotaError(
                        "Local rolling daily API budget reached. No request sent."
                    )
                recent = [e for e in events if e[0] > now - 61]
                delay = max(
                    0,
                    state.get("not_before", 0) - now,
                    state.get("last_start", 0) + self.interval - now,
                )
                used = sum(e[1] for e in recent)
                for stamp, amount in recent:
                    if used + tokens <= self.tpm:
                        break
                    delay = max(delay, stamp + 61 - now)
                    used -= amount
                if delay <= 0:
                    break
                time.sleep(delay)
            state.update(events=events + [[now, tokens]], last_start=now)
            self.save(self.path, state)
            wait_ms = round((time.perf_counter() - started) * 1000, 3)
            self._reported_tokens = None
            try:
                yield wait_ms
            except Exception as exc:
                code = status_code(exc)
                if code in (429, 500, 502, 503, 504):
                    delay = retry_after(exc, fallback=60 if code == 429 else 5)
                    state["not_before"] = max(state.get("not_before", 0), time.time() + delay)
                    state["cooldown_updated_at"] = datetime.now(UTC).isoformat()
                    self.save(self.path, state)
                raise
            else:
                if self._reported_tokens is not None:
                    state["events"][-1][1] = self._reported_tokens
                    self.save(self.path, state)


def token_reservation(system, payload, schema, max_output_tokens):
    # English course-material estimate: ~3 UTF-8 bytes/token plus framing and the
    # full output allowance. Tokenizers differ: this is NOT an exact bound. Shared
    # 429 cooldown/retry remains necessary. Do not refund failures/unused output.
    content = (
        system + json.dumps(payload, ensure_ascii=False) + json.dumps(schema.model_json_schema())
    )
    return math.ceil(len(content.encode("utf-8")) / 3) + 512 + max_output_tokens
