"""Exercise submission, rejection, repair, and the shared final reviewer without an API."""

import pytest
from course_workflow import minicheck_verifier as mini
from course_workflow.agent import AgentConfig
from course_workflow.verification import VerificationError
from test_agent import action, review
from test_answer_verifier import agent_run


def claim(text, pid="chunk"):
    return {"text": text, "evidence_ids": [pid]}


def verify(claims, evidence, **overrides):
    args = dict(
        question="Explain.",
        answer=mini.render_claims(claims),
        claims=claims,
        evidence=[{"passage_id": k, "text": v} for k, v in evidence.items()],
    )
    return mini.verify_minicheck(**(args | overrides))


def test_cited_text_is_exactly_the_displayed_text(monkeypatch):
    monkeypatch.setattr(mini, "support_score", lambda doc, text: 1)
    with pytest.raises(VerificationError, match="Displayed answer"):
        verify([claim("A.")], {"chunk": "A."}, answer="A. [chunk] Extra claim.")
    with pytest.raises(VerificationError, match="cited evidence"):
        verify([claim("A.")], {"other": "A."})
    with pytest.raises(ValueError, match="plain prose"):
        mini.render_claims([claim("A. [B]", "A"), claim("Second.", "B")])


def test_swapped_citations_and_selected_option_are_independently_checked(monkeypatch):
    monkeypatch.setattr(mini, "support_score", lambda doc, text: float(text in doc))
    claims = [claim("First.", "A"), claim("Second.", "B")]
    assert verify(claims, {"A": "First.", "B": "Second."})["accepted"]
    assert not verify(claims, {"A": "Second.", "B": "First."})["accepted"]
    result = verify(
        claims,
        {"A": "First.", "B": "Second."},
        choice="B",
        options={"A": "First.", "B": "Unjustified."},
        answer=mini.render_claims(claims, "B"),
    )
    assert not result["accepted"] and result["claims"][-1]["kind"] == "selected_option"


@pytest.mark.parametrize(
    ("equation", "choice", "passed"),
    [
        ("(11 + 2 - 3) // 2 + 1 = 6", "C", True),
        ("(11 + 2 - 3) // 2 + 1 = 5", "A", False),
        ("(11 + 2 - 3) // 2 + 1 = 6", "A", False),
    ],
)
def test_arithmetic_and_choice_must_agree(monkeypatch, equation, choice, passed):
    monkeypatch.setattr(mini, "support_score", lambda doc, text: 0.9)
    claims = [claim(equation)]
    report = verify(
        claims,
        {"chunk": "Formula."},
        choice=choice,
        options={"A": "5", "C": "6"},
        answer=mini.render_claims(claims, choice),
    )
    assert report["accepted"] is passed


def test_repair_and_review_use_same_rendered_answer(monkeypatch):
    monkeypatch.setattr(
        mini, "support_score", lambda doc, text: float(text == "Clipping preserves direction.")
    )
    result, trace, model = agent_run(
        [
            action("search_course", query="clipping"),
            action("submit_answer", claims=[claim("Unsupported.")]),
            action("read_course", document_id="slides/deck.pdf", page_number=2),
            action("search_course", query="another repair"),
            action("submit_answer", claims=[claim("Clipping preserves direction.")]),
            review(),
        ],
        config=AgentConfig(answer_verifier="minicheck"),
    )
    assert result["answer_text"] == "Clipping preserves direction. [chunk]"
    assert result["status"] == "answered"
    reports = trace["answer_verifications"]
    assert [r["status"] for r in reports] == ["rejected", "passed"]
    assert all(r["model_call_count"] == 0 for r in reports)
    assert any("Repair lookup used" in str(o.get("feedback")) for o in trace["tool_observations"])
    assert model.payloads[-1]["payload"]["candidate"]["answer_text"] == result["answer_text"]
    assert all(not c["task"].startswith("faithfulness_") for c in trace["model_calls"])


def test_missing_weights_do_not_publish_answer(monkeypatch):
    def unavailable(doc, text):
        raise OSError("missing model")

    monkeypatch.setattr(mini, "support_score", unavailable)
    result, trace, _ = agent_run(
        [
            action("search_course", query="clipping"),
            action("submit_answer", claims=[claim("Clipping preserves direction.")]),
        ],
        config=AgentConfig(answer_verifier="minicheck"),
    )
    assert result["error_category"] == "verification_error"
    assert trace["answer_verifications"][0]["status"] == "error"


def test_exhausted_semantic_revisions_abstain(monkeypatch):
    monkeypatch.setattr(mini, "support_score", lambda doc, text: 0.1)
    result, trace, _ = agent_run(
        [
            action("search_course", query="clipping"),
            action("submit_answer", claims=[claim("Unsupported.")]),
        ],
        config=AgentConfig(answer_verifier="minicheck", max_submissions=1),
    )
    assert result["status"] == "abstained" and result["abstention_reason"] == "insufficient"
    assert (
        result["error_category"] is None
        and trace["answer_verifications"][0]["status"] == "rejected"
    )
