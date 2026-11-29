"""Provider contract, failure handling, and pacing; no paid/network requests."""

import json
from types import SimpleNamespace

import httpx
import pytest
from course_workflow import groq_model as groq
from course_workflow.agent import Action
from course_workflow.models import (
    ConfigurationError,
    ModelOutputError,
    ModelServiceError,
    create_live_model,
)
from pydantic import BaseModel


class Reply(BaseModel):
    ok: bool


def arguments():
    return dict(task="test", system="Return JSON.", payload={"input": "test"}, schema=Reply)


@pytest.fixture(autouse=True)
def credentials(monkeypatch):
    monkeypatch.setattr(groq, "load_local_env", lambda: None)
    monkeypatch.setenv("GROQ_API_KEY", "unit-test-secret")


def client(monkeypatch, handler):
    real = httpx.Client
    monkeypatch.setattr(
        groq.httpx, "Client", lambda **kw: real(transport=httpx.MockTransport(handler), **kw)
    )


def response(usage=30, finish="stop"):
    return httpx.Response(
        200,
        json={
            "choices": [
                {
                    "finish_reason": finish,
                    "message": {"content": '{"ok":true}', "reasoning": "not logged"},
                }
            ],
            "usage": {"prompt_tokens": 20, "completion_tokens": usage - 20, "total_tokens": usage},
        },
    )


def test_wire_schema_preserves_optional_arguments_and_constraints():
    original = Action.model_json_schema()
    args = arguments()
    args["schema"] = Action
    wire = groq.GroqModel()._body(**args)["response_format"]["json_schema"]["schema"]
    args = wire["$defs"]["ActionArguments"]
    assert args["additionalProperties"] is False
    assert "query" not in args.get("required", [])
    assert {"type": "null"} in args["properties"]["query"]["anyOf"]
    assert wire["$defs"]["Claim"]["properties"]["text"]["minLength"] == 1
    assert wire == original == Action.model_json_schema()


def test_gpt_oss_verdict_transport_accepts_deepeval_optional_reason():
    from deepeval.metrics.faithfulness.schema import Verdicts

    original = Verdicts.model_json_schema()
    args = {**arguments(), "task": "faithfulness_verdicts", "schema": Verdicts}
    body = groq.GroqModel("openai/gpt-oss-120b")._body(**args)
    assert body["response_format"] == {"type": "json_object"}
    assert (
        Verdicts.model_validate_json('{"verdicts":[{"verdict":"yes"}]}').verdicts[0].reason is None
    )
    with pytest.raises(ValueError):
        Verdicts.model_validate_json('{"verdicts":[{"verdict":"unknown"}]}')
    assert Verdicts.model_json_schema() == original
    assert not groq.GroqModel("other")._body(**args)["response_format"]["json_schema"]["strict"]


def test_transport_sends_groq_schema_and_normalizes_usage(monkeypatch):
    def handle(request):
        assert str(request.url) == "https://api.groq.com/openai/v1/chat/completions"
        body = json.loads(request.content)
        assert body["response_format"]["json_schema"]["strict"] is False
        assert body["reasoning_effort"] == "low"
        assert body["max_completion_tokens"] == 2048
        assert "unit-test-secret" not in request.content.decode()
        return response()

    client(monkeypatch, handle)
    model = groq.GroqModel("openai/gpt-oss-120b")
    model.before_call(**arguments())
    reply = model.complete(**arguments())
    assert json.loads(reply.text) == {"ok": True}
    assert reply.usage["total_token_count"] == 30
    assert len(model._reservations) == 1
    assert "not logged" not in reply.model_dump_json()


@pytest.mark.parametrize("code", [400, 401, 403, 429, 503])
def test_provider_errors_never_leak_body_or_retry(monkeypatch, code):
    count = []

    def handle(request):
        count.append(request)
        return httpx.Response(code, json={"error": "unit-test-secret"})

    client(monkeypatch, handle)
    with pytest.raises(ModelServiceError) as error:
        groq.GroqModel().complete(**arguments())
    assert error.value.http_status == code
    assert len(count) == 1 and "unit-test-secret" not in str(error.value)


def test_missing_key_makes_no_request(monkeypatch):
    client(monkeypatch, lambda request: pytest.fail("no request expected"))
    monkeypatch.delenv("GROQ_API_KEY")
    with pytest.raises(ConfigurationError, match="GROQ_API_KEY"):
        groq.GroqModel().complete(**arguments())


def test_large_estimate_reserves_an_empty_window_without_truncating_evidence(monkeypatch):
    now, sleeps, requests = [0.0], [], []

    def sleep(seconds):
        sleeps.append(seconds)
        now[0] += seconds

    monkeypatch.setattr(
        groq,
        "time",
        SimpleNamespace(monotonic=lambda: now[0], perf_counter=lambda: now[0], sleep=sleep),
    )

    def handle(request):
        requests.append(json.loads(request.content))
        return response()

    client(monkeypatch, handle)
    model = groq.GroqModel()
    model.complete(**arguments())
    large = arguments()
    large["payload"] = {"evidence": "Source evidence. " * 2000}
    model.before_call(**large)
    assert sleeps == [61]
    assert len(model._reservations) == 1 and model._reservations[0]["tokens"] == 7500
    model.complete(**large)
    assert json.loads(requests[-1]["messages"][1]["content"]) == large["payload"]
    assert requests[-1]["max_completion_tokens"] == 2048


def test_token_pacer_waits_for_window_and_updates_reported_usage(monkeypatch):
    now = [0.0]
    sleeps = []

    def sleep(seconds):
        sleeps.append(seconds)
        now[0] += seconds

    monkeypatch.setattr(
        groq,
        "time",
        SimpleNamespace(
            monotonic=lambda: now[0],
            perf_counter=lambda: now[0],
            sleep=sleep,
        ),
    )
    client(monkeypatch, lambda request: response(usage=7000))
    model = groq.GroqModel()
    model.complete(**arguments())
    model.complete(**arguments())
    assert sleeps == [61] and model.wait_seconds == 61
    assert len(model._reservations) == 1


def test_truncated_output_is_an_error(monkeypatch):
    client(monkeypatch, lambda request: response(finish="length"))
    with pytest.raises(ModelServiceError):
        groq.GroqModel().complete(**arguments())


def test_factory_selects_groq_without_gemini():
    assert isinstance(create_live_model("groq"), groq.GroqModel)
    with pytest.raises(ConfigurationError):
        create_live_model("unknown")


@pytest.mark.parametrize("code", ["tool_use_failed", "json_validate_failed"])
def test_generated_output_failure_is_repairable_without_hidden_retry(monkeypatch, code):
    calls = []

    def handle(request):
        calls.append(request)
        return httpx.Response(400, json={"error": {"code": code, "message": "unit-test-secret"}})

    client(monkeypatch, handle)
    with pytest.raises(ModelOutputError) as error:
        groq.GroqModel().complete(**arguments())
    assert len(calls) == 1 and error.value.provider_error_code == code
    assert "unit-test-secret" not in str(error.value)


def test_native_action_is_returned_for_controller_validation(monkeypatch):
    action = {
        "reason": "No evidence.",
        "summary": "Unavailable.",
        "question_parts": ["Find supporting evidence"],
    }

    def handle(request):
        body = json.loads(request.content)
        assert "response_format" not in body
        assert body["tool_choice"] == "required"
        assert body["parallel_tool_calls"] is False
        assert "Call exactly one advertised native function" in body["messages"][0]["content"]
        functions = {t["function"]["name"]: t["function"] for t in body["tools"]}
        assert set(functions) == {"search_course", "read_course", "submit_answer", "abstain"}
        assert "answer_text" in functions["submit_answer"]["parameters"]["required"]
        assert "summary" not in functions["abstain"]["parameters"]["required"]
        return httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "finish_reason": "tool_calls",
                        "message": {
                            "tool_calls": [
                                {
                                    "type": "function",
                                    "function": {
                                        "name": "abstain",
                                        "arguments": json.dumps(action),
                                    },
                                }
                            ]
                        },
                    }
                ]
            },
        )

    client(monkeypatch, handle)
    args = dict(task="agent_action", system="Choose an action.", payload={}, schema=Action)
    reply = groq.GroqModel().complete(**args)
    parsed = Action.model_validate_json(reply.text)
    assert parsed.action == "abstain" and parsed.arguments.reason == "No evidence."
    assert parsed.summary == "Unavailable." and parsed.question_parts == [
        "Find supporting evidence"
    ]


@pytest.mark.parametrize(
    "name,count", [("other_function", 1), ("search_web", 1), ("read_course", 2), ("read_course", 0)]
)
def test_unexpected_native_calls_are_rejected(monkeypatch, name, count):
    client(
        monkeypatch,
        lambda request: httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "finish_reason": "tool_calls",
                        "message": {
                            "tool_calls": [
                                {"type": "function", "function": {"name": name, "arguments": "{}"}}
                            ]
                            * count
                        },
                    }
                ]
            },
        ),
    )
    with pytest.raises(ModelServiceError):
        groq.GroqModel().complete(
            task="agent_action", system="Choose an action.", payload={}, schema=Action
        )


def test_read_course_uses_native_arguments_and_optional_metadata(monkeypatch):
    client(
        monkeypatch,
        lambda request: httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "finish_reason": "tool_calls",
                        "message": {
                            "tool_calls": [
                                {
                                    "type": "function",
                                    "function": {
                                        "name": "read_course",
                                        "arguments": json.dumps(
                                            {"document_id": "slides.pdf", "page_number": 8}
                                        ),
                                    },
                                }
                            ]
                        },
                    }
                ]
            },
        ),
    )
    reply = groq.GroqModel().complete(
        task="agent_action", system="Choose an action.", payload={}, schema=Action
    )
    parsed = Action.model_validate_json(reply.text)
    assert parsed.action == "read_course" and parsed.arguments.page_number == 8
    assert parsed.arguments.document_id == "slides.pdf"
    assert parsed.summary == "read_course" and parsed.question_parts == []


def test_optional_tools_follow_controller_availability():
    body = groq.GroqModel()._body(
        task="agent_action",
        system="Choose an action.",
        payload={"available": {"web": True, "calculator": False}},
        schema=Action,
    )
    functions = {t["function"]["name"]: t["function"] for t in body["tools"]}
    assert "read_web" in functions and "calculate" not in functions
    assert functions["search_web"]["parameters"]["properties"]["limit"]["maximum"] == 5


def test_native_minicheck_submission_contract():
    body = groq.GroqModel()._body(
        task="agent_action",
        system="Choose an action.",
        payload={"submission_format": "cited_claims"},
        schema=Action,
    )
    schema = next(
        t["function"]["parameters"]
        for t in body["tools"]
        if t["function"]["name"] == "submit_answer"
    )
    assert schema["required"] == ["claims"]
    assert "answer_text" not in schema["properties"]
    assert "cited_passage_ids" not in schema["properties"]
