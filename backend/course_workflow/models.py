"""Rate-limited live providers and explicit scripted offline mode."""

import copy
import json
import os
import time
from collections.abc import Callable
from pathlib import Path

import httpx
from dotenv import load_dotenv

from .interfaces import ModelReply
from .rate_limits import LocalQuotaError, RequestLimiter, status_code, token_reservation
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


class ModelOutputError(RuntimeError):
    """A received response is incomplete; retry within the transport attempt cap."""


def strict_wire_schema(schema):
    """Groq strict decoding requires all properties required and closed objects.

    Optional action arguments are already nullable in the shared Pydantic schema.
    Non-null defaults (e.g. question_parts=[]) become required on the wire only.
    The local semantic/per-tool validators are unchanged.
    """
    result = copy.deepcopy(schema.model_json_schema())

    def visit(node):
        if isinstance(node, dict):
            node.pop("default", None)
            if node.get("type") == "object" and "properties" in node:
                node["required"] = list(node["properties"])
                node["additionalProperties"] = False
            for value in node.values():
                visit(value)
        elif isinstance(node, list):
            for value in node:
                visit(value)

    visit(result)
    return result


def load_local_env():
    """Only this explicit file; an exported environment variable takes precedence."""
    load_dotenv(BACKEND / ".env", override=False)


class GeminiModel:
    mode = "live-gemini"
    provider = "gemini"
    key_env = "GEMINI_API_KEY"
    default_model = "gemini-3.5-flash-lite"

    def __init__(
        self,
        model_id: str | None = None,
        timeout_ms: int = 45000,
        on_retry: Callable[[dict], None] | None = None,
    ):
        load_local_env()
        self.model_id = (
            model_id or os.getenv(f"{self.provider.upper()}_MODEL") or self.default_model
        )
        self.timeout_ms = timeout_ms
        self.max_service_attempts = 3
        self.service_retry_delays = (1.0, 2.0)
        self.on_retry = on_retry
        self.max_output_tokens = 4096
        self.max_output_token_ceiling = 4096
        self._response_metadata = {}
        self.limiter = RequestLimiter(self.provider)

    def _request(self, key, system, payload, schema):
        from google import genai
        from google.genai import types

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
                    max_output_tokens=self.max_output_tokens,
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
        return text, usage

    def complete(self, *, task, system, payload, schema):
        key = os.getenv(self.key_env)
        if not key or not key.strip():
            raise ConfigurationError(
                SETUP_MESSAGE
                if self.provider == "gemini"
                else f"{self.key_env} is missing. Add it to backend/.env."
            )
        attempts = []
        output_limit = self.max_output_tokens
        for attempt in range(1, min(self.max_service_attempts, 3) + 1):
            start = time.perf_counter()
            wait_ms = 0
            self._response_metadata = {}
            self._current_output_tokens = output_limit
            reservation = token_reservation(system, payload, schema, output_limit)
            request_started = False
            try:
                with self.limiter.attempt(reservation) as wait_ms:
                    request_started = True
                    text, usage = self._request(key, system, payload, schema)
                    self.limiter.record_usage(usage)
                if isinstance(self, OpenAICompatibleModel):
                    if self._response_metadata.get("finish_reason") == "length":
                        raise ModelOutputError("output_token_limit")
                    try:
                        json.loads(text)
                    except (json.JSONDecodeError, TypeError):
                        raise ModelOutputError("invalid_json") from None
            except (TimeoutError, KeyboardInterrupt) as exc:
                # Keep prior attempts; a started request may have reached the provider.
                elapsed_ms = round((time.perf_counter() - start) * 1000, 3)
                attempts.append(
                    {
                        "attempt": attempt,
                        "status": "interrupted",
                        "http_status": None,
                        "request_sent": request_started,
                        "request_outcome": "unknown" if request_started else "not_sent",
                        "latency_ms": max(0, elapsed_ms - wait_ms) if request_started else 0,
                        "client_throttle_wait_ms": wait_ms if request_started else elapsed_ms,
                        "output_token_limit": output_limit,
                    }
                )
                exc.transport_attempts = attempts
                exc.http_status = None
                raise
            except Exception as exc:
                # SDK errors can include URLs/headers: retain only safe numeric status/timing.
                code = status_code(exc)
                attempts.append(
                    {
                        "attempt": attempt,
                        "status": "error",
                        "http_status": code,
                        "request_sent": not isinstance(exc, LocalQuotaError),
                        "latency_ms": round((time.perf_counter() - start) * 1000 - wait_ms, 3),
                        "client_throttle_wait_ms": wait_ms,
                        "output_token_limit": output_limit,
                        **self._response_metadata,
                    }
                )
                if isinstance(exc, httpx.HTTPStatusError):
                    try:
                        detail = exc.response.json().get("error", {})
                        if isinstance(detail, dict):
                            attempts[-1]["api_error_code"] = str(detail.get("code", ""))[:100]
                            attempts[-1]["api_error_message"] = str(
                                detail.get("message", "")
                            ).replace(key, "[REDACTED]")[:500]
                    except (ValueError, AttributeError):
                        pass
                if isinstance(exc, ModelOutputError):
                    attempts[-1].update(response_validation=str(exc), usage=usage, raw_text=text)
                if isinstance(exc, LocalQuotaError):
                    attempts[-1]["local_block_reason"] = str(exc)
                transient = (
                    isinstance(exc, ModelOutputError)
                    or (code in (429, 500, 502, 503, 504) or isinstance(exc, httpx.TransportError))
                    and not isinstance(exc, LocalQuotaError)
                )
                if transient and attempt < min(self.max_service_attempts, 3):
                    if isinstance(exc, ModelOutputError):
                        output_limit = min(output_limit * 2, self.max_output_token_ceiling)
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
                if isinstance(exc, LocalQuotaError):
                    message = str(exc)
                elif isinstance(exc, ModelOutputError):
                    message = "Model returned incomplete or invalid JSON after the bounded attempts. See recorded finish reasons and output limits."
                elif transient:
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
                    message.replace("Gemini", self.provider.capitalize()),
                    http_status=code,
                    transport_attempts=attempts,
                ) from None
            attempts.append(
                {
                    "attempt": attempt,
                    "status": "success",
                    "request_sent": True,
                    "latency_ms": round((time.perf_counter() - start) * 1000 - wait_ms, 3),
                    "client_throttle_wait_ms": wait_ms,
                    "output_token_limit": output_limit,
                    **self._response_metadata,
                }
            )
            return ModelReply(text=text, usage=usage, transport_attempts=attempts)


class OpenAICompatibleModel(GeminiModel):
    """REST only: no hidden SDK retry loop or dependency on the OpenAI SDK."""

    json_mode = True
    json_schema_mode = False

    def configure_request(self, body, schema):
        if self.json_schema_mode:
            body["response_format"] = {
                "type": "json_schema",
                "json_schema": {
                    "name": schema.__name__,
                    "strict": True,
                    "schema": strict_wire_schema(schema),
                },
            }
        elif self.json_mode:
            body["response_format"] = {"type": "json_object"}

    def response_text(self, message, schema):
        return message.get("content") or ""

    def _request(self, key, system, payload, schema):
        policy = (
            system
            + "\nReturn one concise JSON object. Encode the chosen action as JSON data, not a native tool call. Do not repeat the question or observations."
        )
        if not self.json_schema_mode:
            policy += "\nJSON Schema:\n" + json.dumps(
                schema.model_json_schema(), ensure_ascii=False
            )
        body = {
            "model": self.model_id,
            "messages": [
                {"role": "system", "content": policy},
                {"role": "user", "content": json.dumps(payload, ensure_ascii=False)},
            ],
            "temperature": 0,
            "max_tokens": getattr(self, "_current_output_tokens", self.max_output_tokens),
            "stream": False,
        }
        self.configure_request(body, schema)
        with httpx.Client(timeout=self.timeout_ms / 1000, follow_redirects=False) as client:
            response = client.post(
                self.endpoint,
                headers={"Authorization": f"Bearer {key}"},
                json=body,
            )
            self._response_metadata["rate_limit_headers"] = {
                name.lower(): value
                for name, value in response.headers.items()
                if name.lower().startswith(("x-ratelimit-", "ratelimit-"))
                or name.lower() in ("retry-after", "ratelimit")
            }
            response.raise_for_status()
            data = response.json()
        self._response_metadata.update(finish_reason=data["choices"][0].get("finish_reason"))
        usage = data.get("usage") or {}
        # Normalize to Gemini's trace keys for existing resource reports.
        normalized = {
            target: usage[source]
            for source, target in (
                ("prompt_tokens", "prompt_token_count"),
                ("completion_tokens", "candidates_token_count"),
                ("total_tokens", "total_token_count"),
            )
            if isinstance(usage.get(source), int)
        }
        return self.response_text(data["choices"][0]["message"], schema), normalized or None


class GroqModel(OpenAICompatibleModel):
    provider = "groq"
    mode = "live-groq"
    key_env = "GROQ_API_KEY"
    default_model = "openai/gpt-oss-20b"
    endpoint = "https://api.groq.com/openai/v1/chat/completions"
    json_schema_mode = True

    def configure_request(self, body, schema):
        if schema.__name__ != "Action":
            return super().configure_request(body, schema)
        # GPT-OSS emits native tool calls for the agent policy. Advertise the
        # actual permitted tools rather than asking the gateway to forbid them.
        from .agent import Abstention, SubmissionDraft
        from .agent_tools import CalcArgs, PageArgs, SearchArgs, WebArgs

        argument_schemas = {
            "search_course": SearchArgs,
            "read_course": PageArgs,
            "search_web": WebArgs,
            "read_web": WebArgs,
            "calculate": CalcArgs,
            "submit_answer": SubmissionDraft,
            "abstain": Abstention,
        }
        body["messages"][0]["content"] = (
            body["messages"][0]["content"].split("\nReturn one concise JSON object.")[0]
            + "\nChoose exactly one of the supplied tools. Use concise arguments; do not repeat the question."
        )
        body["tools"] = [
            {
                "type": "function",
                "function": {
                    "name": name,
                    "description": f"Agent action: {name}",
                    "parameters": cls.model_json_schema(),
                },
            }
            for name, cls in argument_schemas.items()
        ]
        body["tool_choice"] = "required"
        body["parallel_tool_calls"] = False
        self._response_metadata["wire_protocol"] = "native_tool_call"

    def response_text(self, message, schema):
        if schema.__name__ != "Action":
            return super().response_text(message, schema)
        calls = message.get("tool_calls") or []
        if len(calls) != 1:
            # Preserve malformed/incomplete content for the shared bounded JSON
            # retry guard. Never execute a function from the provider response.
            return message.get("content") or ""
        function = calls[0]["function"]
        arguments = function.get("arguments") or "{}"
        try:
            arguments = json.loads(arguments) if isinstance(arguments, str) else arguments
        except json.JSONDecodeError:
            return ""
        # The existing Action and per-tool validators still check names, argument
        # fields, evidence IDs, and submissions before any tool is executed.
        return json.dumps(
            {
                "action": function["name"],
                "arguments": arguments,
                "summary": f"Native action: {function['name']}",
                "question_parts": [],
            },
            ensure_ascii=False,
        )


class NvidiaModel(OpenAICompatibleModel):
    provider = "nvidia"
    mode = "live-nvidia"
    key_env = "NVIDIA_API_KEY"
    default_model = "minimaxai/minimax-m3.1-flash"
    endpoint = "https://integrate.api.nvidia.com/v1/chat/completions"
    # Use constrained JSON schemas. This prevents invalid JSON escapes
    # without repairing model text or adding a second uncounted API request.
    json_schema_mode = True

    def configure_request(self, body, schema):
        super().configure_request(body, schema)
        if schema.__name__ == "Action":
            body["messages"][0]["content"] += (
                "\nPopulate only argument fields used by the selected action. Set every other "
                "argument field to null. Keep question_parts brief; do not copy the options."
            )

    def response_text(self, message, schema):
        text = super().response_text(message, schema)
        if schema.__name__ != "Action":
            return text
        from .agent import Abstention, ActionArguments, SubmissionDraft
        from .agent_tools import CalcArgs, PageArgs, SearchArgs, WebArgs

        tool_args = {
            "search_course": SearchArgs,
            "read_course": PageArgs,
            "search_web": WebArgs,
            "read_web": WebArgs,
            "calculate": CalcArgs,
            "submit_answer": SubmissionDraft,
            "abstain": Abstention,
        }
        try:
            action = json.loads(text)
        except (ValueError, TypeError):
            return text  # The bounded JSON retry guard handles it, never text repair.
        if not isinstance(action, dict) or action.get("action") not in tool_args:
            return text
        arguments = action.get("arguments")
        if not isinstance(arguments, dict):
            return text
        # The flat wire type contains fields for all tools. Project only known
        # inactive wire fields to null; active values and unknown keys are kept
        # unchanged for the existing strict tool/citation/submission validators.
        inactive = set(ActionArguments.model_fields) - set(tool_args[action["action"]].model_fields)
        ignored = sorted(k for k in inactive if arguments.get(k) is not None)
        if not ignored:
            return text
        for key in ignored:
            arguments[key] = None
        self._response_metadata.update(inactive_argument_fields_ignored=ignored, wire_text=text)
        return json.dumps(action, ensure_ascii=False)


PROVIDERS = {"gemini": GeminiModel, "groq": GroqModel, "nvidia": NvidiaModel}


def create_model(provider, model_id=None, **kwargs):
    if provider == "openai":
        from .openai_model import OpenAIModel

        return OpenAIModel(model_id, **kwargs)
    return PROVIDERS[provider](model_id, **kwargs)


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
