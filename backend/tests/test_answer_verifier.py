"""Real DeepEval metric + scripted model responses: engineering, not semantic accuracy."""

import signal

import pytest
from course_workflow.agent import Action, AgentConfig, hard_timeout, run_agent_question
from course_workflow.models import ConfigurationError, ModelServiceError
from course_workflow.verification import VerificationError, verification_text, verify_answer
from pydantic import ValidationError
from test_agent import Capture, Retriever, Scripted, action, passage, review, submit


def judgments(verdict="yes", claims=None):
    claims = claims if claims is not None else ["Clipping preserves direction."]
    return [
        {"truths": ["Gradient clipping rescales the gradient, preserving direction."]},
        {"claims": claims},
        {"verdicts": [{"verdict": verdict, "reason": "Scripted judgment."} for _ in claims]},
    ]


def agent_run(replies, **kwargs):
    model, recorder = Scripted(replies), Capture()
    result = run_agent_question(
        "Explain gradient clipping.",
        "test",
        retriever=Retriever(),
        model=model,
        recorder=recorder,
        **kwargs,
    )
    return result, recorder.record, model


def standalone(replies, threshold=1.0):
    calls = []
    replies = iter(replies)

    def call(task, policy, payload, schema):
        calls.append((task, payload))
        return schema.model_validate(next(replies))

    report = verify_answer(
        question="Explain clipping",
        answer="Clipping preserves direction. [chunk]",
        evidence=[passage("chunk")],
        threshold=threshold,
        model_id="scripted",
        call=call,
    )
    return report, calls


def test_real_metric_passes_before_existing_reviewer_and_records_all_calls():
    result, trace, model = agent_run(
        [
            action("search_course", query="clipping"),
            submit(),
            *judgments(),
            review(),
        ]
    )
    assert result["status"] == "answered"
    assert [c["task"] for c in trace["model_calls"]] == [
        "agent_action",
        "agent_action",
        "faithfulness_truths",
        "faithfulness_claims",
        "faithfulness_verdicts",
        "submission_review",
    ]
    check = trace["answer_verifications"][0]
    assert check["score"] == 1 and check["accepted"]
    assert check["package_version"] == "4.3.4"
    assert check["model_call_count"] == 3
    assert check["evidence_ids"] == ["chunk"]
    assert trace["system"] == "tool-agent-v2-deepeval"
    assert "Clipping preserves direction." in model.payloads[3]["payload"]["evaluation_prompt"]


def test_mcq_verifies_selected_option_and_all_explanation_without_letter_artifact():
    candidate = submit(text="Clipping preserves direction.")
    candidate["arguments"].update(
        choice="B", answer_text="Answer: B. Clipping preserves direction [chunk]."
    )
    result, trace, model = agent_run(
        [action("search_course", query="clipping"), candidate, *judgments(), review()],
        options={"A": "Clipping changes direction.", "B": "Clipping preserves direction."},
    )
    assert result["status"] == "answered" and result["choice"] == "B"
    checked = trace["answer_verifications"][0]["verified_output"]
    assert checked.startswith("Clipping preserves direction.\n\n")
    assert "Selected option:" not in checked
    assert "Answer: B" not in checked and "[chunk]" not in checked
    assert checked.endswith("Clipping preserves direction.")
    assert "Answer: B" not in model.payloads[3]["payload"]["evaluation_prompt"]
    assert model.payloads[-1]["payload"]["candidate"]["choice"] == "B"


def test_mcq_transform_keeps_wrong_option_and_unsupported_prose_visible():
    text = verification_text(
        "Answer: A. Unsupported additional claim. [chunk]",
        [passage("chunk")],
        choice="A",
        options={"A": "Clipping changes direction.", "B": "Clipping preserves direction."},
    )
    assert "Clipping changes direction." in text
    assert "Unsupported additional claim." in text


@pytest.mark.parametrize("verdict", ["no", "borderline"])
def test_rejected_or_ambiguous_claims_feed_back_and_agent_can_abstain(verdict):
    result, trace, model = agent_run(
        [
            action("search_course", query="clipping"),
            submit(),
            *judgments(verdict),
            action("abstain", reason="Cannot support the claim."),
        ]
    )
    assert result["status"] == "abstained"
    report = trace["answer_verifications"][0]
    assert report["score"] == 0 and not report["accepted"]
    assert not any(c["task"] == "submission_review" for c in trace["model_calls"])
    assert report in [
        o.get("answer_verification") for o in model.payloads[-1]["payload"]["observations"]
    ]


def test_rejected_answer_is_reverified_after_revision():
    result, trace, _ = agent_run(
        [
            action("search_course", query="clipping"),
            submit(),
            *judgments("no"),
            submit(),
            *judgments(),
            review(),
        ]
    )
    assert result["status"] == "answered"
    assert [r["status"] for r in trace["answer_verifications"]] == ["rejected", "passed"]


def test_existing_completeness_reviewer_can_reject_faithful_answer():
    result, trace, _ = agent_run(
        [
            action("search_course", query="clipping"),
            submit(),
            *judgments(),
            review(False),
            action("abstain", reason="Missing requested comparison."),
        ]
    )
    assert trace["answer_verifications"][0]["accepted"]
    assert result["status"] == "abstained"


def test_metric_uses_only_cited_evidence_and_extracts_full_answer():
    result, trace, model = agent_run(
        [
            action("search_course", query="clipping"),
            action("read_course", document_id="slides/deck.pdf", page_number=2),
            submit(),
            *judgments(),
            review(),
        ]
    )
    assert result["status"] == "answered"
    report = trace["answer_verifications"][0]
    assert report["evidence_ids"] == ["chunk"]
    assert len(trace["retrieved_passages"]) == 2
    # The legacy reviewer still sees uncited evidence for contradictions.
    assert model.payloads[-1]["payload"]["other_collected_evidence"][0]["passage_id"] == "page2"


def test_invalid_citation_never_reaches_deepeval():
    result, trace, _ = agent_run(
        [
            submit(("fabricated",)),
            action("abstain", reason="Missing source."),
        ]
    )
    assert result["status"] == "abstained"
    assert trace["answer_verifications"] == []


def test_verifier_subcalls_share_agent_budget():
    result, trace, _ = agent_run(
        [
            action("search_course", query="clipping"),
            submit(),
            *judgments(),
        ],
        config=AgentConfig(max_model_calls=4),
    )
    assert result["error_category"] == "budget_exhausted"
    assert len(trace["model_calls"]) == 4
    assert trace["answer_verifications"][0]["status"] == "error"


def test_last_rejected_submission_does_not_escape_submission_budget():
    result, trace, _ = agent_run(
        [
            action("search_course", query="clipping"),
            submit(),
            *judgments("no"),
        ],
        config=AgentConfig(max_submissions=1),
    )
    assert result["error_category"] == "budget_exhausted"
    assert len(trace["answer_verifications"]) == 1


def test_malformed_judge_response_is_error_not_abstention_or_approval():
    result, trace, _ = agent_run(
        [
            action("search_course", query="clipping"),
            submit(),
            {"invalid": "response"},
        ]
    )
    assert result["status"] == "error" and result["error_category"] == "verification_error"
    assert trace["answer_verifications"][0]["status"] == "error"
    assert result["answer_text"] == "verification_error"


def test_network_error_is_sanitized_and_never_silently_falls_back():
    def broken(*args):
        raise ModelServiceError("SECRET credential included in provider exception", http_status=503)

    with pytest.raises(VerificationError) as exc:
        verify_answer(
            question="Q",
            answer="A",
            evidence=[passage("chunk")],
            threshold=1,
            model_id="scripted",
            call=broken,
        )
    assert "SECRET" not in str(exc.value)


def test_empty_claims_never_pass_vacuously():
    report, calls = standalone(judgments(claims=[]))
    assert not report["accepted"] and report["status"] == "rejected"
    assert len(calls) == 2


def test_empty_source_truths_never_pass_even_with_yes_verdict():
    replies = judgments()
    replies[0] = {"truths": []}
    report, _ = standalone(replies)
    assert not report["accepted"]
    assert "No source facts" in report["feedback"]


def test_verifier_transport_error_is_recorded_without_sensitive_message():
    class Unavailable(Scripted):
        def complete(self, **kwargs):
            if kwargs["task"].startswith("faithfulness_"):
                raise ModelServiceError(
                    "SECRET provider response",
                    http_status=503,
                    transport_attempts=[{"attempt": 1, "http_status": 503}],
                )
            return super().complete(**kwargs)

    capture = Capture()
    result = run_agent_question(
        "Q",
        "test",
        retriever=Retriever(),
        recorder=capture,
        model=Unavailable([action("search_course", query="clipping"), submit()]),
    )
    assert result["error_category"] == "verification_error"
    failed_call = capture.record["model_calls"][-1]
    assert failed_call["http_status"] == 503 and len(failed_call["transport_attempts"]) == 1
    assert "SECRET" not in str(capture.record)


def test_mismatched_verdict_count_is_error():
    replies = judgments()
    replies[-1] = {"verdicts": []}
    with pytest.raises(VerificationError, match="mismatched"):
        standalone(replies)


def test_continuous_score_and_configured_threshold_use_builtin_metric():
    replies = judgments(claims=["Clipping rescales.", "Clipping preserves direction."])
    replies[-1]["verdicts"][1]["verdict"] = "borderline"
    report, _ = standalone(replies, threshold=0.75)
    assert report["score"] == 0.5 and not report["accepted"]
    report, _ = standalone(replies, threshold=0.5)
    assert report["score"] == 0.5 and report["accepted"]


@pytest.mark.parametrize("threshold", [0, -1, 1.1, float("nan"), float("inf")])
def test_invalid_threshold_rejected(threshold):
    with pytest.raises(ValidationError):
        AgentConfig(faithfulness_threshold=threshold)


def test_gemini_action_wire_schema_has_no_multi_object_union():
    schema = Action.model_json_schema()
    args = schema["$defs"]["ActionArguments"]
    assert args["type"] == "object" and "anyOf" not in args
    value = Action.model_validate(action("search_course", query="clipping"))
    assert value.arguments.model_dump(exclude_none=True) == {"query": "clipping"}


@pytest.mark.skipif(hasattr(signal, "SIGALRM"), reason="Windows platform guard")
def test_native_windows_deadlines_fail_with_actionable_configuration_error():
    with pytest.raises(ConfigurationError, match="Linux/macOS/WSL"):
        with hard_timeout(1):
            pytest.fail("must not run without enforceable deadlines")
