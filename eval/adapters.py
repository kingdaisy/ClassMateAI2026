"""Convert any supported run record into the single shape grade.py scores.

Part 2's trace (backend/course_workflow/workflow.py, ``schema_version`` 1) is the
canonical source. This module only reads it; it never asks Part 2 to change it.

Supported inputs (auto-detected per line):
  1. wrapped trace   {"id", "condition", "trace": {<Part 2 record>}}   <- run_system.py
  2. raw trace       {<Part 2 record>} with "schema_version"           (id must be given)
  3. normalized      {"id", "condition", "choice", "path", ...}        <- run_closedbook.py

Normalized record (what grade.py sees):
  id, condition, choice, path ("slide"|"web"|"none"|"closed"), gate_score,
  decision, citations [{"file","page"}], retrieved [{"file","page"}],
  abstain_reason, labeled_background, latency_ms, llm_calls, model, error, mock

Fields Part 2 has not added yet are read if present and otherwise left as None:
  result.choice, result.path, result.labeled_background,
  evidence_assessment.confidence
"""
import os
import re

CHOICE_RE = re.compile(r"(?:final\s+answer|answer|choice|option)\s*[:：is]*\s*\(?\*{0,2}([A-D])\b", re.I)


def _loc(file, page):
    return {"file": os.path.basename(file) if file else None,
            "page": int(page) if page is not None else None}


def _choice_from_text(text):
    if not text:
        return None
    m = CHOICE_RE.search(text)
    return m.group(1).upper() if m else None


def from_trace(trace, *, id=None, condition=None):
    result = trace.get("result") or {}
    assessment = trace.get("evidence_assessment") or {}
    status = result.get("status")

    if status == "answered":
        path = result.get("path") or "slide"   # no web node yet: answered == slide path
    elif status == "abstained":
        path = "none"
    else:
        path = None

    error = None
    if status == "error":
        error = result.get("error_category") or "error"

    choice = result.get("choice")
    if choice is None and status == "answered":
        choice = _choice_from_text(result.get("answer_text"))

    citations = [_loc(c.get("source_filename"), c.get("page_number"))
                 for c in result.get("citations", []) if c.get("page_number") is not None]
    if path == "web":
        citations = []  # web citations are URLs, not slide pages
    retrieved = [_loc(p.get("source_filename"), p.get("page_number"))
                 for p in trace.get("retrieved_passages", []) if p.get("page_number") is not None]

    return {
        "id": id,
        "condition": condition,
        "choice": choice,
        "path": path,
        "gate_score": assessment.get("confidence"),
        "decision": assessment.get("decision"),
        "citations": citations,
        "retrieved": retrieved,
        "external_citations": [c for c in result.get("citations", [])
                               if (c.get("metadata") or {}).get("kind") == "web"],
        "tool_calls": len(trace.get("tool_observations") or []),
        "status": status,
        "abstain_reason": result.get("abstention_reason"),
        "labeled_background": result.get("labeled_background"),
        "latency_ms": (trace.get("timings_ms") or {}).get("total"),
        "llm_calls": len(trace.get("model_calls") or []),
        "model": trace.get("model_identifier"),
        "run_id": trace.get("run_id"),
        "answer_text": result.get("answer_text"),
        "error": error,
        # Offline stand-ins must never produce a report without the mock banner.
        "mock": bool(trace.get("mock"))
        or "not-a-model" in (trace.get("model_identifier") or ""),
    }


def from_normalized(rec):
    def locs(xs):
        out = []
        for c in xs or []:
            if isinstance(c, dict):
                out.append(_loc(c.get("file"), c.get("page")))
            elif isinstance(c, (int, float)) or str(c).isdigit():
                out.append(_loc(None, c))
        return out

    path = rec.get("path")
    if rec.get("abstained"):
        path = "none"
    return {
        "id": str(rec["id"]),
        "condition": rec.get("condition", "default"),
        "choice": rec.get("choice"),
        "path": path,
        "gate_score": rec.get("gateScore", rec.get("gate_score")),
        "decision": rec.get("decision"),
        "citations": locs(rec.get("citations")),
        "retrieved": locs(rec.get("retrieved")),
        "abstain_reason": rec.get("abstainReason"),
        "labeled_background": rec.get("labeledBackground"),
        "latency_ms": rec.get("latencyMs"),
        "llm_calls": rec.get("llmCalls"),
        "model": rec.get("model"),
        "run_id": None,
        "answer_text": rec.get("answer") or rec.get("raw"),
        "error": rec.get("error"),
        "mock": bool(rec.get("mock")),
    }


def normalize(rec, *, default_condition="default"):
    if "trace" in rec:
        n = from_trace(rec["trace"], id=str(rec["id"]),
                       condition=rec.get("condition", default_condition))
        n["mock"] = n["mock"] or bool(rec.get("mock"))
        return n
    if "schema_version" in rec:
        if "id" not in rec:
            raise ValueError("raw trace has no question id; wrap it with run_system.py")
        return from_trace(rec, id=str(rec["id"]), condition=rec.get("condition", default_condition))
    return from_normalized(rec)


def page_hit(cited, gold):
    """A cited location matches gold if pages match and filenames match when both are known."""
    for c in cited:
        for g in gold:
            if c["page"] != g["page"]:
                continue
            if c["file"] and g["file"] and c["file"] != g["file"]:
                continue
            return True
    return False


def page_recall(cited, gold):
    if not gold:
        return None
    found = sum(1 for g in gold if page_hit(cited, [g]))
    return found / len(gold)
