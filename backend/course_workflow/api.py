"""Loopback HTTP adapter over the existing Part 2 graph. No browser-side API key."""

import json
import os
from collections import defaultdict
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import Field

from .fixtures import DEFAULT_PACK, FixtureRetriever, load_evidence_pages
from .models import FakeModel, GeminiModel, load_local_env
from .recording import JsonlRecorder
from .schemas import Nonempty, StrictModel
from .workflow import run_course_question


class WebQuestion(StrictModel):
    question: Nonempty = Field(max_length=20000)
    retrieval_limit: int = Field(default=100, ge=1, le=100, strict=True)


class CapturingRecorder:
    """A per-request trace capture; the regular JSONL recorder remains authoritative."""

    def __init__(self, path):
        self.sink = JsonlRecorder(path)
        self.record = None

    def write(self, record):
        self.sink.write(record)
        self.record = record


def create_app(
    *,
    model=None,
    retriever=None,
    log_path=None,
    pack: Path = DEFAULT_PACK,
    frontend_dir: Path | None = None,
):
    load_local_env()
    manifest = json.loads((pack / "corpus_manifest.json").read_text())
    corpus_id = manifest["corpus_id"]
    pages = load_evidence_pages(pack)
    if retriever is None:
        configured_ids = os.getenv("COURSE_FIXTURE_IDS", "").strip()
        if configured_ids:
            by_id = {p.passage_id: p for p in pages}
            pages = [by_id[i.strip()] for i in configured_ids.split(",") if i.strip()]
        retriever = FixtureRetriever(pages, corpus_id)
    context = getattr(retriever, "passages", pages)
    if model is None:
        mode = os.getenv("COURSE_MODEL_MODE", "live")
        if mode == "fake":
            model = FakeModel("sufficient")
        elif mode == "live":
            model = GeminiModel(os.getenv("GEMINI_MODEL") or "gemini-3.5-flash-lite")
        else:
            raise ValueError("COURSE_MODEL_MODE must be live or fake")
    log_path = log_path or Path(__file__).resolve().parents[1] / "runs/web_runs.jsonl"
    source_lookup = {s["source_id"]: s for s in manifest["sources"]}
    filename_lookup = {s["filename"]: s["source_id"] for s in manifest["sources"]}
    selected_pages = defaultdict(list)
    for p in context:
        selected_pages[p.source_filename].append(p.page_number)

    def public_source(p):
        item = p.model_dump(mode="json") if hasattr(p, "model_dump") else dict(p)
        text = item.pop("text", None)
        source_id = filename_lookup.get(item["source_filename"])
        item["url"] = f"/api/course/sources/{source_id}" if source_id else None
        if item["url"] and item.get("page_number"):
            item["url"] += f"#page={item['page_number']}"
        if text:
            item["excerpt"] = text[:600]
        return item

    app = FastAPI(title="ClassMateAI — Part 2 local course workflow", docs_url="/api/docs")

    @app.get("/api/health")
    def health():
        return {
            "status": "ok",
            "model_mode": model.mode,
            "model_identifier": model.model_id,
            "key_configured": bool(os.getenv("GEMINI_API_KEY", "").strip()),
            "retrieval_mode": getattr(retriever, "mode", "injected-retriever"),
            "fixture_page_count": len(context),
            "corpus_id": corpus_id,
        }

    @app.get("/api/course")
    def course():
        return {
            "corpus_id": corpus_id,
            "fixture_page_count": len(context),
            "total_pdf_pages": sum(s["actual_pdf_page_count"] for s in manifest["sources"]),
            "sources": [
                {
                    "source_id": s["source_id"],
                    "filename": s["filename"],
                    "page_count": s["actual_pdf_page_count"],
                    "selected_pages": selected_pages[s["filename"]],
                    "url": f"/api/course/sources/{s['source_id']}",
                }
                for s in manifest["sources"]
            ],
        }

    @app.get("/api/course/sources/{source_id}")
    def source_pdf(source_id: str):
        source = source_lookup.get(source_id)
        if source is None:
            raise HTTPException(404, "Unknown course source")
        configured_dir = os.getenv("COURSE_SLIDES_DIR", "").strip()
        path = (
            Path(configured_dir).expanduser() / source["filename"]
            if configured_dir
            else Path(source["local_path"])
        )
        if not path.is_absolute():
            path = Path(__file__).resolve().parents[2] / path
        if not path.is_file():
            raise HTTPException(404, "The original source PDF is unavailable on this machine")
        return FileResponse(
            path,
            media_type="application/pdf",
            filename=source["filename"],
            content_disposition_type="inline",
        )

    @app.post("/api/course/question")
    def question(body: WebQuestion):
        capture = CapturingRecorder(log_path)
        result = run_course_question(
            body.question,
            corpus_id,
            retriever=retriever,
            model=model,
            retrieval_limit=body.retrieval_limit,
            recorder=capture,
        )
        record = capture.record or {}
        return {
            "result": result.model_dump(mode="json"),
            "sources": [public_source(c) for c in result.citations],
            "assessment": record.get("evidence_assessment"),
            "retrieved_sources": [public_source(p) for p in record.get("retrieved_passages", [])],
            "execution": {
                "model_mode": model.mode,
                "model_identifier": model.model_id,
                "retrieval_mode": getattr(retriever, "mode", "injected-retriever"),
                "timings_ms": record.get("timings_ms", {}),
                "record_saved": capture.record is not None,
            },
        }

    frontend_dir = frontend_dir or Path(__file__).resolve().parents[2] / "dist"
    if frontend_dir.is_dir():
        app.mount("/", StaticFiles(directory=frontend_dir, html=True), name="frontend")
    return app
