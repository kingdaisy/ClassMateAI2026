"""Controlled transport faults; these tests never call the real Gemini service."""

from contextlib import contextmanager
from types import SimpleNamespace

import pytest

from course_workflow import run_course_question
from course_workflow.fixtures import FixtureRetriever, load_evidence_pages
from course_workflow.models import GeminiModel, ModelServiceError
from course_workflow.schemas import EvidenceAssessment


class HttpFailure(Exception):
    def __init__(self, code):
        self.code = code
        super().__init__("SYNTHETIC_PRIVATE_TRANSPORT_DETAIL")


@pytest.fixture
def transport(monkeypatch):
    from google import genai

    state = {"outcomes": [], "calls": 0, "delays": []}

    @contextmanager
    def admitted(self, tokens):
        yield 0

    # Transport retry behavior only; real admission/cooldown tested separately.
    monkeypatch.setattr("course_workflow.rate_limits.RequestLimiter.attempt", admitted)

    class Client:
        def __init__(self, **kwargs):
            assert kwargs["http_options"].retry_options.attempts == 1
            self.models = self

        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def generate_content(self, **kwargs):
            state["calls"] += 1
            value = state["outcomes"].pop(0)
            if isinstance(value, Exception):
                raise value
            return SimpleNamespace(text=value, usage_metadata=None)

    monkeypatch.setattr(genai, "Client", Client)
    monkeypatch.setattr("course_workflow.models.load_local_env", lambda: None)
    monkeypatch.setenv("GEMINI_API_KEY", "synthetic-unit-test-key")
    # Patch the standard library sleep, regardless of the adapter's import style.
    monkeypatch.setattr("time.sleep", lambda delay: state["delays"].append(delay))
    return state


def complete(model):
    return model.complete(task="assess", system="policy", payload={}, schema=EvidenceAssessment)


@pytest.mark.parametrize("code", [500, 502, 503, 504])
def test_temporary_service_error_retries_and_can_recover(transport, code):
    transport["outcomes"] = [HttpFailure(code), '{"decision":"insufficient"}']
    reply = complete(GeminiModel("test-model"))
    assert transport["calls"] == 2
    assert transport["delays"] == [1.0]
    assert reply.transport_attempts[0]["http_status"] == code
    assert reply.transport_attempts[1]["status"] == "success"


def test_repeated_503_is_bounded_and_preserves_safe_diagnostics(transport):
    transport["outcomes"] = [HttpFailure(503)] * 3
    with pytest.raises(ModelServiceError) as caught:
        complete(GeminiModel("test-model"))
    assert transport["calls"] == 3
    assert transport["delays"] == [1.0, 2.0]
    assert caught.value.http_status == 503
    assert len(caught.value.transport_attempts) == 3
    assert "temporarily unavailable" in str(caught.value)
    assert "SYNTHETIC_PRIVATE" not in str(caught.value)


@pytest.mark.parametrize("code", [400, 401, 403, 404])
def test_auth_bad_request_model_access_and_quota_are_not_blindly_retried(transport, code):
    transport["outcomes"] = [HttpFailure(code)]
    with pytest.raises(ModelServiceError):
        complete(GeminiModel("test-model"))
    assert transport["calls"] == 1
    assert transport["delays"] == []


def test_429_retries_are_bounded_and_can_recover(transport):
    transport["outcomes"] = [HttpFailure(429), "{}"]
    reply = complete(GeminiModel("test-model"))
    assert transport["calls"] == 2
    assert reply.transport_attempts[0]["http_status"] == 429


def test_retry_notifications_contain_safe_status_attempt_and_delay(transport):
    transport["outcomes"] = [HttpFailure(503), "{}"]
    notices = []
    complete(GeminiModel("test-model", on_retry=notices.append))
    assert notices[0]["http_status"] == 503
    assert notices[0]["next_attempt"] == 2
    assert notices[0]["delay_seconds"] == 1.0
    assert "SYNTHETIC_PRIVATE" not in str(notices)


def test_exhausted_service_attempts_are_recorded_as_error_not_abstention(transport, tmp_path):
    import json

    transport["outcomes"] = [HttpFailure(503)] * 3
    path = tmp_path / "exhausted.jsonl"
    result = run_course_question(
        "What is clipping?",
        "test-corpus",
        retriever=FixtureRetriever(load_evidence_pages()[:1], "test-corpus"),
        model=GeminiModel("test-model"),
        log_path=path,
    )
    assert result.status == "error" and result.error_category == "model_error"
    assert transport["calls"] == 3  # No second workflow-level retry of a failed service call.
    record = json.loads(path.read_text())
    assert len(record["model_calls"][0]["transport_attempts"]) == 3
    assert record["model_calls"][0]["http_status"] == 503
    assert "SYNTHETIC_PRIVATE" not in path.read_text()


def test_recovered_service_attempts_are_saved_with_valid_assessment(transport, tmp_path):
    import json

    transport["outcomes"] = [
        HttpFailure(503),
        json.dumps(
            {
                "decision": "insufficient",
                "supporting_passage_ids": [],
                "explanation": "Scripted engineering output.",
                "missing_information": ["Relevant supporting source text."],
            }
        ),
    ]
    path = tmp_path / "recovered.jsonl"
    result = run_course_question(
        "Engineering input",
        "test-corpus",
        retriever=FixtureRetriever(load_evidence_pages()[:1], "test-corpus"),
        model=GeminiModel("test-model"),
        log_path=path,
    )
    assert result.status == "abstained"
    record = json.loads(path.read_text())
    assert [a["status"] for a in record["model_calls"][0]["transport_attempts"]] == [
        "error",
        "success",
    ]


def test_interactive_cli_displays_service_retry_and_real_graph_result(
    transport,
    tmp_path,
    monkeypatch,
    capsys,
):
    import json

    from course_workflow.cli import main

    transport["outcomes"] = [
        HttpFailure(503),
        json.dumps(
            {
                "decision": "insufficient",
                "supporting_passage_ids": [],
                "explanation": "Scripted engineering output.",
                "missing_information": ["Relevant supporting source text."],
            }
        ),
    ]
    inputs = iter(["What is clipping?", "/quit"])
    monkeypatch.setattr("builtins.input", lambda _: next(inputs))
    assert main(["chat", "--log", str(tmp_path / "terminal_retry.jsonl")]) == 0
    output = capsys.readouterr()
    assert "Gemini HTTP 503: retrying in 1s (attempt 2/3)" in output.err
    assert "Status: ABSTAINED" in output.out
    assert "SYNTHETIC_PRIVATE" not in output.err + output.out
