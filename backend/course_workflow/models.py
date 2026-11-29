"""Explicit live Gemini and scripted offline modes. No automatic fake fallback."""

import json
import os
import time
from collections.abc import Callable
from pathlib import Path

from dotenv import load_dotenv

from .interfaces import ModelReply
from .schemas import Decision

BACKEND = Path(__file__).resolve().parents[1]
SETUP_MESSAGE = (
    "GEMINI_API_KEY is missing. Set it in this terminal, or copy .env.example to "
    f"{BACKEND / '.env'} and add the key locally. Retry the live command. "
    "Use --model fake explicitly for offline engineering checks."
)


class ConfigurationError(RuntimeError):
    pass


class ModelServiceError(RuntimeError):
    def __init__(self, message, *, http_status=None, transport_attempts=None):
        super().__init__(message)
        self.http_status = http_status
        self.transport_attempts = transport_attempts or []


class ModelOutputError(ValueError):
    """Provider rejected generated output; the controller may repair within its budget."""

    def __init__(self, *, http_status, provider_error_code, transport_attempts):
        super().__init__("Provider generated invalid structured output; follow the response schema")
        self.http_status = http_status
        self.provider_error_code = provider_error_code
        self.transport_attempts = transport_attempts


def load_local_env():
    """Only this explicit file; an exported environment variable takes precedence."""
    load_dotenv(BACKEND / ".env", override=False)


def create_live_model(provider="gemini", model_id=None, timeout_ms=30000):
    if provider == "gemini":
        return GeminiModel(model_id, timeout_ms=timeout_ms)
    if provider == "groq":
        from .groq_model import GroqModel

        return GroqModel(model_id, timeout_ms=timeout_ms)
    raise ConfigurationError(f"Unknown model provider: {provider}")


class GeminiModel:
    mode = "live-gemini"

    def __init__(
        self,
        model_id: str | None = None,
        timeout_ms: int = 45000,
        on_retry: Callable[[dict], None] | None = None,
    ):
        load_local_env()
        self.model_id = model_id or os.getenv("GEMINI_MODEL") or "gemini-3.8-flash"
        self.timeout_ms = timeout_ms
        self.max_service_attempts = 3
        self.service_retry_delays = (1.0, 2.0)
        self.on_retry = on_retry

    def complete(self, *, task, system, payload, schema):
        key = os.getenv("GEMINI_API_KEY")
        if not key or not key.strip():
            raise ConfigurationError(SETUP_MESSAGE)
        from google import genai
        from google.genai import types

        attempts = []
        for attempt in range(1, self.max_service_attempts + 1):
            start = time.perf_counter()
            try:
                # Explicit key/endpoint; SDK retries off to avoid nested retry loops.
                with genai.Client(
                    api_key=key,
                    enterprise=False,
                    http_options=types.HttpOptions(
                        timeout=self.timeout_ms,
                        retry_options=types.HttpRetryOptions(attempts=1),
                    ),
                ) as client:
                    response = client.models.generate_content(
                        model=self.model_id,
                        contents=json.dumps(payload, ensure_ascii=False),
                        config=types.GenerateContentConfig(
                            system_instruction=system,
                            response_mime_type="application/json",
                            response_json_schema=schema.model_json_schema(),
                            temperature=0,
                            max_output_tokens=4096,
                        ),
                    )
                usage = None
                if response.usage_metadata is not None:
                    fields = (
                        "prompt_token_count",
                        "candidates_token_count",
                        "total_token_count",
                        "thoughts_token_count",
                        "cached_content_token_count",
                    )
                    usage = {
                        f: getattr(response.usage_metadata, f)
                        for f in fields
                        if isinstance(getattr(response.usage_metadata, f, None), int)
                    } or None
                text = response.text or ""
            except TimeoutError:
                # Preserve caller-enforced hard deadlines instead of retrying/wrapping them.
                raise
            except Exception as exc:
                # SDK errors can include URLs/headers: retain only safe numeric status/timing.
                code = getattr(exc, "code", None)
                code = code if isinstance(code, int) else None
                attempts.append(
                    {
                        "attempt": attempt,
                        "status": "error",
                        "http_status": code,
                        "latency_ms": round((time.perf_counter() - start) * 1000, 3),
                    }
                )
                transient = code in (500, 502, 503, 504)
                if transient and attempt < self.max_service_attempts:
                    delay = self.service_retry_delays[attempt - 1]
                    attempts[-1]["retry_delay_seconds"] = delay
                    if self.on_retry is not None:
                        self.on_retry(
                            {
                                "http_status": code,
                                "next_attempt": attempt + 1,
                                "max_attempts": self.max_service_attempts,
                                "delay_seconds": delay,
                            }
                        )
                    time.sleep(delay)
                    continue
                if transient:
                    message = (
                        f"Gemini is temporarily unavailable (HTTP {code}) after {attempt} "
                        "attempts. Retry later or explicitly select another available live "
                        "model with --model-id. No offline fallback was used."
                    )
                elif code in (401, 403):
                    message = f"Gemini rejected authentication or access (HTTP {code}). Check your key and project permissions."
                elif code == 404:
                    message = "Gemini model or endpoint was not found (HTTP 404). Check --model-id and model access."
                elif code == 429:
                    message = "Gemini rate or quota limit reached (HTTP 429). Check usage limits before retrying."
                else:
                    suffix = f" (HTTP {code})" if code is not None else ""
                    message = f"Gemini request failed{suffix}. Check configuration and connectivity; no offline fallback was used."
                raise ModelServiceError(
                    message, http_status=code, transport_attempts=attempts
                ) from None
            attempts.append(
                {
                    "attempt": attempt,
                    "status": "success",
                    "latency_ms": round((time.perf_counter() - start) * 1000, 3),
                }
            )
            return ModelReply(text=text, usage=usage, transport_attempts=attempts)


class FakeModel:
    """Operator-scripted branch decision + extractive placeholder, NOT an LLM judge.

    The same configured decision applies to every input. No question-ID rules,
    gold answers, knowledge fallback, or claims of semantic evaluation.
    """

    mode = "fake"

    def __init__(self, decision: Decision = "insufficient"):
        self.decision = decision
        self.model_id = f"fake-extractive-v1:{decision}"

    def complete(self, *, task, system, payload, schema):
        passages = payload["passages"]
        if task == "assess":
            data = dict(
                decision=self.decision,
                supporting_passage_ids=[p["passage_id"] for p in passages]
                if self.decision == "sufficient"
                else [],
                explanation="OFFLINE: operator-scripted decision; evidence was not assessed.",
                missing_information=[]
                if self.decision == "sufficient"
                else ["A live evidence assessment or human source review is needed."],
            )
        else:
            excerpts = [f"Source excerpt:\n{p['text']}\n[{p['passage_id']}]" for p in passages]
            data = dict(
                answer_text="OFFLINE PLACEHOLDER: source excerpts, not a generated answer.\n\n"
                + "\n\n".join(excerpts),
                cited_passage_ids=[p["passage_id"] for p in passages],
            )
        return ModelReply(text=json.dumps(data, ensure_ascii=False))
