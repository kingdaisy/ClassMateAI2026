"""Offline dataset normalization, with explicit public-input projection."""

import json
from pathlib import Path


def load_dataset(path):
    path = Path(path)
    if path.suffix == ".jsonl":
        raw = [json.loads(s) for s in path.read_text().splitlines() if s.strip()]
    else:
        raw = json.loads(path.read_text())
    rows = raw.get("questions", raw.get("items", [])) if isinstance(raw, dict) else raw
    out = []
    for q in rows:
        options = q.get("options") or {}
        if isinstance(options, list):
            options = {o["option_key"]: o["option_text"] for o in options}
        out.append(
            {
                **q,
                "id": q.get("question_id", q.get("id")),
                "q": q.get("question_text", q.get("q", q.get("question"))),
                "options": options,
            }
        )
    if any(q["id"] is None or not q["q"] for q in out):
        raise ValueError("Missing question id/text")
    if len({q["id"] for q in out}) != len(out):
        raise ValueError("Duplicate dataset question IDs")
    return out


def runtime_input(item):
    """Allowlist, never pass the original dataset object into runtime."""
    return {"question": item["q"], "options": dict(item["options"])}


def gold_locations(item):
    if "gold_evidence" in item:
        return [{"file": e["filename"], "page": e["page_number"]} for e in item["gold_evidence"]]
    return item.get("gold_locs") or [
        {"file": item.get("gold_file"), "page": p} for p in item.get("gold", [])
    ]
