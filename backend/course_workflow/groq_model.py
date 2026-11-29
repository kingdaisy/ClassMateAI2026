"""Groq structured output adapter with bounded, single-worker free-tier pacing."""

import json
import math
import os
import time

import httpx

from .interfaces import ModelReply
from .models import ConfigurationError, ModelOutputError, ModelServiceError, load_local_env


class GroqModel:
    mode = "live-groq"

    def __init__(self, model_id=None, timeout_ms=30000, tokens_per_minute=7500):
        load_local_env()
        self.model_id = model_id or os.getenv("GROQ_MODEL") or "openai/gpt-oss-120b"
        self.timeout_ms = timeout_ms
        self.max_service_attempts = 1
        self.max_completion_tokens = 2048
        self.tokens_per_minute = tokens_per_minute
        self.wait_seconds = 0.0
        self._reservations = []
        self._prepared = None

    def _body(self, *, task, system, payload, schema):
        body = {
            "model": self.model_id,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": json.dumps(payload, ensure_ascii=False)},
            ],
            "temperature": 0,
            "reasoning_effort": "low",
            "max_completion_tokens": self.max_completion_tokens,
            "response_format": {
                "type": "json_schema",
                "json_schema": {
                    "name": schema.__name__,
                    # Preserve tool-specific optional arguments. The controller validates
                    # every response with this original Pydantic schema before acting.
                    "strict": False,
                    "schema": schema.model_json_schema(),
                },
            },
        }
        if task == "faithfulness_verdicts" and self.model_id in {
            "openai/gpt-oss-120b",
            "openai/gpt-oss-20b",
        }:
            # DeepEval's own template omits reason on positive verdicts. Groq's
            # strict wire schema rejected such valid generations with HTTP 400.
            # Validate the JSON with DeepEval's original Verdicts in the caller.
            body["response_format"] = {"type": "json_object"}
            body["messages"][0]["content"] += (
                ' Return a JSON object with a "verdicts" array in claim order. '
                'Each object has "verdict" equal to "yes", "no", or "borderline". '
                'For "no" and "borderline", include a string "reason".'
            )
        if task == "agent_action":
            from .agent import Abstention, CitedClaims, Submission
            from .agent_tools import CalcArgs, PageArgs, SearchArgs, WebArgs

            argument_schemas = {
                "search_course": SearchArgs,
                "read_course": PageArgs,
                "submit_answer": CitedClaims
                if payload.get("submission_format") == "cited_claims"
                else Submission,
                "abstain": Abstention,
            }
            available = payload.get("available", {})
            if available.get("web"):
                argument_schemas.update(search_web=SearchArgs, read_web=WebArgs)
            if available.get("calculator"):
                argument_schemas["calculate"] = CalcArgs
            metadata = schema.model_json_schema()["properties"]
            functions = []
            for name, arguments in argument_schemas.items():
                parameters = arguments.model_json_schema()
                if name == "search_web":
                    parameters["properties"]["limit"].update(maximum=5, default=5)
                # Optional planning metadata; the original question remains authoritative.
                for field in ("summary", "question_parts"):
                    parameters["properties"][field] = metadata[field]
                functions.append(
                    {
                        "type": "function",
                        "function": {
                            "name": name,
                            "description": f"Select {name} for the local controller to validate.",
                            "parameters": parameters,
                        },
                    }
                )
            # The service selects a tool; execution remains entirely in our controller.
            body.pop("response_format")
            body["messages"][0]["content"] += (
                "\nTRANSPORT: Call exactly one advertised native function. Put tool arguments "
                "directly in that function's parameters, following its declared schema. "
                "You may include summary and question_parts as optional planning metadata. "
                "The local controller validates and executes the selected action."
            )
            body["tools"] = functions
            body["tool_choice"] = "required"
            body["parallel_tool_calls"] = False
        return body

    def before_call(self, **kwargs):
        """Called outside the agent's per-call timer, inside its total question deadline."""
        if not os.getenv("GROQ_API_KEY", "").strip():
            raise ConfigurationError("Set GROQ_API_KEY in backend/.env")
        body = self._body(**kwargs)
        signature = json.dumps(body, ensure_ascii=False, sort_keys=True)
        # This byte estimate is only for pacing, not an authoritative request-size gate.
        # A large estimate reserves the entire window and runs alone; the provider still
        # enforces real token limits. Never truncate evidence to fit a rough estimate.
        estimate = min(
            self.tokens_per_minute,
            math.ceil(len(signature.encode("utf-8")) / 3) + self.max_completion_tokens,
        )
        started = time.perf_counter()
        try:
            while True:
                now = time.monotonic()
                self._reservations = [r for r in self._reservations if now - r["at"] < 61]
                if (
                    sum(r["tokens"] for r in self._reservations) + estimate
                    <= self.tokens_per_minute
                ):
                    break
                time.sleep(max(0.01, 61 - (now - self._reservations[0]["at"])))
        finally:
            self.wait_seconds += time.perf_counter() - started
        reservation = {"at": time.monotonic(), "tokens": estimate}
        self._reservations.append(reservation)
        self._prepared = (signature, body, reservation)

    def complete(self, **kwargs):
        signature = json.dumps(self._body(**kwargs), ensure_ascii=False, sort_keys=True)
        if self._prepared is None or self._prepared[0] != signature:
            self.before_call(**kwargs)
        _, body, reservation = self._prepared
        self._prepared = None
        start = time.perf_counter()
        try:
            with httpx.Client(timeout=self.timeout_ms / 1000) as client:
                response = client.post(
                    "https://api.groq.com/openai/v1/chat/completions",
                    headers={"Authorization": "Bearer " + os.environ["GROQ_API_KEY"]},
                    json=body,
                )
                response.raise_for_status()
            data = response.json()
            choice = data["choices"][0]
            if "tools" in body:
                calls = choice["message"].get("tool_calls") or []
                names = {tool["function"]["name"] for tool in body["tools"]}
                if (
                    choice.get("finish_reason") != "tool_calls"
                    or len(calls) != 1
                    or calls[0].get("type") != "function"
                    or calls[0].get("function", {}).get("name") not in names
                ):
                    raise ValueError("Expected exactly one advertised function result")
                function = calls[0]["function"]
                arguments = json.loads(function["arguments"])
                text = json.dumps(
                    {
                        "action": function["name"],
                        "summary": arguments.pop("summary", function["name"]),
                        "question_parts": arguments.pop("question_parts", []),
                        "arguments": arguments,
                    },
                    ensure_ascii=False,
                )
            else:
                if choice.get("finish_reason") != "stop":
                    raise ValueError("Incomplete structured response")
                text = choice["message"].get("content")
            if not isinstance(text, str) or not text.strip():
                raise ValueError("Incomplete structured response")
            raw_usage = data.get("usage") or {}
            usage = {
                target: raw_usage[source]
                for source, target in (
                    ("prompt_tokens", "prompt_token_count"),
                    ("completion_tokens", "candidates_token_count"),
                    ("total_tokens", "total_token_count"),
                )
                if isinstance(raw_usage.get(source), int) and raw_usage[source] >= 0
            }
            if usage.get("total_token_count"):
                reservation["tokens"] = usage["total_token_count"]
            attempt = {
                "attempt": 1,
                "status": "success",
                "latency_ms": round((time.perf_counter() - start) * 1000, 3),
            }
            return ModelReply(text=text, usage=usage or None, transport_attempts=[attempt])
        except TimeoutError:
            raise
        except Exception as exc:
            code = exc.response.status_code if isinstance(exc, httpx.HTTPStatusError) else None
            attempt = {
                "attempt": 1,
                "status": "error",
                "http_status": code,
                "latency_ms": round((time.perf_counter() - start) * 1000, 3),
            }
            provider_code = None
            if code == 400:
                try:
                    provider_code = (exc.response.json().get("error") or {}).get("code")
                except (ValueError, AttributeError):
                    pass
            if provider_code in ("tool_use_failed", "json_validate_failed"):
                raise ModelOutputError(
                    http_status=code,
                    provider_error_code=provider_code,
                    transport_attempts=[attempt],
                ) from None
            suffix = f" (HTTP {code})" if code is not None else ""
            # Never propagate provider bodies, request headers, or exception text.
            raise ModelServiceError(
                "Groq request failed" + suffix, http_status=code, transport_attempts=[attempt]
            ) from None
