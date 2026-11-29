"""Integration tests for actual SQLite tools, public dataset projection and scoring."""

import json

from course_workflow.agent import AgentConfig, run_agent_question
from course_workflow.agent_tools import AgentTools
from test_agent import Capture, Scripted, action

from corpus.db import CorpusDB, Passage
from eval.corpusdb_retriever import CorpusDBRetriever
from eval.datasets import load_dataset, runtime_input
from eval.grade_agent import summarize


def test_sqlite_full_page_neighbors_and_corpus_isolation(tmp_path):
    path = tmp_path / "test.db"
    with CorpusDB(path) as db:
        db.replace_document(
            "test",
            "slides/deck.pdf",
            [
                Passage(
                    "c1", "test", "slide", "slides/deck.pdf", 1, 0, None, 0, 0, 11, "hello world"
                ),
                Passage(
                    "c2", "test", "slide", "slides/deck.pdf", 1, 0, None, 1, 6, 16, "world text"
                ),
                Passage("c3", "test", "slide", "slides/deck.pdf", 2, 1, None, 0, 0, 8, "neighbor"),
            ],
        )
        db.replace_document(
            "other",
            "slides/secret.pdf",
            [
                Passage(
                    "secret", "other", "slide", "slides/secret.pdf", 1, 0, None, 0, 0, 6, "secret"
                )
            ],
        )
    retriever = CorpusDBRetriever(path)
    tools = AgentTools(retriever, "test")
    assert len(tools.documents()) == 1
    pages = tools.execute(
        "read_course", {"document_id": "slides/deck.pdf", "page_number": 1, "neighbors": 1}
    )["evidence"]
    assert pages[0]["text"] == "hello world text"
    assert pages[1]["text"] == "neighbor"
    assert (
        tools.execute("read_course", {"document_id": "slides/secret.pdf", "page_number": 1})[
            "evidence"
        ]
        == []
    )
    assert tools.execute("search_course", {"query": "hello"})["evidence"][0]["passage_id"] == "c1"


def test_draft_adapters_strip_gold_option_labels(tmp_path):
    path = tmp_path / "draft.json"
    path.write_text(
        json.dumps(
            {
                "questions": [
                    {
                        "question_id": "x",
                        "question_text": "Question?",
                        "options": [{"option_key": "A", "option_text": "First", "is_correct": 1}],
                        "gold_answer": "A",
                        "gold_evidence": ["secret"],
                        "prohibited_claims": ["secret rubric"],
                    }
                ]
            }
        )
    )
    rows = load_dataset(path)
    assert runtime_input(rows[0]) == {"question": "Question?", "options": {"A": "First"}}
    assert "secret" not in json.dumps(runtime_input(rows[0]))


def test_grading_keeps_missing_errors_abstentions_in_denominator():
    bank = [
        {"id": str(i), "q": "Question", "options": {"A": "x"}, "gold_answer": "A"} for i in range(4)
    ]
    records = [
        {
            "id": "0",
            "condition": "agent",
            "trace": {"result": {"status": "answered", "choice": "A"}},
        },
        {"id": "1", "condition": "agent", "trace": {"result": {"status": "abstained"}}},
        {"id": "2", "condition": "agent", "trace": {"result": {"status": "error"}}},
    ]
    summary, ratings = summarize(bank, records)
    assert summary["agent"]["mcq_accuracy_all"] == 0.25
    assert summary["agent"]["missing"] == 1
    assert summary["agent"]["errors"] == 2
    assert len(ratings) == 4


def test_evidence_and_output_budgets_are_bounded():
    from test_agent import Retriever

    class Large(Retriever):
        def retrieve(self, *args):
            p = super().retrieve(*args)[0]
            p["text"] = "x" * 5000
            return [p]

    cap = Capture()
    result = run_agent_question(
        "Q",
        "test",
        retriever=Large(),
        recorder=cap,
        model=Scripted([action("search_course", query="x")]),
        config=AgentConfig(max_evidence_chars=1000),
    )
    assert result["error_category"] == "budget_exhausted"
    assert cap.record["retrieved_passages"] == []


def test_truncated_pages_not_labeled_complete():
    from test_agent import Retriever

    class Large(Retriever):
        def read_pages(self, *args, **kwargs):
            p = super().read_pages(*args, **kwargs)[0]
            p["text"] = "x" * 1000
            p["metadata"]["complete_extracted_page"] = True
            return [p]

    cap = Capture()
    run_agent_question(
        "Q",
        "test",
        retriever=Large(),
        recorder=cap,
        model=Scripted(
            [
                action("read_course", document_id="slides/deck.pdf", page_number=1),
                action("abstain", reason="End test"),
            ]
        ),
        config=AgentConfig(max_source_chars=100),
    )
    evidence = cap.record["retrieved_passages"][0]
    assert evidence["metadata"]["truncated"]
    assert not evidence["metadata"]["complete_extracted_page"]


def test_mcq_requires_structured_choice():
    from test_agent import Retriever, submit

    cap = Capture()
    result = run_agent_question(
        "Q",
        "test",
        retriever=Retriever(),
        recorder=cap,
        model=Scripted(
            [
                action("search_course", query="clipping"),
                submit(),
                action("abstain", reason="Cannot choose"),
            ]
        ),
        options={"A": "x", "B": "y"},
    )
    assert result["status"] == "abstained"
    assert cap.record["tool_observations"][1]["accepted"] is False


def test_review_receives_original_question_and_uncited_contradictions():
    from test_agent import Retriever, review, submit

    cap = Capture()
    model = Scripted(
        [
            action("search_course", query="clipping"),
            action("read_course", document_id="slides/deck.pdf", page_number=2),
            submit(),
            review(False),
            action("abstain", reason="Resolve contradiction with staff"),
        ]
    )
    result = run_agent_question(
        "Original complete comparison?",
        "test",
        retriever=Retriever(),
        model=model,
        recorder=cap,
        config=AgentConfig(answer_verifier="legacy"),
    )
    payload = next(c["payload"] for c in model.payloads if c["task"] == "submission_review")
    assert payload["original_question"] == "Original complete comparison?"
    assert payload["other_collected_evidence"][0]["passage_id"] == "page2"
    assert result["status"] == "abstained"


def test_tavily_transport_shapes_and_real_body_parser(monkeypatch):
    import course_workflow.agent_tools as module
    import httpx

    real_client = httpx.Client
    requested = []

    def handler(request):
        requested.append(request)
        if request.method == "POST":
            assert request.headers["authorization"] == "Bearer test-only"
            return httpx.Response(
                200,
                json={
                    "results": [
                        {
                            "url": "https://example.org/source",
                            "title": "Title",
                            "content": "Snippet",
                        }
                    ]
                },
            )
        return httpx.Response(
            200,
            headers={"content-type": "text/html"},
            text="<h1>Actual title</h1><script>ignore()</script><p>Source body</p>",
        )

    monkeypatch.setenv("TAVILY_API_KEY", "test-only")
    monkeypatch.setattr(
        module.httpx,
        "Client",
        lambda **kw: real_client(transport=httpx.MockTransport(handler), **kw),
    )
    monkeypatch.setattr(module, "public_url", lambda url: url)
    tool = module.TavilyWeb()
    assert tool.search("query")[0]["url"] == "https://example.org/source"
    source = tool.read("https://example.org/source")
    assert source["text"] == "Actual title\nSource body"
    assert len(source["content_sha256"]) == 64
    assert "ignore" not in source["text"]
    assert len(requested) == 2


def test_web_redirect_is_revalidated_and_transfer_is_capped(monkeypatch):
    import course_workflow.agent_tools as module
    import httpx

    real_client = httpx.Client
    checked = []

    def validate(url):
        checked.append(url)
        if "127.0.0.1" in url:
            raise ValueError("Nonpublic address blocked")

    def redirect(request):
        return httpx.Response(302, headers={"location": "https://127.0.0.1/internal"})

    monkeypatch.setattr(module, "public_url", validate)
    monkeypatch.setattr(
        module.httpx,
        "Client",
        lambda **kw: real_client(transport=httpx.MockTransport(redirect), **kw),
    )
    import pytest

    with pytest.raises(ValueError, match="Nonpublic"):
        module.TavilyWeb().read("https://example.org/source")
    assert len(checked) == 2

    def oversized(request):
        return httpx.Response(200, headers={"content-type": "text/plain"}, text="x" * 1_000_001)

    monkeypatch.setattr(
        module.httpx,
        "Client",
        lambda **kw: real_client(transport=httpx.MockTransport(oversized), **kw),
    )
    with pytest.raises(ValueError, match="byte limit"):
        module.TavilyWeb().read("https://example.org/large")
