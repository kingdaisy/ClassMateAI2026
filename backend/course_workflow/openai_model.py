"""Live OpenAI-compatible model, same contract as GeminiModel.

The agent calls ``complete(task=..., system=..., payload=..., schema=...)`` and
expects a ``ModelReply`` whose ``text`` is a JSON object matching ``schema``.
Gemini gets that through ``response_json_schema``, which the service enforces:
across the archived 20- and 56-question runs not one Gemini reply failed
pydantic validation. OpenAI enforces a schema only in strict mode, and strict
mode refuses these schemas as written — they carry minLength/maxLength
throughout and leave optional fields out of ``required``. Sent non-strict, the
schema is a hint: gpt-4o-mini omitted a required field in 84% of its
submissions, mostly ``arguments.query`` and ``summary``. That is a property of
the adapter, not of the agent, and it would have made any comparison between
the two providers meaningless.

So ``_strictify`` rewrites the schema into the subset strict mode accepts:
every property listed in ``required``, originally-optional ones widened to
accept null, and the unsupported keywords dropped. The constraints are not
lost — pydantic still applies the real ones to the reply. Nulls are stripped
from the reply before validation so that a field the model was forced to emit
but had nothing to say about falls back to its pydantic default.

The system message carries nothing but the policy, as it does for Gemini.

Set OPENAI_API_KEY in the environment or in backend/.env. OPENAI_BASE_URL
switches to any OpenAI-compatible endpoint.
"""

import json
import os
import time
from collections.abc import Callable

import httpx

from .interfaces import ModelReply
from .models import ConfigurationError, ModelServiceError, load_local_env

SETUP_MESSAGE = (
    "OPENAI_API_KEY is missing. Set it in this terminal, or copy .env.example to "
    "backend/.env and add the key locally. Retry the live command. "
    "Use --model fake explicitly for offline engineering checks."
)

_FORMAT_RULE = (
    "\n\nReply with exactly one JSON object and nothing else: no prose, no code "
    "fence. It must validate against this JSON Schema, including every field "
    "listed in `required`:\n"
)

# OpenAI reports token usage under different names; map onto the fields the
# existing traces and resource tables already use.
_USAGE = {
    "prompt_tokens": "prompt_token_count",
    "completion_tokens": "candidates_token_count",
    "total_tokens": "total_token_count",
}


# Strict mode accepts a subset of JSON Schema; these carry no meaning there.
_DROP = (
    "minLength", "maxLength", "pattern", "format",
    "minimum", "maximum", "exclusiveMinimum", "exclusiveMaximum", "multipleOf",
    "minItems", "maxItems", "uniqueItems", "default", "examples",
)


def _strictify(node):
    """Rewrite a pydantic JSON Schema into what OpenAI strict mode accepts."""
    if isinstance(node, list):
        return [_strictify(x) for x in node]
    if not isinstance(node, dict):
        return node
    out = {k: _strictify(v) for k, v in node.items() if k not in _DROP}
    props = out.get("properties")
    if isinstance(props, dict):
        out["additionalProperties"] = False
        required = set(out.get("required", []))
        for name, spec in props.items():
            if name in required:
                continue
            # Strict mode requires every property in `required`, so widen the
            # ones that were optional to accept null instead.
            if isinstance(spec, dict) and "anyOf" in spec:
                if {"type": "null"} not in spec["anyOf"]:
                    spec["anyOf"] = spec["anyOf"] + [{"type": "null"}]
            else:
                props[name] = {"anyOf": [spec, {"type": "null"}]}
        out["required"] = list(props)
    return out


def _drop_nulls(value):
    """A field strict mode forced the model to emit, with nothing to say, comes
    back null; dropping it lets the pydantic default apply."""
    if isinstance(value, dict):
        return {k: _drop_nulls(v) for k, v in value.items() if v is not None}
    if isinstance(value, list):
        return [_drop_nulls(x) for x in value]
    return value


class OpenAIModel:
    mode = "live-openai"

    def __init__(
        self,
        model_id: str | None = None,
        timeout_ms: int = 45000,
        base_url: str | None = None,
        on_retry: Callable[[dict], None] | None = None,
        inline_schema: bool = False,
    ):
        load_local_env()
        self.model_id = model_id or os.getenv("OPENAI_MODEL") or "gpt-4o-mini"
        self.base_url = (
            base_url or os.getenv("OPENAI_BASE_URL") or "https://api.openai.com/v1"
        ).rstrip("/")
        self.timeout_ms = timeout_ms
        self.max_service_attempts = 3
        self.service_retry_delays = (1.0, 2.0)
        self.on_retry = on_retry
        # Normally False and flips once if the endpoint refuses the schema; see
        # complete(). Setting it up front forces the json_object path for the
        # whole run, which is what isolates the transport from the model: strict
        # mode rewrites the schema (_strictify), the inline path does not.
        self._inline_schema = inline_schema

    def complete(self, *, task, system, payload, schema):
        key = os.getenv("OPENAI_API_KEY")
        if not key or not key.strip():
            raise ConfigurationError(SETUP_MESSAGE)

        spec = schema.model_json_schema()
        user = {"role": "user", "content": json.dumps(payload, ensure_ascii=False)}
        # Preferred: the schema travels out of band, so `system` is exactly the
        # policy, as it is for Gemini.
        native = {
            "model": self.model_id,
            "temperature": 0,
            "max_tokens": 4096,
            "response_format": {
                "type": "json_schema",
                "json_schema": {
                    "name": schema.__name__.lower(),
                    "schema": _strictify(spec),
                    "strict": True,
                },
            },
            "messages": [{"role": "system", "content": system}, user],
        }
        # Fallback for endpoints that reject the schema outright.
        inline = {
            "model": self.model_id,
            "temperature": 0,
            "max_tokens": 4096,
            "response_format": {"type": "json_object"},
            "messages": [
                {
                    "role": "system",
                    "content": system
                    + _FORMAT_RULE
                    + json.dumps(spec, ensure_ascii=False),
                },
                user,
            ],
        }
        body = inline if self._inline_schema else native

        attempts = []
        for attempt in range(1, self.max_service_attempts + 2):
            start = time.perf_counter()
            code = None
            try:
                with httpx.Client(
                    timeout=self.timeout_ms / 1000, trust_env=False
                ) as client:
                    response = client.post(
                        self.base_url + "/chat/completions",
                        headers={"Authorization": f"Bearer {key.strip()}"},
                        json=body,
                    )
                code = response.status_code
                if code == 400 and not self._inline_schema:
                    # The endpoint will not take this schema; state it in the
                    # prompt instead and keep going. Recorded, not silent.
                    self._inline_schema = True
                    attempts.append(
                        {
                            "attempt": attempt,
                            "status": "schema_rejected_using_inline",
                            "http_status": 400,
                            "latency_ms": round((time.perf_counter() - start) * 1000, 3),
                        }
                    )
                    body = inline
                    continue
                response.raise_for_status()
                data = response.json()
                text = (data["choices"][0]["message"].get("content") or "").strip()
                if text and not self._inline_schema:
                    try:
                        text = json.dumps(
                            _drop_nulls(json.loads(text)), ensure_ascii=False
                        )
                    except ValueError:
                        pass  # let the caller's validator report it
                raw = data.get("usage") or {}
                usage = {
                    _USAGE[k]: v
                    for k, v in raw.items()
                    if k in _USAGE and isinstance(v, int)
                } or None
            except TimeoutError:
                # Preserve caller-enforced hard deadlines instead of retrying them.
                raise
            except Exception:
                # Responses can echo the prompt and headers: keep status and timing only.
                attempts.append(
                    {
                        "attempt": attempt,
                        "status": "error",
                        "http_status": code,
                        "latency_ms": round((time.perf_counter() - start) * 1000, 3),
                    }
                )
                transient = code in (408, 500, 502, 503, 504) or code is None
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
                raise ModelServiceError(
                    _message(code, attempt, self.max_service_attempts),
                    http_status=code,
                    transport_attempts=attempts,
                ) from None

            attempts.append(
                {
                    "attempt": attempt,
                    "status": "success",
                    "latency_ms": round((time.perf_counter() - start) * 1000, 3),
                }
            )
            return ModelReply(text=text, usage=usage, transport_attempts=attempts)

        raise ModelServiceError(
            "OpenAI returned no usable response.", transport_attempts=attempts
        )


def _message(code, attempt, limit):
    if code in (401, 403):
        return (
            f"OpenAI rejected authentication or access (HTTP {code}). "
            "Check OPENAI_API_KEY and that the key may use this model."
        )
    if code == 404:
        return (
            "OpenAI model or endpoint was not found (HTTP 404). "
            "Check the model id and OPENAI_BASE_URL."
        )
    if code == 429:
        return (
            "OpenAI rate limit or quota reached (HTTP 429). Slow the run down or "
            "check the account's usage limits."
        )
    if code in (402,):
        return (
            "OpenAI refused the request for billing reasons (HTTP 402). "
            "Check the account balance."
        )
    if code is None:
        return (
            f"OpenAI could not be reached after {attempt} attempts "
            "(connection or timeout). No offline fallback was used."
        )
    return (
        f"OpenAI is temporarily unavailable (HTTP {code}) after {attempt} of "
        f"{limit} attempts. Retry later. No offline fallback was used."
    )
