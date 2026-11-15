"""OFFLINE metrics for draft formats; semantic coverage remains human-rated.

All designated IDs remain in denominators; missing runs are explicit errors.
Existing grade.py/grade_open.py definitions are unchanged.
"""

import argparse
import csv
import json
import random
from pathlib import Path

try:
    from .adapters import normalize
    from .datasets import gold_locations, load_dataset
except ImportError:  # direct script invocation
    from adapters import normalize
    from datasets import gold_locations, load_dataset


def location_key(filename, page):
    # Explicit alias normalization only; never map different slide editions/pages.
    return (Path(filename).name.replace(" (1)", "").lower() if filename else None, page)


def hit(evidence, gold):
    return bool(
        set(
            location_key(
                e.get("source_filename", e.get("file")), e.get("page_number", e.get("page"))
            )
            for e in evidence
        )
        & set(location_key(g["file"], g["page"]) for g in gold)
    )


def summarize(bank, records):
    grouped = {}
    for r in records:
        grouped.setdefault(r.get("condition", "default"), []).append(r)
    summaries, ratings = {}, []
    for condition, rows in grouped.items():
        lookup = {}
        for r in rows:
            if r["id"] in lookup:
                raise ValueError("Duplicate question/condition; separate repeated runs")
            lookup[r["id"]] = r
        if set(lookup) - {q["id"] for q in bank}:
            raise ValueError("Unknown run IDs")
        counts = dict(
            designated=len(bank),
            expected_status_labeled_n=0,
            expected_status_match_all=0,
            attempted=len(rows),
            missing=0,
            answered=0,
            abstained=0,
            errors=0,
            mcq_n=0,
            mcq_correct=0,
            gold_evidence_n=0,
            citation_alias_hit=0,
            accumulated_evidence_alias_hit=0,
            initial_search_alias_hit=0,
            recovery_opportunities=0,
            recovered=0,
            accumulated_gold_page_recall_alias_sum=0.0,
            cited_gold_page_recall_alias_sum=0.0,
            llm_calls=0,
            tool_calls=0,
            latency_ms_total=0,
        )
        for q in bank:
            r = lookup.get(q["id"])
            if r is None:
                counts["missing"] += 1
                r = {
                    "id": q["id"],
                    "trace": {"result": {"status": "error", "error_category": "missing"}},
                }
            trace = r["trace"]
            result = trace.get("result", {})
            status = result.get("status", "error")
            counts[{"answered": "answered", "abstained": "abstained"}.get(status, "errors")] += 1
            expected = q.get("expected_behavior", q.get("expected_status"))
            expected = {"answer": "answered", "abstain": "abstained"}.get(expected, expected)
            if expected in ("answered", "abstained"):
                counts["expected_status_labeled_n"] += 1
                counts["expected_status_match_all"] += status == expected
            n = normalize(r)
            counts["llm_calls"] += n["llm_calls"]
            counts["tool_calls"] += len(trace.get("tool_observations", []))
            counts["latency_ms_total"] += n["latency_ms"] or 0
            if q["options"]:
                counts["mcq_n"] += 1
                counts["mcq_correct"] += status == "answered" and n["choice"] == q.get(
                    "gold_answer", q.get("answer")
                )
            gold = gold_locations(q)
            if gold:
                counts["gold_evidence_n"] += 1
                evidence = trace.get("retrieved_passages", [])
                ids = trace.get("initial_retrieval_ids")
                initial = (
                    evidence
                    if ids is None and trace.get("system") != "tool-agent-v1"
                    else [p for p in evidence if p["passage_id"] in (ids or [])]
                )
                first, accumulated = hit(initial, gold), hit(evidence, gold)
                counts["initial_search_alias_hit"] += first
                counts["accumulated_evidence_alias_hit"] += accumulated
                counts["citation_alias_hit"] += hit(result.get("citations", []), gold)
                gold_keys = {location_key(g["file"], g["page"]) for g in gold}
                for field, sources in [
                    ("accumulated_gold_page_recall_alias_sum", evidence),
                    ("cited_gold_page_recall_alias_sum", result.get("citations", [])),
                ]:
                    locations = {
                        location_key(p["source_filename"], p.get("page_number")) for p in sources
                    }
                    counts[field] += len(locations & gold_keys) / len(gold_keys)
                # Recovery means an actual initial course search missed, followed by evidence hit.
                if ids is not None and not first:
                    counts["recovery_opportunities"] += 1
                    counts["recovered"] += accumulated
            ratings.append(
                {
                    "condition": condition,
                    "id": q["id"],
                    "question": q["q"],
                    "status": status,
                    "expected_behavior": q.get("expected_behavior", q.get("expected_status")),
                    "reference_answer": q.get("gold_answer", q.get("answer")),
                    "citations_json": json.dumps(result.get("citations", [])),
                    "collected_evidence_json": json.dumps(trace.get("retrieved_passages", [])),
                    "answer": result.get("answer_text", ""),
                    "required_answer_units": json.dumps(q.get("required_answer_units", [])),
                    "prohibited_claims": json.dumps(q.get("prohibited_claims", [])),
                    "required_units_met": "",
                    "unsupported_claims": "",
                    "prohibited_claims_present": "",
                }
            )
        counts["answer_coverage_all"] = counts["answered"] / len(bank) if bank else None
        counts["mcq_accuracy_all"] = (
            counts["mcq_correct"] / counts["mcq_n"] if counts["mcq_n"] else None
        )
        for field in ["accumulated_gold_page_recall_alias_sum", "cited_gold_page_recall_alias_sum"]:
            counts[field.replace("_sum", "_mean")] = (
                counts[field] / counts["gold_evidence_n"] if counts["gold_evidence_n"] else None
            )
        counts["semantic_required_unit_coverage"] = None
        counts["unsupported_or_prohibited_claims"] = None
        counts["semantic_validation"] = "unrated; requires blinded human review"
        summaries[condition] = counts
    return summaries, ratings


def main():
    p = argparse.ArgumentParser()
    p.add_argument("dataset")
    p.add_argument("runs")
    p.add_argument("out")
    a = p.parse_args()
    summary, ratings = summarize(
        load_dataset(a.dataset),
        [json.loads(line) for line in Path(a.runs).read_text().splitlines() if line],
    )
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "metrics.json").write_text(json.dumps(summary, indent=2))
    random.Random(20261114).shuffle(ratings)
    key = [
        {"blind_id": i + 1, "condition": r.pop("condition"), "id": r.pop("id")}
        for i, r in enumerate(ratings)
    ]
    for i, row in enumerate(ratings, 1):
        row["blind_id"] = i
    for name, rows in [("rating_sheet.csv", ratings), ("rating_key.csv", key)]:
        if rows:
            with (out / name).open("w", newline="") as f:
                w = csv.DictWriter(f, fieldnames=list(rows[0]))
                w.writeheader()
                w.writerows(rows)


if __name__ == "__main__":
    main()
