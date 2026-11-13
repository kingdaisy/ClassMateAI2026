"""Retrieval-only evaluation: does BM25 surface the annotated gold pages?

This condition needs Part 1 (the SQLite index) and the question bank only.
It does not call Part 2 and it does not call a language model, so it can run
before the branches merge and it costs nothing per question.

Why it matters: closed-book already answers 79.6% of this bank, so answer
accuracy has little headroom left to measure. Retrieval recall uses all 167
questions and measures source selection directly, which is the actual
research question.

Usage (from the repository root):

    python eval/run_retrieval.py eval/permuted_bank.json --db corpus/course.db
    python eval/run_retrieval.py eval/permuted_bank.json --db corpus/course.db \
        --query both --ks 1,3,5,8,16 --out results/retrieval

Outputs <out>/retrieval_items.csv (one row per question per query form) and
<out>/retrieval_summary.csv, and prints the summary table.
"""

import argparse
import csv
import json
import os
import sys
from collections import defaultdict


# Same rule as adapters.page_hit: pages must match, filenames must not conflict.
def _match(got, gold):
    return got["page"] == gold["page"] and not (
        got["file"] and gold["file"] and got["file"] != gold["file"]
    )


def _hit(locs, gold):
    return any(_match(l, g) for l in locs for g in [gold])


def _basename(p):
    """Normalize: the two question banks spell the same deck differently
    (`F26-midterm-review-250p.pdf` vs `... (1).pdf`)."""
    if not p:
        return None
    name = os.path.basename(p)
    return name.replace(" (1)", "").strip().lower()


def build_query(item, form):
    """stem = question only; options = question plus the four choices."""
    if form == "stem":
        return item["q"]
    opts = item.get("options") or {}
    tail = " ".join(opts.get(k, "") for k in ("A", "B", "C", "D"))
    return f'{item["q"]} {tail}'.strip()


def evaluate(bank, db, *, corpus_id, ks, form, top):
    kmax = max(ks + [top])
    rows = []
    for item in bank:
        gold_pages = item.get("gold") or []
        if not gold_pages or not item.get("inSlides", True):
            continue  # out-of-slides questions have no page to find
        gold = [{"file": _basename(item.get("gold_file")), "page": int(p)} for p in gold_pages]

        hits = db.search(build_query(item, form), k=kmax, corpus_id=corpus_id)
        got = [
            {"file": _basename(h.get("filename")), "page": h.get("page_number")}
            for h in hits
            if h.get("page_number") is not None
        ]

        # rank of the first retrieved passage that matches any gold page
        first = next(
            (i + 1 for i, l in enumerate(got) if any(_match(l, g) for g in gold)), None
        )

        row = {
            "id": item["id"],
            "part": str(item["id"]).split(".")[0],
            "query_form": form,
            "gold_pages": "|".join(str(p) for p in gold_pages),
            "gold_file": item.get("gold_file") or "",
            "n_gold": len(gold),
            "first_hit_rank": first or "",
            "retrieved_pages": "|".join(str(l["page"]) for l in got[:top]),
        }
        for k in ks:
            topk = got[:k]
            found = sum(1 for g in gold if _hit(topk, g))
            row[f"hit@{k}"] = 1 if found else 0
            row[f"recall@{k}"] = round(found / len(gold), 4)
        rows.append(row)
    return rows


def summarize(rows, ks, by=None):
    groups = defaultdict(list)
    for r in rows:
        groups[r[by] if by else "all"].append(r)
    out = []
    for name, rs in sorted(groups.items()):
        s = {"group": name, "n": len(rs)}
        for k in ks:
            s[f"hit@{k}"] = round(sum(r[f"hit@{k}"] for r in rs) / len(rs), 4)
            s[f"recall@{k}"] = round(sum(r[f"recall@{k}"] for r in rs) / len(rs), 4)
        ranked = [r["first_hit_rank"] for r in rs if r["first_hit_rank"]]
        s["mrr"] = round(sum(1 / r for r in ranked) / len(rs), 4) if ranked else 0.0
        s["never_found"] = sum(1 for r in rs if not r["first_hit_rank"])
        out.append(s)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("bank")
    ap.add_argument("--db", default="corpus/course.db", help="Part 1 SQLite file")
    ap.add_argument("--corpus-id", default=None, help="None searches every corpus")
    ap.add_argument("--ks", default="1,3,5,8", help="cutoffs, comma separated")
    ap.add_argument("--top", type=int, default=8, help="how many pages to record per question")
    ap.add_argument(
        "--query",
        choices=["stem", "options", "both"],
        default="both",
        help="query text: question only, question+options, or run each and compare",
    )
    ap.add_argument("--out", default="results/retrieval")
    ap.add_argument("--repo-root", default=".")
    args = ap.parse_args()

    sys.path.insert(0, os.path.abspath(args.repo_root))
    from corpus.db import CorpusDB  # noqa: E402  (needs repo root on sys.path)

    ks = [int(x) for x in args.ks.split(",") if x.strip()]
    bank = json.load(open(args.bank, encoding="utf-8"))
    if isinstance(bank, dict):
        bank = bank.get("items", [])

    db = CorpusDB(args.db)
    forms = ["stem", "options"] if args.query == "both" else [args.query]

    rows = []
    for form in forms:
        rows += evaluate(bank, db, corpus_id=args.corpus_id, ks=ks, form=form, top=args.top)

    if not rows:
        print("No gradable questions. Check that the bank has gold pages and inSlides=true.")
        return 1

    os.makedirs(args.out, exist_ok=True)
    item_path = os.path.join(args.out, "retrieval_items.csv")
    with open(item_path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)

    summary = []
    for form in forms:
        sub = [r for r in rows if r["query_form"] == form]
        for s in summarize(sub, ks):
            summary.append({"query_form": form, **s})
        for s in summarize(sub, ks, by="part"):
            summary.append({"query_form": form, **s, "group": "part " + s["group"]})

    sum_path = os.path.join(args.out, "retrieval_summary.csv")
    with open(sum_path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(summary[0].keys()))
        w.writeheader()
        w.writerows(summary)

    cols = ["query_form", "group", "n"] + [f"hit@{k}" for k in ks] + ["mrr", "never_found"]
    width = {c: max(len(c), *(len(str(s.get(c, ""))) for s in summary)) for c in cols}
    print()
    print("  ".join(c.ljust(width[c]) for c in cols))
    print("  ".join("-" * width[c] for c in cols))
    for s in summary:
        print("  ".join(str(s.get(c, "")).ljust(width[c]) for c in cols))
    print(f"\nwrote {item_path}\nwrote {sum_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
