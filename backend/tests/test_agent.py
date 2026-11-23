"""Controller engineering tests only. Scripted replies are NOT answer-quality evidence."""

import json
import time

import pytest
from course_workflow.agent import AgentConfig, run_agent_question
from course_workflow.agent_tools import TavilyWeb, calculate, public_url
from course_workflow.interfaces import ModelReply


class Capture:
    def write(self, record):
        self.record = record


def passage(pid, page=1, text="Gradient clipping rescales the gradient, preserving direction."):
    return dict(
        passage_id=pid,
        text=text,
        source_filename="slides/deck.pdf",
        page_number=page,
        source_locator=None,
        metadata={},
    )


class Retriever:
    mode = "test-only"

    def documents(self, corpus_id):
        return [dict(document_id="slides/deck.pdf", title="Test deck")]

    def retrieve(self, question, corpus_id, limit):
        return [] if question == "missing" else [passage("chunk")]

    def read_pages(self, corpus_id, document_id, page_number, neighbors):
        return [
            passage(f"page{i}", i)
            for i in range(max(1, page_number - neighbors), page_number + neighbors + 1)
        ]


class Scripted:
    mode = "scripted-controller-test"
    model_id = "scripted-not-quality-evidence"

    def __init__(self, replies):
        self.replies = iter(replies)
        self.payloads = []

    def complete(self, **kw):
        self.payloads.append(kw)
        return ModelReply(text=json.dumps(next(self.replies)))


def action(name, **args):
    return dict(
        action=name, arguments=args, summary="Test action", question_parts=["Original requirement"]
    )


def submit(ids=("chunk",), text="Clipping preserves direction."):
    return action(
        "submit_answer",
        choice=None,
        claims=[dict(text=text, evidence_ids=list(ids))],
    )


def review(accepted=True):
    return dict(
        addresses_original_question=accepted,
        claims_supported=accepted,
        contradiction_status="none_found",
        course_authority_respected=True,
        feedback="Supported."
        if accepted
        else "Missing original requested comparison; gather evidence.",
    )


def run(replies, **kw):
    recorder, model = Capture(), Scripted(replies)
    result = run_agent_question(
        "Explain gradient clipping.",
        "test",
        retriever=Retriever(),
        model=model,
        recorder=recorder,
        **kw,
    )
    return result, recorder.record, model


def test_direct_abstention_has_no_mandatory_search():
    result, trace, _ = run([action("abstain", reason="Unpublished course policy unavailable.")])
    assert result["status"] == "abstained"
    assert trace["retrieved_passages"] == []
    assert len(trace["model_calls"]) == 1


def test_search_submit_and_trace_compatibility():
    result, trace, _ = run([action("search_course", query="clipping"), submit(), review()])
    assert result["status"] == "answered"
    assert trace["evidence_assessment"]["decision"] == "sufficient"
    assert [c["task"] for c in trace["model_calls"]] == [
        "agent_action",
        "agent_action",
        "submission_review",
    ]
    assert isinstance(trace["model_calls"], list)
    assert trace["timings_ms"]["total"] > 0
    assert result["citations"][0]["source_filename"] == "slides/deck.pdf"


def test_empty_recovery_combines_neighbor_pages():
    result, trace, _ = run(
        [
            action("search_course", query="missing"),
            action("search_course", query="gradient clipping"),
            action("read_course", document_id="slides/deck.pdf", page_number=2, neighbors=1),
            submit(("chunk", "page3")),
            review(),
        ]
    )
    assert result["status"] == "answered"
    assert trace["initial_retrieval_ids"] == []
    assert {p["page_number"] for p in trace["retrieved_passages"]} == {1, 2, 3}
    assert len(result["citations"]) == 2


def test_rejected_submission_can_revise_after_read():
    result, trace, model = run(
        [
            action("search_course", query="clipping"),
            submit(),
            review(False),
            action("read_course", document_id="slides/deck.pdf", page_number=2),
            submit(("page2",), "Revised source comparison."),
            review(),
        ]
    )
    assert result["status"] == "answered"
    assert len([c for c in trace["model_calls"] if c["task"] == "submission_review"]) == 2
    assert "Missing original requested comparison" in json.dumps(model.payloads[3]["payload"])
    assert model.payloads[-1]["payload"]["original_question"] == "Explain gradient clipping."


def test_invalid_citations_rejected_before_reviewer():
    result, trace, _ = run(
        [submit(("fabricated",)), action("abstain", reason="Need actual source.")]
    )
    assert result["status"] == "abstained"
    assert all(c["task"] != "submission_review" for c in trace["model_calls"])
    assert trace["tool_observations"][0]["accepted"] is False


class Web:
    def search(self, query, limit):
        return [
            dict(
                url="https://example.org/paper",
                title="Paper",
                snippet="Snippet must not be evidence",
            )
        ]

    def read(self, url):
        return dict(
            url=url, text="Actual fetched paper body.", fetched_at="test", content_sha256="test"
        )


def test_web_mixed_provenance_snippets_not_evidence():
    result, trace, model = run(
        [
            action("search_course", query="clipping"),
            action("search_web", query="paper"),
            action("read_web", url="https://example.org/paper"),
            action("abstain", reason="End test"),
        ],
        web=Web(),
    )
    web_id = next(
        p["passage_id"] for p in trace["retrieved_passages"] if p["metadata"].get("kind") == "web"
    )
    replies = [
        action("search_course", query="clipping"),
        action("search_web", query="paper"),
        action("read_web", url="https://example.org/paper"),
        submit(("chunk", web_id)),
        review(),
    ]
    result, trace, _ = run(replies, web=Web())
    assert result["path"] == "mixed"
    assert "Snippet must not be evidence" not in json.dumps(trace["retrieved_passages"])
    assert len(model.payloads[2]["payload"]["evidence_registry"]) == 1
    from eval.adapters import normalize

    record = normalize(dict(id="x", trace=trace))
    assert len(record["citations"]) == len(record["external_citations"]) == 1


def test_web_failure_and_unsearched_url_are_observations():
    class Broken(Web):
        def search(self, *args):
            raise RuntimeError("Sensitive transport message")

    result, trace, _ = run(
        [
            action("search_web", query="clipping"),
            action("read_web", url="https://invented.example/paper"),
            action("abstain", reason="Web unavailable"),
        ],
        web=Broken(),
    )
    assert result["status"] == "abstained"
    assert len(trace["errors"]) == 2
    assert "Sensitive transport message" not in json.dumps(trace)


@pytest.mark.parametrize(
    "expression, expected", [("2*(3+4)/7", 2), ("-2**2", -4), ("2**10", 1024), ("10%3", 1)]
)
def test_calculator(expression, expected):
    assert calculate(expression) == expected


@pytest.mark.parametrize(
    "expression",
    [
        '__import__("os").system("ls")',
        "2**1000000",
        "1/0",
        "[1,2]",
        "True+1",
        "1e309",
        "(1+2j)",
        "9**9**9",
    ],
)
def test_calculator_rejects(expression):
    with pytest.raises((ValueError, ZeroDivisionError, OverflowError)):
        calculate(expression)


def test_calculation_can_be_first_action():
    _, trace, _ = run([action("calculate", expression="2+2"), action("abstain", reason="Done")])
    assert trace["retrieved_passages"][0]["text"] == "2+2 = 4"


@pytest.mark.parametrize(
    "config, replies",
    [
        (AgentConfig(max_actions=1), [action("search_course", query="missing")]),
        (AgentConfig(max_model_calls=1), [action("search_course", query="clipping")]),
        (AgentConfig(max_submissions=1), [submit(("invalid",))]),
    ],
)
def test_budget_exhaustion_is_error(config, replies):
    result, trace, _ = run(replies, config=config)
    assert result["status"] == "error"
    assert result["error_category"] == "budget_exhausted"


def test_hard_model_timeout():
    class Slow(Scripted):
        def complete(self, **kw):
            time.sleep(2)

    capture = Capture()
    t = time.perf_counter()
    result = run_agent_question(
        "Question",
        "test",
        retriever=Retriever(),
        model=Slow([]),
        recorder=capture,
        config=AgentConfig(call_seconds=0.02),
    )
    assert result["status"] == "error"
    assert time.perf_counter() - t < 1


def test_course_only_disabled_tools():
    result, trace, _ = run(
        [
            action("search_web", query="clipping"),
            action("abstain", reason="Course evidence unavailable"),
        ],
        config=AgentConfig(web_enabled=False),
    )
    assert result["status"] == "abstained"
    assert trace["retrieved_passages"] == []


def test_logger_failure_is_error():
    class Broken:
        def write(self, trace):
            raise OSError()

    result = run_agent_question(
        "Question",
        "test",
        retriever=Retriever(),
        model=Scripted([action("abstain", reason="Unknown")]),
        recorder=Broken(),
    )
    assert result["error_category"] == "logging_error"


@pytest.mark.parametrize(
    "url",
    [
        "http://example.com",
        "https://127.0.0.1",
        "https://[::1]",
        "https://user:pass@example.com",
        "file:///etc/passwd",
    ],
)
def test_web_blocks_nonpublic_url(url):
    with pytest.raises(ValueError):
        public_url(url)


def test_web_missing_key(monkeypatch):
    monkeypatch.delenv("TAVILY_API_KEY", raising=False)
    with pytest.raises(Exception, match="TAVILY_API_KEY"):
        TavilyWeb().search("test")


def test_missing_submission_fields_return_specific_safe_feedback():
    bad = action(
        "submit_answer",
        choice="B",
    )
    result, trace, model = run([bad, action("abstain", reason="Need citations")])
    assert result["status"] == "abstained"
    feedback = trace["tool_observations"][0]["feedback"]
    assert "claims: missing" in feedback
    assert "Answer: B" not in feedback


def test_course_only_calculator_can_execute_and_supply_evidence():
    result, trace, model = run(
        [
            action("calculate", expression="6 * 7"),
            action("abstain", reason="The remaining question needs course evidence."),
        ],
        config=AgentConfig(web_enabled=False, calculator_enabled=True),
    )
    assert result["status"] == "abstained"
    assert model.payloads[0]["payload"]["available"] == {"web": False, "calculator": True}
    assert any(p["metadata"]["kind"] == "calculation" for p in trace["retrieved_passages"])
