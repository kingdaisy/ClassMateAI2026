"""Score open-ended runs on Part 2's dev pack and build a blinded human-rating sheet.

Usage:
    python grade_open.py data/evaluation/course_path_dev_v1 runs/open.jsonl out_dir

Automatic (no human needed):
  - status match: expected answered/abstained vs actual
  - citation hit: cited page in gold_evidence_pages (filename + one-based pdf_page)
  - cited only "related but insufficient" pages

Human (blinded): rating_sheet.csv has shuffled rows with condition hidden; the
mapping is in rating_key.csv. Score each row against required_answer_units and
prohibited_claims, which come from answer_keys.jsonl. Fix the rubric before
scoring and re-score a random 20% a week later for self-consistency.
"""
import csv
import json
import os
import random
import sys
from collections import Counter, defaultdict
from pathlib import Path

from adapters import normalize, page_hit

SEED = 20261106


def jl(path):
    return [json.loads(l) for l in open(path, encoding="utf-8") if l.strip()]


def locs(pages):
    return [{"file": p["filename"], "page": int(p["pdf_page"])} for p in pages or []]


def main():
    pack, run_path = Path(sys.argv[1]), sys.argv[2]
    out = Path(sys.argv[3] if len(sys.argv) > 3 else "open_results")
    out.mkdir(parents=True, exist_ok=True)
    keys = {k["id"]: k for k in jl(pack / "answer_keys.jsonl")}
    questions = {q["id"]: q for q in jl(pack / "questions.jsonl")}
    recs = [normalize(r) for r in jl(run_path)]
    bad = sorted({r["id"] for r in recs if r["id"] not in keys})
    if bad:
        sys.exit(f"ids not in the dev pack: {bad[:5]}")

    groups = defaultdict(list)
    for r in recs:
        groups[r["condition"]].append(r)

    L = ["# Open-ended dev set (course_path_dev_v1)", "",
         "> Development set (18 items). Not held-out; report as qualitative/acceptance evidence.", ""]
    if any(r["mock"] for r in recs):
        L += ["> ⚠️ **MOCK DATA — do not report.**", ""]
    L += ["| condition | n | errors | status match | should answer → answered | should abstain → abstained "
          "| citation hit | cited only related pages |", "|---|---|---|---|---|---|---|---|"]
    for c, rs in groups.items():
        ok = [r for r in rs if not r["error"]]
        actual = lambda r: "abstained" if r["path"] == "none" else "answered"
        match = sum(actual(r) == keys[r["id"]]["expected_status"] for r in ok)
        exp_ans = [r for r in ok if keys[r["id"]]["expected_status"] == "answered"]
        exp_abs = [r for r in ok if keys[r["id"]]["expected_status"] == "abstained"]
        ans_ok = sum(actual(r) == "answered" for r in exp_ans)
        abs_ok = sum(actual(r) == "abstained" for r in exp_abs)
        cite = [r for r in exp_ans if actual(r) == "answered" and keys[r["id"]]["gold_evidence_pages"]]
        hit = sum(page_hit(r["citations"], locs(keys[r["id"]]["gold_evidence_pages"])) for r in cite)
        rel_only = sum(1 for r in cite
                       if not page_hit(r["citations"], locs(keys[r["id"]]["gold_evidence_pages"]))
                       and page_hit(r["citations"], locs(keys[r["id"]].get("related_but_insufficient_pages"))))
        f = lambda a, b: f"{a}/{b}" if b else "—"
        L.append(f"| {c} | {len(rs)} | {len(rs) - len(ok)} | {f(match, len(ok))} | {f(ans_ok, len(exp_ans))} "
                 f"| {f(abs_ok, len(exp_abs))} | {f(hit, len(cite))} | {f(rel_only, len(cite))} |")
    L.append("")
    cats = Counter(k["category"] for k in keys.values())
    L.append("Categories: " + ", ".join(f"{k} {v}" for k, v in sorted(cats.items())))
    (out / "open_report.md").write_text("\n".join(L), encoding="utf-8")

    rows = [r for r in recs if not r["error"]]
    random.Random(SEED).shuffle(rows)
    with open(out / "rating_sheet.csv", "w", newline="", encoding="utf-8") as fs, \
         open(out / "rating_key.csv", "w", newline="", encoding="utf-8") as fk:
        ws, wk = csv.writer(fs), csv.writer(fk)
        ws.writerow(["item", "question", "system_output", "required_answer_units", "prohibited_claims",
                     "expected_status", "units_covered (0..n)", "prohibited_claim_present (0/1)",
                     "unsupported_claim_present (0/1)", "notes"])
        wk.writerow(["item", "question_id", "condition", "run_id"])
        for i, r in enumerate(rows, 1):
            k = keys[r["id"]]
            code = f"R{i:03d}"
            ws.writerow([code, questions[r["id"]]["question"], r["answer_text"] or "",
                         " | ".join(k.get("required_answer_units") or []),
                         " | ".join(k.get("prohibited_claims") or []), k["expected_status"], "", "", "", ""])
            wk.writerow([code, r["id"], r["condition"], r["run_id"] or ""])
    print("\n".join(L))
    print(f"\nrating sheet: {out / 'rating_sheet.csv'} (key kept separately in rating_key.csv)")


if __name__ == "__main__":
    main()
