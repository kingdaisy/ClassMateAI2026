#!/usr/bin/env python3
"""Re-measure every retrieval number in Section 3 against the agent's own corpus.

Reproduces Tables 2, 3 and 4 of the midterm report. No network, no model calls.

Usage (from the repo root of ClassMateAI2026-eval):

    python3 remeasure.py \
        --snapshot /path/to/corpus-snapshot.jsonl.gz \
        --bank     eval/permuted_bank.json \
        --benchmark eval/benchmark35.json \
        --workdir  /tmp/remeasure

`--snapshot` is results/agent-2026-11-14/corpus-snapshot.jsonl.gz on the
feat/tool-agent branch. Everything else comes from this repo.

The retriever is corpus/db.py as committed; this script does not reimplement
ranking. It only rebuilds indexes over subsets of the same passages so that
chunking, tokenization and BM25 configuration are identical at every level.
"""

import argparse, collections, gzip, json, os, re, sqlite3, statistics, sys

COLS = ("passage_id,corpus_id,source_type,filename,page_number,"
        "section_index,heading,chunk_index,char_start,char_end,text")

REVIEW = "slides/F26-midterm-review-250p.pdf"
BLOCK = "slides/F26-block"
LEVELS = [
    ("Review deck only",          [REVIEW]),
    ("+ 4 blocks",                [REVIEW] + [f"{BLOCK}{i}-" for i in (1, 2, 3, 4)]),
    ("+ 9 blocks",                [REVIEW] + [f"{BLOCK}{i}-" for i in range(1, 10)]),
    ("All 11 decks",              [REVIEW] + [f"{BLOCK}{i}-" for i in range(1, 11)]),
    ("+ transcript, syllabus",    None),          # None = everything
]

TOPICS = {"1": "Evaluation, classical ML", "2": "Forward computation, CNNs",
          "3": "Losses, gradients, updates", "4": "Init., norm., regularization",
          "5": "RNN, BPTT, LSTM", "6": "Attention, Transformers",
          "7": "Graph neural networks"}


def norm(p):
    """Both question banks spell the same deck differently."""
    if not p:
        return None
    return os.path.basename(str(p)).replace(" (1)", "").strip().lower()


def schema_from(db_py):
    src = open(db_py).read()
    m = re.search(r"(PRAGMA user_version.*?END;)", src, re.S)
    if not m:
        sys.exit(f"could not find the schema in {db_py}")
    return m.group(1)


def load_questions(path):
    d = json.load(open(path))
    if isinstance(d, dict):
        d = d.get("questions") or d.get("items") or list(d.values())[0]
    out = []
    for it in d:
        if it.get("gold_locs"):
            gold = {(norm(g["file"]), int(g["page"])) for g in it["gold_locs"]}
        else:
            gf = norm(it.get("gold_file"))
            gold = {(gf, int(p)) for p in (it.get("gold") or [])}
        if not gold or not it.get("inSlides", True):
            continue
        out.append(dict(id=str(it.get("id")), q=it.get("q") or it.get("question") or "",
                        gold=gold, options=it.get("options") or {},
                        topic=str(it.get("id", "")).split(".")[0]))
    return out


def build(workdir, schema, rows, prefixes, name):
    path = os.path.join(workdir, f"{name}.db")
    if os.path.exists(path):
        os.remove(path)
    con = sqlite3.connect(path)
    con.executescript(schema)
    n = 0
    for r in rows:
        fn = r[3]
        if prefixes is not None and not any(fn == p or fn.startswith(p) for p in prefixes):
            continue
        con.execute(f"INSERT INTO passages ({COLS}) VALUES ({','.join('?' * 11)})", r)
        n += 1
    con.commit()
    con.close()
    return path, n


def score(db, items, form="stem", k=8, deep=16):
    hit = {1: 0, 5: 0, k: 0, deep: 0}
    rec = mrr = 0.0
    never, retrieved = set(), collections.Counter()
    for it in items:
        text = it["q"]
        if form == "options":
            o = it["options"]
            text += " " + " ".join(str(v) for v in (o.values() if isinstance(o, dict) else o))
        try:
            res = db.search(text, k=deep, corpus_id="csci566")
        except Exception:
            res = []
        got = [(norm(r["filename"]), r["page_number"]) for r in res]
        for f, _ in got[:k]:
            retrieved[f] += 1
        rank = next((i + 1 for i, x in enumerate(got) if x in it["gold"]), None)
        for c in hit:
            if rank and rank <= c:
                hit[c] += 1
        rec += len(it["gold"] & set(got[:k])) / len(it["gold"])
        mrr += 1 / rank if rank else 0.0
        if rank is None:
            never.add(it["id"])
    n = len(items)
    return dict(n=n, hit1=hit[1] / n, hit5=hit[5] / n, hit8=hit[k] / n,
                hit16=hit[deep] / n, rec8=rec / n, mrr=mrr / n,
                never=never, retrieved=retrieved)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--snapshot", required=True)
    ap.add_argument("--bank", default="eval/permuted_bank.json")
    ap.add_argument("--benchmark", default="eval/benchmark35.json")
    ap.add_argument("--db-py", default="corpus/db.py")
    ap.add_argument("--workdir", default="/tmp/remeasure")
    a = ap.parse_args()

    os.makedirs(a.workdir, exist_ok=True)
    sys.path.insert(0, os.path.dirname(os.path.abspath(a.db_py)) + "/..")
    from corpus.db import CorpusDB

    schema = schema_from(a.db_py)
    rows, kinds = [], collections.Counter()
    for line in gzip.open(a.snapshot, "rt"):
        d = json.loads(line)
        kinds[d["source_type"]] += 1
        rows.append(tuple(d[c] for c in COLS.split(",")))
    print(f"snapshot: {len(rows)} passages {dict(kinds)}\n")

    bank = load_questions(a.bank)
    bench = load_questions(a.benchmark)

    built = []
    for label, prefixes in LEVELS:
        path, n = build(a.workdir, schema, rows, prefixes, label.replace(" ", "_").replace("+", "p"))
        built.append((label, path, n))

    def table(items, title, cols):
        print(title)
        head = f"{'Indexed material':26s}{'Psg.':>7s}" + "".join(f"{c:>8s}" for c in cols) + f"{'Never':>7s}"
        print(head); print("-" * len(head))
        out = {}
        for label, path, n in built:
            r = score(CorpusDB(path), items)
            out[label] = r
            vals = "".join(f"{r[c]:8.3f}" for c in cols)
            print(f"{label:26s}{n:7d}{vals}{len(r['never']):7d}")
        print()
        return out

    bankres = table(bank, f"167-QUESTION BANK ({len(bank)} gradable)",
                    ["hit1", "hit5", "hit8", "hit16", "rec8", "mrr"])
    table(bench, f"INDEPENDENT BENCHMARK ({len(bench)} gradable)",
          ["hit8", "hit16", "rec8", "mrr"])

    first, last = built[0][0], built[-1][0]
    n1, na = bankres[first]["never"], bankres[last]["never"]
    print(f"NESTED FAILURES: {len(n1 & na)} of {len(n1)} unresolved at '{first}' "
          f"are still unresolved at '{last}'; {len(na - n1)} newly lost; total {len(na)}\n")

    print("QUERY FORM (full index)")
    full = CorpusDB(built[-1][1])
    for form in ("stem", "options"):
        print(f"  {form:8s} hit@8 = {score(full, bank, form=form)['hit8']:.3f}")
    print()

    print("TOPIC BLOCKS (hit@8, percentages)")
    print(f"{'Topic block':30s}{'N':>4s}{'Review':>9s}{'Full':>9s}{'Delta':>9s}")
    agg = {}
    for label, path, _ in (built[0], built[-1]):
        db = CorpusDB(path)
        per = collections.defaultdict(lambda: [0, 0])
        for it in bank:
            res = db.search(it["q"], k=8, corpus_id="csci566")
            got = {(norm(r["filename"]), r["page_number"]) for r in res}
            per[it["topic"]][1] += 1
            if it["gold"] & got:
                per[it["topic"]][0] += 1
        agg[label] = per
    for t in sorted(TOPICS):
        h1, n1_ = agg[first][t]; h2, _ = agg[last][t]
        x, y = 100 * h1 / n1_, 100 * h2 / n1_
        print(f"{TOPICS[t]:30s}{n1_:4d}{x:9.1f}{y:9.1f}{y - x:+9.1f}")
    print()

    con = sqlite3.connect(built[-1][1])
    rev = con.execute("SELECT COUNT(*) FROM passages WHERE filename LIKE '%midterm-review%'").fetchone()[0]
    tot = con.execute("SELECT COUNT(*) FROM passages").fetchone()[0]
    r = bankres[last]["retrieved"]
    share = r[norm(REVIEW)] / sum(r.values())
    print(f"REVIEW DECK: {rev}/{tot} = {rev/tot:.1%} of passages, "
          f"{share:.1%} of retrieved results (over-retrieved {share/(rev/tot):.1f}x)")

    plen = {}
    for f, pg, txt in con.execute("SELECT filename,page_number,text FROM passages WHERE page_number IS NOT NULL"):
        plen[(norm(f), int(pg))] = plen.get((norm(f), int(pg)), 0) + len(txt)
    db = CorpusDB(built[-1][1])
    found, miss = [], []
    for it in bank:
        L = [plen[k] for k in it["gold"] if k in plen]
        if not L:
            continue
        (miss if it["id"] in na else found).append(statistics.median(L))
    print(f"GOLD-PAGE LENGTH: retrieved median {statistics.median(found):.0f} (n={len(found)}), "
          f"never-retrieved median {statistics.median(miss):.0f} (n={len(miss)})")


if __name__ == "__main__":
    main()
