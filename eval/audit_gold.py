"""Offline literal-snippet audit. A nonmatch is not a semantic label error."""

import argparse
import json
import re
import sys
from pathlib import Path

from datasets import load_dataset
from grade_agent import location_key

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from corpus.db import CorpusDB  # noqa: E402


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--db", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    with CorpusDB(args.db) as db:
        rows = db.iter_passages(corpus_id="csci566")
    pages = {}
    for row in rows:
        pages.setdefault(location_key(row["filename"], row["page_number"]), []).append(row["text"])

    def normalized(text):
        return re.sub(r"\W+", "", text.lower())

    report = {}
    for path in Path("data/evaluation/csci566_pilot_v1").glob("*.json"):
        checks = []
        for question in load_dataset(path):
            for evidence in question.get("gold_evidence", []):
                content = "\n".join(
                    pages.get(location_key(evidence["filename"], evidence["page_number"]), [])
                )
                checks.append(
                    {
                        "id": question["id"],
                        "file": evidence["filename"],
                        "page": evidence["page_number"],
                        "page_indexed": bool(content),
                        "annotated_text_normalized_substring": bool(evidence.get("text"))
                        and normalized(evidence["text"]) in normalized(content),
                    }
                )
        report[path.stem] = {
            "annotated_evidence_n": len(checks),
            "normalized_snippet_match_n": sum(
                x["annotated_text_normalized_substring"] for x in checks
            ),
            "items": checks,
        }
    Path(args.out).write_text(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
