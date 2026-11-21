#!/usr/bin/env python3
"""Routing accuracy: did the agent go to the right source for each question?

Three ground-truth classes, taken from the question metadata, never from the run:

    course   the answer is in the slides            -> expect path "slide"
    web      the answer requires an external source -> expect path "web" or "mixed"
    abstain  the slides cannot support an answer    -> expect path "none"

The agent reports four answered paths (backend/course_workflow/agent.py): it
derives them from the ``kind`` of the passages it actually cited, so "mixed"
means the answer cited both course and web evidence. grade.py only buckets
slide/web/none, which silently drops "mixed" and "calculation"; this script
keeps every path as its own column so nothing disappears.

Usage:

    python3 eval/routing.py --runs results/agent/runs.jsonl \
        --bank eval/permuted_bank.json \
        --benchmark ../ClassMateAI2026-testing-data/data/evaluation/csci566_pilot_v1/benchmark.json \
        --web ../ClassMateAI2026-testing-data/data/evaluation/csci566_pilot_v1/web_search_openended_v1.json

Only --runs is required; any question file that is given contributes its items.
Questions with no run record are reported as "missing" and stay in the
denominator, so an unfinished run cannot inflate the score.
"""

import argparse, json, os, sys
from collections import Counter, defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from adapters import normalize

PATHS = ["slide", "web", "mixed", "calculation", "none", "error", "missing"]
# What counts as correct for each expected class.
ACCEPT = {"course": {"slide"}, "web": {"web", "mixed"}, "abstain": {"none"}}


def _items(blob):
    if isinstance(blob, list):
        return blob
    return blob.get("questions") or blob.get("items") or list(blob.values())[0]


def expected_routes(bank=None, benchmark=None, web=None):
    """Map question id -> expected class, from the question metadata only."""
    exp = {}
    if bank:
        for q in _items(json.load(open(bank, encoding="utf-8"))):
            if q.get("inSlides") is True and q.get("gold"):
                exp[str(q["id"])] = "course"
    if benchmark:
        for q in _items(json.load(open(benchmark, encoding="utf-8"))):
            qid = str(q.get("question_id") or q.get("id"))
            if q.get("expected_behavior") == "abstain":
                exp[qid] = "abstain"
            elif q.get("source_mode") == "web_search":
                exp[qid] = "web"
            elif q.get("gold_evidence"):
                exp[qid] = "course"
    if web:
        for q in _items(json.load(open(web, encoding="utf-8"))):
            exp[str(q.get("question_id") or q.get("id"))] = "web"
    return exp


def actual_routes(runs, condition=None):
    """Map question id -> observed path, using the same adapter grade.py uses."""
    out = {}
    for i, line in enumerate(open(runs, encoding="utf-8"), 1):
        line = line.strip()
        if not line:
            continue
        try:
            rec = normalize(json.loads(line))
        except Exception as e:
            sys.exit(f"{runs}:{i}: cannot read record ({e})")
        if condition and rec.get("condition") != condition:
            continue
        if rec.get("error"):
            out[str(rec["id"])] = "error"
        else:
            out[str(rec["id"])] = rec.get("path") or "missing"
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", required=True)
    ap.add_argument("--bank")
    ap.add_argument("--benchmark")
    ap.add_argument("--web")
    ap.add_argument("--condition", help="only score this condition")
    ap.add_argument("--csv", help="write per-question rows here")
    a = ap.parse_args()

    exp = expected_routes(a.bank, a.benchmark, a.web)
    if not exp:
        sys.exit("no question files given; pass at least one of --bank/--benchmark/--web")
    act = actual_routes(a.runs, a.condition)

    table = defaultdict(Counter)
    rows = []
    for qid, want in sorted(exp.items()):
        got = act.get(qid, "missing")
        table[want][got] += 1
        rows.append((qid, want, got, got in ACCEPT[want]))

    width = max(len(p) for p in PATHS) + 2
    print(f"\nROUTING  ({len(exp)} questions"
          + (f", condition={a.condition}" if a.condition else "") + ")\n")
    print(" " * 10 + "".join(f"{p:>{width}}" for p in PATHS))
    for want in ("course", "web", "abstain"):
        if want not in table:
            continue
        print(f"{want:<10}" + "".join(f"{table[want][p]:>{width}}" for p in PATHS))

    print()
    total_ok = total_n = 0
    for want in ("course", "web", "abstain"):
        if want not in table:
            continue
        n = sum(table[want].values())
        ok = sum(table[want][p] for p in ACCEPT[want])
        total_ok += ok
        total_n += n
        miss = table[want]["missing"] + table[want]["error"]
        print(f"  {want:<8} {ok}/{n} = {ok/n:.3f}"
              + (f"   ({miss}未完成，仍计入分母)" if miss else ""))
    print(f"\n  overall  {total_ok}/{total_n} = {total_ok/total_n:.3f}")

    unscored = set(act) - set(exp)
    if unscored:
        print(f"\n  {len(unscored)} run records had no expected route and were ignored")

    if a.csv:
        import csv
        with open(a.csv, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["id", "expected", "actual", "correct"])
            w.writerows(rows)
        print(f"\n  per-question rows -> {a.csv}")


if __name__ == "__main__":
    main()
