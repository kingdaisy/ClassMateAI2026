"""Separate offline retrieval audit for draft datasets; no model or agent-quality claims."""

import argparse
import json
import sys
from pathlib import Path

from datasets import gold_locations, load_dataset
from grade_agent import hit, location_key

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from corpus.db import CorpusDB


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--db", required=True)
    p.add_argument("--out", required=True)
    a = p.parse_args()
    db = CorpusDB(a.db)
    indexed = {
        location_key(p["filename"], p["page_number"]) for p in db.iter_passages(corpus_id="csci566")
    }
    report = {}
    base = Path("data/evaluation/csci566_pilot_v1")
    for path in sorted(base.glob("*.json")):
        items = []
        for q in load_dataset(path):
            gold = gold_locations(q)
            # Matched runtime baseline input includes MCQ options/instructions.
            from run_system import MCQ_TEMPLATE

            question = MCQ_TEMPLATE.format(q=q["q"], **q["options"]) if q["options"] else q["q"]
            rows = db.search(question, k=8, corpus_id="csci566")
            locs = [{"file": p["filename"], "page": p["page_number"]} for p in rows]
            gold_keys = {location_key(g["file"], g["page"]) for g in gold}
            got = {location_key(g["file"], g["page"]) for g in locs}
            items.append(
                {
                    "id": q["id"],
                    "gold_pages": gold,
                    "retrieved": locs,
                    "eligible": bool(gold),
                    "alias_hit_at_8": hit(locs, gold),
                    "alias_gold_recall_at_8": len(got & gold_keys) / len(gold_keys)
                    if gold_keys
                    else None,
                    "gold_indexed_n": len(indexed & gold_keys),
                    "gold_unique_n": len(gold_keys),
                }
            )
        eligible = [q for q in items if q["eligible"]]
        report[path.stem] = {
            "designated_n": len(items),
            "retrieval_attempted_n": len(items),
            "gold_evidence_eligible_n": len(eligible),
            "alias_hit_at_8_n": sum(q["alias_hit_at_8"] for q in eligible),
            "alias_hit_at_8": sum(q["alias_hit_at_8"] for q in eligible) / len(eligible)
            if eligible
            else None,
            "alias_gold_recall_at_8_mean": sum(q["alias_gold_recall_at_8"] for q in eligible)
            / len(eligible)
            if eligible
            else None,
            "all_gold_pages_indexed_n": sum(
                q["gold_indexed_n"] == q["gold_unique_n"] for q in eligible
            ),
            "items": items,
        }
    Path(a.out).write_text(json.dumps(report, indent=2))
    print(
        json.dumps(
            {k: {m: v for m, v in r.items() if m != "items"} for k, r in report.items()}, indent=2
        )
    )


if __name__ == "__main__":
    main()
