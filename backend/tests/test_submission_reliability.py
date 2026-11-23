"""Regression checks for submission delivery; scripted models are not quality evidence."""

import pytest
from test_agent import action, passage, run

from course_workflow import agent


def decision(status="none_found", **changes):
    return dict(
        addresses_original_question=True,
        claims_supported=True,
        course_authority_respected=True,
        contradiction_status=status,
        blocking_issues=[],
        suggestions=["Optional: add a longer example."],
        feedback="The answer is complete and supported.",
        **changes,
    )


def draft(ids=("chunk",), text="Clipping preserves direction.", choice=None):
    return dict(choice=choice, claims=[dict(text=text, evidence_ids=list(ids))])


def test_claims_render_without_model_written_inline_citations():
    result, trace, _ = run(
        [
            action("search_course", query="clipping"),
            action("submit_answer", **draft()),
            decision(),
        ]
    )
    assert result["status"] == "answered"
    assert result["answer_text"] == "Clipping preserves direction. [chunk]"
    assert trace["tool_observations"][-1]["accepted"] is True


def test_renderer_deduplicates_ids_and_preserves_mathematical_brackets():
    candidate = agent.render_submission(
        agent.SubmissionDraft.model_validate(
            draft(("chunk", "chunk"), "The value is in [0, 1].", "B")
        ),
        {"chunk": passage("chunk")},
    )
    assert candidate.answer_text == "Answer: B\n\nThe value is in [0, 1]. [chunk]"
    assert candidate.cited_passage_ids == ["chunk"]
    assert candidate.claims[0].evidence_ids == ["chunk"]


def test_fabricated_evidence_is_rejected_before_review():
    result, trace, _ = run(
        [
            action("submit_answer", **draft(("fabricated",))),
            action("abstain", reason="Need source evidence."),
        ]
    )
    assert result["status"] == "abstained"
    assert trace["tool_observations"][0]["failure_kind"] == "submission_validation"
    assert all(c["task"] != "submission_review" for c in trace["model_calls"])


def test_fabricated_inline_citation_cannot_enter_rendered_answer():
    result, trace, _ = run(
        [
            action("search_course", query="clipping"),
            action("submit_answer", **draft(text="Clipping preserves direction. [fabricated-id]")),
            action("abstain", reason="Need valid support."),
        ]
    )
    assert result["status"] == "abstained"
    assert trace["tool_observations"][1]["failure_kind"] == "submission_validation"
    assert not any(c["task"] == "submission_review" for c in trace["model_calls"])


def test_malformed_reviewer_output_is_not_a_submission_format_failure():
    result, trace, _ = run(
        [
            action("search_course", query="clipping"),
            action("submit_answer", **draft()),
            {},
            action("abstain", reason="Reviewer unavailable."),
        ]
    )
    assert result["status"] == "abstained"
    assert trace["tool_observations"][1]["failure_kind"] == "review_response_schema"
    assert "Invalid arguments" not in trace["tool_observations"][1]["feedback"]


@pytest.mark.parametrize(
    "status, expected", [("none_found", True), ("resolved", True), ("unresolved", False)]
)
def test_explicit_contradiction_status(status, expected):
    value = agent.Review.model_validate(decision(status))
    assert agent.review_accepted(value) is expected


@pytest.mark.parametrize(
    "field", ["addresses_original_question", "claims_supported", "course_authority_respected"]
)
def test_review_still_rejects_required_failures(field):
    value = decision()
    value[field] = False
    assert not agent.review_accepted(agent.Review.model_validate(value))


def test_explicit_blocking_issue_rejects_despite_true_flags():
    value = decision()
    value["blocking_issues"] = ["The numerical assumption is unsupported."]
    assert not agent.review_accepted(agent.Review.model_validate(value))


def test_unresolved_review_rejection_reaches_agent_and_can_revise():
    result, trace, model = run(
        [
            action("search_course", query="clipping"),
            action("submit_answer", **draft()),
            decision("unresolved"),
            action("submit_answer", **draft()),
            decision("resolved"),
        ]
    )
    assert result["status"] == "answered"
    assert trace["tool_observations"][1]["failure_kind"] == "reviewer_rejection"
    assert (
        model.payloads[3]["payload"]["observations"][-1]["review"]["contradiction_status"]
        == "unresolved"
    )
