"""HTTP boundary tests run the real graph with explicit offline model fixtures."""

import json

from fastapi.testclient import TestClient

from course_workflow.api import create_app
from course_workflow.fixtures import FixtureRetriever, load_evidence_pages
from course_workflow.models import FakeModel

CORPUS = "csci566_six_decks_8029ab4169b0"


def client(tmp_path, decision="sufficient", empty=False):
    pages = [p for p in load_evidence_pages() if p.passage_id == "b5:p104"]
    return TestClient(
        create_app(
            model=FakeModel(decision),
            retriever=FixtureRetriever([] if empty else pages, CORPUS),
            log_path=tmp_path / "http.jsonl",
        )
    )


def test_http_question_uses_graph_and_saves_citations(tmp_path):
    response = client(tmp_path).post(
        "/api/course/question", json={"question": "What is gradient clipping?"}
    )
    assert response.status_code == 200
    body = response.json()
    assert body["result"]["status"] == "answered"
    assert body["result"]["citations"][0]["page_number"] == 104
    assert body["sources"][0]["url"].endswith("/b5#page=104")
    assert body["execution"]["model_mode"] == "fake"
    record = json.loads((tmp_path / "http.jsonl").read_text())
    assert record["run_id"] == body["result"]["run_id"]
    assert record["evidence_assessment"]["decision"] == "sufficient"


def test_http_abstention_exposes_gap_and_supplied_sources(tmp_path):
    body = (
        client(tmp_path, "insufficient")
        .post(
            "/api/course/question",
            json={"question": "What will be on the next exam?"},
        )
        .json()
    )
    assert body["result"]["status"] == "abstained"
    assert body["result"]["citations"] == []
    assert body["assessment"]["missing_information"]
    assert body["retrieved_sources"][0]["passage_id"] == "b5:p104"


def test_http_empty_retrieval_is_abstention(tmp_path):
    body = client(tmp_path, empty=True).post("/api/course/question", json={"question": "Q"}).json()
    assert body["result"]["abstention_reason"] == "no_evidence"
    assert body["retrieved_sources"] == []


def test_http_validates_input_without_running_model(tmp_path):
    api = client(tmp_path)
    assert api.post("/api/course/question", json={"question": " "}).status_code == 422
    assert (
        api.post("/api/course/question", json={"question": "Q", "retrieval_limit": 0}).status_code
        == 422
    )
    assert not (tmp_path / "http.jsonl").exists()


def test_health_and_catalog_do_not_expose_keys_or_local_paths(tmp_path, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "SYNTHETIC_PRIVATE_KEY")
    api = client(tmp_path)
    health = api.get("/api/health")
    assert health.json()["model_mode"] == "fake"
    catalog = api.get("/api/course")
    assert catalog.json()["fixture_page_count"] == 1
    assert len(catalog.json()["sources"]) == 6
    assert "SYNTHETIC_PRIVATE_KEY" not in health.text + catalog.text
    assert "local_path" not in catalog.text


def test_source_pdf_is_allowlisted_and_served_inline(tmp_path, monkeypatch):
    slides = tmp_path / "slides"
    slides.mkdir()
    # Synthetic transport bytes; this test does not evaluate course content or PDF parsing.
    (slides / "F26-block5-RNN-LSTM-Transformer-231p.pdf").write_bytes(b"%PDF-1.7\n% HTTP fixture\n")
    monkeypatch.setenv("COURSE_SLIDES_DIR", str(slides))
    api = client(tmp_path)
    assert api.get("/api/course/sources/not-a-source").status_code == 404
    response = api.get("/api/course/sources/b5", headers={"Range": "bytes=0-7"})
    assert response.status_code in (200, 206)
    assert response.content.startswith(b"%PDF")
    assert "inline" in response.headers["content-disposition"]


def test_http_operational_failure_is_error_with_run_record(tmp_path):
    class Broken(FakeModel):
        def complete(self, **kwargs):
            raise RuntimeError("SYNTHETIC_PRIVATE_TRANSPORT")

    api = TestClient(create_app(model=Broken(), log_path=tmp_path / "error.jsonl"))
    body = api.post("/api/course/question", json={"question": "What is clipping?"}).json()
    assert body["result"]["status"] == "error"
    assert body["result"]["error_category"] == "model_error"
    assert "SYNTHETIC_PRIVATE_TRANSPORT" not in json.dumps(body)
    assert json.loads((tmp_path / "error.jsonl").read_text())["result"]["status"] == "error"


def test_built_frontend_and_api_share_one_server(tmp_path):
    site = tmp_path / "site"
    site.mkdir()
    (site / "index.html").write_text("<h1>ClassMateAI local frontend</h1>")
    api = TestClient(create_app(model=FakeModel(), frontend_dir=site))
    assert "ClassMateAI local frontend" in api.get("/").text
    assert api.get("/api/health").json()["status"] == "ok"
