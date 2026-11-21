"""Grade multiple-choice runs against the shuffled bank.

Usage:
    python grade.py permuted_bank.json runs.jsonl [out_dir]

runs.jsonl may mix any formats adapters.normalize understands:
  - run_system.py output (Part 2 trace wrapped with id + condition)
  - run_closedbook.py output
Several files can be concatenated; records are grouped by "condition".

Outputs: report.md, summary.csv, risk_coverage.csv
"""
import csv
import json
import os
import sys
from collections import Counter, defaultdict

from adapters import normalize, page_hit, page_recall

DEFAULT_GOLD_FILE = "F26-midterm-review-250p.pdf"


def load_bank(path):
    bank = {}
    for x in json.load(open(path, encoding="utf-8")):
        if x.get("gold_locs"):
            gold = [{"file": g.get("file"), "page": int(g["page"])} for g in x["gold_locs"]]
        else:
            f = x.get("gold_file", DEFAULT_GOLD_FILE)
            gold = [{"file": f, "page": int(p)} for p in x.get("gold") or []]
        x["_gold"] = gold
        bank[str(x["id"])] = x
    return bank


def load_runs(path):
    out = []
    for i, line in enumerate(open(path, encoding="utf-8"), 1):
        line = line.strip()
        if not line:
            continue
        try:
            out.append(normalize(json.loads(line)))
        except Exception as e:
            sys.exit(f"{path}:{i}: cannot read record ({e})")
    return out


def pct(a, b):
    return None if not b else a / b


def fmt(x):
    return "—" if x is None else f"{x * 100:.1f}%"


def risk_coverage(items):
    items = sorted(items, key=lambda t: -t[0])
    n = len(items)
    if not n:
        return [], None
    pts, wrong, area = [], 0, 0.0
    for i, (s, ok) in enumerate(items, 1):
        wrong += 0 if ok else 1
        pts.append((s, i / n, wrong / i))
        area += (wrong / i) / n
    return pts, area


def grade_condition(bank, recs):
    n = len(recs)
    errors = [r for r in recs if r["error"]]
    ok = [r for r in recs if not r["error"]]

    def abst(r):
        return r["path"] == "none"

    def right(r):
        return not abst(r) and r["choice"] == bank[r["id"]]["answer"]

    answered = [r for r in ok if not abst(r)]
    correct = [r for r in answered if right(r)]
    paths = Counter("none" if abst(r) else (r["path"] or "?") for r in ok)
    unparsed = sum(1 for r in answered if r["choice"] is None)

    by_path = {p: (sum(right(r) for r in answered if r["path"] == p),
                   sum(1 for r in answered if r["path"] == p)) for p in ("slide", "web", "mixed", "calculation")}

    hit = rec_sum = cite_n = 0
    ret_hit = ret_n = 0
    for r in answered:
        gold = bank[r["id"]]["_gold"]
        if not gold:
            continue
        if r["path"] in ("slide", "mixed"):   # mixed cites course pages too
            cite_n += 1
            hit += page_hit(r["citations"], gold)
            rec_sum += page_recall(r["citations"], gold)
    for r in ok:
        gold = bank[r["id"]]["_gold"]
        if gold and r["retrieved"]:
            ret_n += 1
            ret_hit += page_hit(r["retrieved"], gold)

    in_slides = [r for r in ok if bank[r["id"]].get("inSlides") is True]
    wrong_abst = sum(abst(r) for r in in_slides)

    web = [r for r in answered if r["path"] in ("web", "mixed")]
    labeled = sum(1 for r in web if r["labeled_background"] is True)

    table = defaultdict(int)
    for r in ok:
        flag = bank[r["id"]].get("inSlides")
        actual = "none" if abst(r) else r["path"]
        if flag is not None and actual:   # keep mixed/calculation visible
            table[("in slides" if flag else "not in slides", actual)] += 1

    scored = [(float(r["gate_score"]), right(r)) for r in ok if r["gate_score"] is not None]
    curve, aurc = risk_coverage(scored)

    lat = [r["latency_ms"] for r in ok if r["latency_ms"] is not None]
    calls = [r["llm_calls"] for r in ok if r["llm_calls"] is not None]

    return {
        "n": n, "errors": len(errors), "error_kinds": Counter(r["error"] for r in errors),
        "acc_all": pct(len(correct), n), "acc_answered": pct(len(correct), len(answered)),
        "paths": paths, "unparsed": unparsed, "by_path": by_path,
        "cite_hit": pct(hit, cite_n), "cite_recall": pct(rec_sum, cite_n), "cite_n": cite_n,
        "retrieval_hit": pct(ret_hit, ret_n), "retrieval_n": ret_n,
        "wrong_abst": pct(wrong_abst, len(in_slides)), "wrong_abst_n": (wrong_abst, len(in_slides)),
        "label_honesty": pct(labeled, len(web)), "web_n": len(web),
        "table": table, "aurc": aurc, "curve": curve, "scored_n": len(scored),
        "decisions": Counter(r["decision"] for r in ok if r["decision"]),
        "latency_ms": sum(lat) / len(lat) if lat else None,
        "llm_calls": sum(calls) / len(calls) if calls else None,
        "models": sorted({r["model"] for r in recs if r["model"]}),
    }


def main():
    bank_path, run_path = sys.argv[1], sys.argv[2]
    out_dir = sys.argv[3] if len(sys.argv) > 3 else "."
    os.makedirs(out_dir, exist_ok=True)
    bank = load_bank(bank_path)
    recs = load_runs(run_path)

    unknown = sorted({r["id"] for r in recs if r["id"] not in bank})
    if unknown:
        sys.exit(f"ids not in the bank: {unknown[:5]}")

    groups = defaultdict(list)
    for r in recs:
        groups[r["condition"]].append(r)
    res = {c: grade_condition(bank, rs) for c, rs in groups.items()}
    mock = any(r["mock"] for r in recs)

    L = ["# Results", ""]
    if mock:
        L += ["> ⚠️ **MOCK DATA — for testing the scripts only. Do not report these numbers.**", ""]
    L += ["| condition | model | n | errors | acc (abstain = wrong) | acc (answered) | slide / web / mixed / calc / none "
          "| citation hit | retrieval hit | wrong abstain | AURC |",
          "|---|---|---|---|---|---|---|---|---|---|---|"]
    for c, s in res.items():
        p = s["paths"]
        aurc = "—" if s["aurc"] is None else f"{s['aurc']:.3f}"
        L.append(f"| {c} | {', '.join(s['models']) or '—'} | {s['n']} | {s['errors']} | {fmt(s['acc_all'])} "
                 f"| {fmt(s['acc_answered'])} | {p.get('slide', 0)} / {p.get('web', 0)} / {p.get('mixed', 0)} "
                 f"/ {p.get('calculation', 0)} / {p.get('none', 0)} "
                 f"| {fmt(s['cite_hit'])} | {fmt(s['retrieval_hit'])} | {fmt(s['wrong_abst'])} | {aurc} |")
    L.append("")

    for c, s in res.items():
        L += [f"## {c}", ""]
        for p, (a, b) in s["by_path"].items():
            if b:
                L.append(f"- {p}-path accuracy: {fmt(pct(a, b))} ({a}/{b})")
        if s["cite_n"]:
            L.append(f"- citation hit: {fmt(s['cite_hit'])}, page recall: {fmt(s['cite_recall'])} ({s['cite_n']} items)")
        if s["retrieval_n"]:
            L.append(f"- retrieval hit (gold page among retrieved): {fmt(s['retrieval_hit'])} ({s['retrieval_n']} items)")
        a, b = s["wrong_abst_n"]
        L.append(f"- wrong abstention (answer is in slides): {fmt(s['wrong_abst'])} ({a}/{b})")
        if s["web_n"]:
            L.append(f"- web answers labeled as not-from-slides: {fmt(s['label_honesty'])} ({s['web_n']})")
        if s["unparsed"]:
            L.append(f"- answered but no A–D letter found: {s['unparsed']}")
        if s["decisions"]:
            L.append(f"- gate decisions: {dict(s['decisions'])}")
        if s["errors"]:
            L.append(f"- errors: {dict(s['error_kinds'])}")
        if s["scored_n"] == 0 and c != "closed-book":
            L.append("- risk–coverage: no continuous gate score in records (needs evidence_assessment.confidence)")
        if s["latency_ms"] is not None:
            L.append(f"- mean latency: {s['latency_ms']:.0f} ms; mean model calls: {s['llm_calls']:.2f}")
        if any(s["table"].values()):
            cols = [c2 for c2 in ("slide", "web", "mixed", "calculation", "none")
                    if any(s["table"][(r2, c2)] for r2 in ("in slides", "not in slides"))]
            L += ["", "| | " + " | ".join(cols) + " |", "|---|" + "---|" * len(cols)]
            for row in ("in slides", "not in slides"):
                L.append("| " + row + " | "
                         + " | ".join(str(s["table"][(row, c2)]) for c2 in cols) + " |")
        L.append("")

    open(os.path.join(out_dir, "report.md"), "w", encoding="utf-8").write("\n".join(L))
    with open(os.path.join(out_dir, "summary.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["condition", "model", "n", "errors", "acc_all", "acc_answered", "slide", "web", "none",
                    "cite_hit", "cite_recall", "retrieval_hit", "wrong_abst", "label_honesty", "aurc",
                    "latency_ms", "llm_calls", "mock"])
        for c, s in res.items():
            p = s["paths"]
            w.writerow([c, ";".join(s["models"]), s["n"], s["errors"], s["acc_all"], s["acc_answered"],
                        p.get("slide", 0), p.get("web", 0), p.get("none", 0), s["cite_hit"], s["cite_recall"],
                        s["retrieval_hit"], s["wrong_abst"], s["label_honesty"], s["aurc"],
                        s["latency_ms"], s["llm_calls"], mock])
    with open(os.path.join(out_dir, "risk_coverage.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["condition", "threshold", "coverage", "risk"])
        for c, s in res.items():
            for t, cov, risk in s["curve"]:
                w.writerow([c, t, cov, risk])
    print("\n".join(L))


if __name__ == "__main__":
    main()
