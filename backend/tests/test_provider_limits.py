"""Offline provider contracts and persistent admission under controlled clocks."""

import json
import subprocess
import sys
from contextlib import contextmanager
from datetime import UTC, datetime
from email.utils import format_datetime
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest

from course_workflow.models import GroqModel, ModelServiceError, NvidiaModel, strict_wire_schema
from course_workflow.rate_limits import LocalQuotaError, RequestLimiter, retry_after
from course_workflow.schemas import EvidenceAssessment


def test_provider_quota_headers_are_recorded_without_sensitive_headers(monkeypatch):
    monkeypatch.setattr("course_workflow.models.load_local_env", lambda: None)
    monkeypatch.setenv("NVIDIA_API_KEY", "SYNTHETIC_SECRET")
    client_class = httpx.Client

    def handle(request):
        return httpx.Response(
            200,
            headers={
                "x-ratelimit-limit-requests": "40",
                "ratelimit-remaining": "39",
                "retry-after": "2",
                "set-cookie": "PRIVATE_COOKIE",
            },
            json={
                "choices": [{"message": {"content": "{}"}, "finish_reason": "stop"}],
                "usage": {"total_tokens": 2},
            },
        )

    monkeypatch.setattr(
        httpx, "Client", lambda **kw: client_class(transport=httpx.MockTransport(handle), **kw)
    )
    reply = NvidiaModel().complete(
        task="assess", system="policy", payload={}, schema=EvidenceAssessment
    )
    assert reply.transport_attempts[0]["rate_limit_headers"] == {
        "x-ratelimit-limit-requests": "40",
        "ratelimit-remaining": "39",
        "retry-after": "2",
    }
    assert "PRIVATE_COOKIE" not in json.dumps(reply.transport_attempts)


def test_deadline_preserves_previous_attempt_and_marks_wait_as_unsent(monkeypatch):
    monkeypatch.setattr("course_workflow.models.load_local_env", lambda: None)
    monkeypatch.setenv("NVIDIA_API_KEY", "SYNTHETIC_SECRET")
    monkeypatch.setattr("time.sleep", lambda seconds: None)
    model = NvidiaModel()
    admissions = [0]

    @contextmanager
    def admitted(tokens):
        admissions[0] += 1
        if admissions[0] == 2:
            raise TimeoutError("caller deadline during admission")
        yield 0

    monkeypatch.setattr(model.limiter, "attempt", admitted)
    sent = []

    def failed(*args):
        sent.append(1)
        raise httpx.ReadTimeout("synthetic timeout")

    monkeypatch.setattr(model, "_request", failed)
    with pytest.raises(TimeoutError) as error:
        model.complete(task="assess", system="policy", payload={}, schema=EvidenceAssessment)
    assert len(sent) == 1
    attempts = error.value.transport_attempts
    assert len(attempts) == 2
    assert attempts[0]["request_sent"] is True
    assert attempts[1]["request_sent"] is False


@pytest.fixture
def clock(monkeypatch):
    now = [1000.0]
    waits = []

    def sleep(seconds):
        waits.append(seconds)
        now[0] += seconds + 1e-6

    monkeypatch.setattr("time.time", lambda: now[0])
    monkeypatch.setattr("time.perf_counter", lambda: now[0])
    monkeypatch.setattr("time.sleep", sleep)
    return now, waits


def test_shared_state_spaces_instances_and_accounts_for_tokens(clock, monkeypatch):
    monkeypatch.setenv("GROQ_RPM", "60")
    monkeypatch.setenv("GROQ_TPM", "100")
    first, second = RequestLimiter("groq"), RequestLimiter("groq")
    with first.attempt(60):
        pass
    with second.attempt(60):
        pass
    assert sum(clock[1]) == pytest.approx(61)
    assert len(json.loads(first.path.read_text())["events"]) == 2


def test_rpm_applies_even_when_token_budget_has_room(clock, monkeypatch):
    monkeypatch.setenv("GROQ_RPM", "10")
    with RequestLimiter("groq").attempt(1):
        pass
    with RequestLimiter("groq").attempt(1):
        pass
    assert sum(clock[1]) == pytest.approx(6.3)
    # A different provider has its own independent allowance.
    with RequestLimiter("nvidia").attempt(1):
        pass
    assert len(clock[1]) == 1


def test_success_uses_measured_tokens_without_changing_admission_safety(clock, monkeypatch):
    monkeypatch.setenv("GROQ_TPM", "100")
    limiter = RequestLimiter("groq")
    with limiter.attempt(80):
        limiter.record_usage({"total_token_count": 20})
    with RequestLimiter("groq").attempt(80):
        pass
    assert sum(clock[1]) < 10
    assert [e[1] for e in json.loads(limiter.path.read_text())["events"]] == [20, 80]


def test_daily_limits_survive_restart_and_oversize_never_sends(clock, monkeypatch):
    monkeypatch.setenv("GROQ_RPD", "1")
    with RequestLimiter("groq").attempt(20):
        pass
    with pytest.raises(LocalQuotaError, match="daily"):
        with RequestLimiter("groq").attempt(20):
            pytest.fail("No request should be admitted")
    clock[0][0] += 86402
    with RequestLimiter("groq").attempt(20):
        pass
    with pytest.raises(LocalQuotaError, match="token budget"):
        with RequestLimiter("groq").attempt(1000000):
            pytest.fail("Oversized request admitted")


def test_daily_token_limit_counts_failed_reservations(clock, monkeypatch):
    monkeypatch.setenv("GROQ_TPD", "100")
    with pytest.raises(RuntimeError):
        with RequestLimiter("groq").attempt(60):
            raise RuntimeError("network failure")
    with pytest.raises(LocalQuotaError, match="daily"):
        with RequestLimiter("groq").attempt(60):
            pytest.fail("Daily token budget exceeded")


def test_retry_after_date_and_google_details(clock):
    date = format_datetime(datetime.fromtimestamp(1090, UTC), usegmt=True)
    exc = SimpleNamespace(response=SimpleNamespace(headers={"retry-after": date}))
    assert retry_after(exc) == 90
    exc = SimpleNamespace(details=[{"retryDelay": "120s"}])
    assert retry_after(exc) == 120
    exc = SimpleNamespace(details={"error": {"details": [{"retryDelay": "120s"}]}})
    assert retry_after(exc) == 120


@pytest.mark.parametrize("adapter", [GroqModel, NvidiaModel])
def test_wire_contract_and_429_retry_is_paced_across_instances(adapter, clock, monkeypatch):
    monkeypatch.setattr("course_workflow.models.load_local_env", lambda: None)
    monkeypatch.setenv(adapter.key_env, "SYNTHETIC_SECRET")
    monkeypatch.setenv(f"{adapter.provider.upper()}_TPM", "100000")
    requests = []
    client_class = httpx.Client

    def handle(request):
        requests.append((clock[0][0], request))
        if len(requests) == 1:
            return httpx.Response(429, headers={"retry-after": "90"}, json={"error": "quota"})
        return httpx.Response(
            200,
            json={
                "choices": [{"message": {"content": "{}"}}],
                "usage": {"prompt_tokens": 10, "completion_tokens": 2, "total_tokens": 12},
            },
        )

    monkeypatch.setattr(
        httpx, "Client", lambda **kw: client_class(transport=httpx.MockTransport(handle), **kw)
    )
    model = adapter("synthetic-model")
    reply = model.complete(
        task="assess", system="policy", payload={"question": "public"}, schema=EvidenceAssessment
    )
    assert len(requests) == 2
    assert requests[1][0] - requests[0][0] >= 90
    assert reply.usage["total_token_count"] == 12
    assert reply.transport_attempts[1]["client_throttle_wait_ms"] >= 89000
    assert reply.transport_attempts[0]["http_status"] == 429
    request = requests[1][1]
    body = json.loads(request.content)
    assert str(request.url) == adapter.endpoint
    assert request.headers["authorization"] == "Bearer SYNTHETIC_SECRET"
    assert body["model"] == "synthetic-model" and body["temperature"] == 0
    assert body["stream"] is False and body["max_tokens"] == 4096
    assert "not a native tool call" in body["messages"][0]["content"]
    assert ("response_format" in body) == adapter.json_mode
    if adapter.json_schema_mode:
        assert body["response_format"]["type"] == "json_schema"
        assert body["response_format"]["json_schema"]["strict"] is True
        assert body["response_format"]["json_schema"]["schema"] == strict_wire_schema(
            EvidenceAssessment
        )
    assert "SYNTHETIC_SECRET" not in model.limiter.path.read_text()


def test_terminal_auth_error_never_retries_or_leaks_body(clock, monkeypatch):
    monkeypatch.setattr("course_workflow.models.load_local_env", lambda: None)
    monkeypatch.setenv("GROQ_API_KEY", "SYNTHETIC_SECRET")
    calls = []

    def request(*args):
        calls.append(1)
        response = httpx.Response(
            401, request=httpx.Request("POST", GroqModel.endpoint), text="SYNTHETIC_SECRET"
        )
        response.raise_for_status()

    model = GroqModel()
    monkeypatch.setattr(model, "_request", request)
    with pytest.raises(ModelServiceError) as caught:
        model.complete(task="assess", system="policy", payload={}, schema=EvidenceAssessment)
    assert len(calls) == 1 and caught.value.http_status == 401
    assert "SYNTHETIC_SECRET" not in str(caught.value)


def test_strict_wire_schema_closes_objects_and_preserves_nullable_arguments():
    from course_workflow.agent import Action

    original = Action.model_json_schema()
    wire = strict_wire_schema(Action)
    assert set(wire["required"]) == set(wire["properties"])
    args = wire["$defs"]["ActionArguments"]
    assert set(args["required"]) == set(args["properties"])
    assert args["additionalProperties"] is False
    assert {"type": "null"} in args["properties"]["query"]["anyOf"]
    assert "default" not in args["properties"]["query"]
    assert original == Action.model_json_schema()


def test_groq_agent_declares_native_tools_and_preserves_runtime_validation(clock, monkeypatch):
    from course_workflow.agent import Action

    monkeypatch.setattr("course_workflow.models.load_local_env", lambda: None)
    monkeypatch.setenv("GROQ_API_KEY", "SYNTHETIC_SECRET")
    requests = []
    client_class = httpx.Client

    def handle(request):
        requests.append(json.loads(request.content))
        return httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "finish_reason": "tool_calls",
                        "message": {
                            "content": None,
                            "tool_calls": [
                                {
                                    "type": "function",
                                    "function": {
                                        "name": "search_course",
                                        "arguments": '{"query":"public query","limit":3}',
                                    },
                                }
                            ],
                        },
                    }
                ],
                "usage": {"total_tokens": 100},
            },
        )

    monkeypatch.setattr(
        httpx, "Client", lambda **kw: client_class(transport=httpx.MockTransport(handle), **kw)
    )
    model = GroqModel()
    model.max_output_tokens = 1024
    reply = model.complete(task="agent_action", system="agent policy", payload={}, schema=Action)
    parsed = Action.model_validate_json(reply.text)
    assert parsed.action == "search_course" and parsed.arguments.query == "public query"
    body = requests[0]
    assert body["tool_choice"] == "required" and body["parallel_tool_calls"] is False
    assert "response_format" not in body
    assert {tool["function"]["name"] for tool in body["tools"]} == {
        "search_course",
        "read_course",
        "search_web",
        "read_web",
        "calculate",
        "submit_answer",
        "abstain",
    }
    assert reply.transport_attempts[0]["wire_protocol"] == "native_tool_call"


def test_groq_error_diagnostics_redact_credentials(clock, monkeypatch):
    monkeypatch.setattr("course_workflow.models.load_local_env", lambda: None)
    monkeypatch.setenv("GROQ_API_KEY", "SYNTHETIC_SECRET")
    model = GroqModel()

    def reject(*args):
        response = httpx.Response(
            400,
            request=httpx.Request("POST", model.endpoint),
            json={"error": {"code": "tool_use_failed", "message": "Rejected SYNTHETIC_SECRET"}},
        )
        response.raise_for_status()

    monkeypatch.setattr(model, "_request", reject)
    with pytest.raises(ModelServiceError) as caught:
        model.complete(task="assess", system="policy", payload={}, schema=EvidenceAssessment)
    assert caught.value.transport_attempts[0]["api_error_code"] == "tool_use_failed"
    assert "SYNTHETIC_SECRET" not in json.dumps(caught.value.transport_attempts)
    assert len(caught.value.transport_attempts) == 1


def test_nvidia_flat_action_drops_only_known_inactive_wire_fields(monkeypatch):
    from course_workflow.agent import Action, SubmissionDraft

    monkeypatch.setattr("course_workflow.models.load_local_env", lambda: None)
    model = NvidiaModel()
    action = {
        "action": "submit_answer",
        "summary": "Submit supported answer",
        "arguments": {
            "query": "inactive search query",
            "limit": 3,
            "choice": "C",
            "claims": [{"text": "A fact", "evidence_ids": ["p1"]}],
        },
    }
    text = model.response_text({"content": json.dumps(action)}, Action)
    parsed = Action.model_validate_json(text)
    candidate = SubmissionDraft.model_validate(parsed.arguments.model_dump(exclude_none=True))
    assert candidate.claims[0].text == "A fact"
    assert candidate.choice == "C" and candidate.claims[0].evidence_ids == ["p1"]
    assert model._response_metadata["inactive_argument_fields_ignored"] == ["limit", "query"]
    assert json.loads(model._response_metadata["wire_text"]) == action
    action["arguments"]["unknown_field"] = "must not be silently removed"
    with pytest.raises(ValueError):
        Action.model_validate_json(model.response_text({"content": json.dumps(action)}, Action))


def test_nvidia_does_not_repair_truncated_json(monkeypatch):
    from course_workflow.agent import Action

    monkeypatch.setattr("course_workflow.models.load_local_env", lambda: None)
    raw = '{"action":"submit_answer","arguments":'
    assert NvidiaModel().response_text({"content": raw}, Action) == raw


def test_truncation_and_server_retries_share_one_three_attempt_cap(clock, monkeypatch):
    monkeypatch.setattr("course_workflow.models.load_local_env", lambda: None)
    monkeypatch.setenv("NVIDIA_API_KEY", "SYNTHETIC_SECRET")
    monkeypatch.setenv("NVIDIA_TPM", "100000")
    model = NvidiaModel()
    model.max_output_tokens = 1024
    model.max_output_token_ceiling = 4096
    limits = []

    def respond(*args):
        limits.append(model._current_output_tokens)
        model._response_metadata = {"finish_reason": "length" if len(limits) == 1 else "stop"}
        if len(limits) == 2:
            response = httpx.Response(503, request=httpx.Request("POST", model.endpoint))
            response.raise_for_status()
        return ('{"cut_off":' if len(limits) == 1 else "{}"), {"total_token_count": 12}

    monkeypatch.setattr(model, "_request", respond)
    reply = model.complete(task="assess", system="policy", payload={}, schema=EvidenceAssessment)
    assert limits == [1024, 2048, 2048]
    assert len(reply.transport_attempts) == 3
    assert reply.transport_attempts[0]["response_validation"] == "output_token_limit"
    assert reply.transport_attempts[0]["raw_text"] == '{"cut_off":'
    assert reply.transport_attempts[1]["http_status"] == 503


def test_repeated_malformed_json_never_escapes_as_a_success(clock, monkeypatch):
    monkeypatch.setattr("course_workflow.models.load_local_env", lambda: None)
    monkeypatch.setenv("NVIDIA_API_KEY", "SYNTHETIC_SECRET")
    monkeypatch.setenv("NVIDIA_TPM", "100000")
    model = NvidiaModel()
    model.max_output_tokens = 1024
    limits = []

    def respond(*args):
        limits.append(model._current_output_tokens)
        model._response_metadata = {"finish_reason": "stop"}
        return r'{"answer":"bad \lfloor escape"}', {"total_token_count": 12}

    monkeypatch.setattr(model, "_request", respond)
    with pytest.raises(ModelServiceError) as caught:
        model.complete(task="assess", system="policy", payload={}, schema=EvidenceAssessment)
    assert limits == [1024, 2048, 4096]
    assert len(caught.value.transport_attempts) == 3
    assert all(a["response_validation"] == "invalid_json" for a in caught.value.transport_attempts)


def test_process_lock_serializes_actual_inflight_requests(tmp_path, monkeypatch):
    monkeypatch.setenv("GROQ_RPM", "6000")
    monkeypatch.setenv("GROQ_TPM", "100000")
    log = tmp_path / "starts.jsonl"
    script = """
import json, sys, time
from course_workflow.rate_limits import RequestLimiter
with RequestLimiter('groq').attempt(1):
    with open(sys.argv[1], 'a') as f:
        f.write(json.dumps(['start', time.time()]) + '\\n')
    time.sleep(0.03)
    with open(sys.argv[1], 'a') as f:
        f.write(json.dumps(['end', time.time()]) + '\\n')
"""
    backend = Path(__file__).resolve().parents[1]
    processes = [
        subprocess.Popen(
            [sys.executable, "-c", script, str(log)],
            cwd=backend,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        for _ in range(3)
    ]
    for process in processes:
        _, stderr = process.communicate(timeout=10)
        assert process.returncode == 0, stderr.decode()
    events = [json.loads(line)[0] for line in log.read_text().splitlines()]
    assert events == ["start", "end"] * 3
