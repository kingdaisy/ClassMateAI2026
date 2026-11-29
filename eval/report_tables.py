#!/usr/bin/env python3
"""One command that turns run files into every table the report and poster need.

    python eval/report_tables.py                      # whatever is on disk now
    python eval/report_tables.py --out results/x      # also write tables.md + summary.json

Add a run by putting one line in RUNS below. A run that is missing, short or
still being written is reported as TBD rather than crashing, so this is safe to
call while something is still running.

Every number is recomputed from the raw records. Nothing is read from a previous
summary, so the tables cannot drift from the data.
"""
import argparse, json, os, sys
from collections import Counter

# label -> (bank file, run file, kind). kind is "agent" or "closedbook".
RUNS = [
    ("闭卷 · 167 练习册",      "eval/permuted_bank.json",        "runs/closedbook-167.jsonl",      "closedbook"),
    ("agent · 167 练习册",     "eval/permuted_bank.json",        "runs/v2-full167-calc-on.jsonl",  "agent"),
    ("闭卷 · 15 held-out",     "eval/extra_out_of_slides.json",  "runs/oos-closedbook.jsonl",      "closedbook"),
    ("agent · 15 held-out",    "eval/extra_out_of_slides.json",  "runs/oos-agent.jsonl",           "agent"),
    ("闭卷 · 50 期中",         "eval/midterm-mc-50.json",        "runs/mid-closedbook.jsonl",      "closedbook"),
    ("agent · 50 期中",        "eval/midterm-mc-50.json",        "runs/mid-agent.jsonl",           "agent"),
    ("agent · 56 计算题 关",   "eval/bank-computational-56.json","runs/v2-calc-off.jsonl",         "agent"),
    ("agent · 56 计算题 开",   "eval/bank-computational-56.json","runs/v2-calc-on.jsonl",          "agent"),
]

# (标签, 闭卷 run, agent run, bank) —— 用于 2x2 矩阵
MATRICES = [
    ("167 练习册", "runs/closedbook-167.jsonl", "runs/v2-full167-calc-on.jsonl", "eval/permuted_bank.json"),
    ("15 held-out", "runs/oos-closedbook.jsonl", "runs/oos-agent.jsonl", "eval/extra_out_of_slides.json"),
    ("50 期中",     "runs/mid-closedbook.jsonl", "runs/mid-agent.jsonl", "eval/midterm-mc-50.json"),
]

# (标签, A run, B run, bank) —— 单变量 A/B
ABS = [("计算器 开/关 · 56 计算题",
        "runs/v2-calc-off.jsonl", "runs/v2-calc-on.jsonl",
        "eval/bank-computational-56.json", "关", "开")]


def load_bank(p):
    if not os.path.exists(p):
        return None
    d = json.load(open(p))
    items = d if isinstance(d, list) else (d.get("questions") or d.get("items") or [])
    return {q["id"]: q for q in items}


def load_run(p, kind):
    """-> list of {id, state, choice} ; state in right/wrong/declined/error."""
    if not os.path.exists(p):
        return None
    out = []
    for line in open(p):
        line = line.strip()
        if not line:
            continue
        try:
            r = json.loads(line)
        except ValueError:          # a half-written final line while a run is live
            continue
        out.append((r, kind))
    return out


def grade(records, bank):
    """Normalise both record shapes into one verdict per question."""
    rows = []
    for r, kind in records:
        qid = r["id"]
        gold = (bank.get(qid) or {}).get("answer")
        if kind == "closedbook":
            if r.get("error"):
                rows.append((qid, "error", None)); continue
            if r.get("abstained"):
                rows.append((qid, "declined", None)); continue
            ch = r.get("choice")
        else:
            res = r["trace"]["result"]
            st = res.get("status")
            if st == "abstained":
                rows.append((qid, "declined", None)); continue
            if st != "answered":
                rows.append((qid, "error", None)); continue
            ch = res.get("choice")
        rows.append((qid, "right" if ch == gold else "wrong", ch))
    return rows


def summarize(rows, n_bank):
    c = Counter(s for _, s, _ in rows)
    done = len(rows)
    answered = c["right"] + c["wrong"]
    return dict(
        done=done, bank=n_bank,
        answered=answered, correct=c["right"], wrong=c["wrong"],
        declined=c["declined"], error=c["error"],
        accuracy=100 * c["right"] / done if done else 0.0,
        precision=100 * c["right"] / answered if answered else None,
    )


def agent_detail(records):
    sub = passed = acc = rej = calls = 0
    tools = Counter(); toolfail = Counter()
    for r, kind in records:
        if kind != "agent":
            continue
        tr = r["trace"]
        calls += len(tr.get("model_calls", []))
        for a in tr.get("agent_actions", []):
            tools[a.get("action")] += 1
        for o in tr.get("tool_observations", []):
            if o.get("action") == "submit_answer":
                sub += 1
                if not o.get("feedback"):
                    passed += 1
                if o.get("review") is not None:
                    acc += 1 if o.get("accepted") else 0
                    rej += 0 if o.get("accepted") else 1
            elif o.get("feedback"):
                toolfail[str(o["feedback"])[:46]] += 1
    return dict(sub=sub, passed=passed, rev_ok=acc, rev_no=rej,
                calls=calls, tools=dict(tools), toolfail=toolfail)


def pct(x):
    return "TBD" if x is None else f"{x:.1f}%"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", help="目录：额外写出 tables.md 与 summary.json")
    args = ap.parse_args()

    L = []
    def p(s=""):
        L.append(s); print(s)

    summary = {"conditions": {}, "matrices": {}, "ab": {}}

    p("# 评测结果表\n")
    p("每个数字都从原始记录重算。缺的文件显示 TBD，不影响其余表格。\n")

    # ---------- 表一：各条件总览 ----------
    p("## 一、各条件总览\n")
    p("| 条件 | 进度 | 答出 | 答对 | 答错 | 弃答 | 未产出 | accuracy | 答出的正确率 |")
    p("|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    for label, bankp, runp, kind in RUNS:
        bank = load_bank(bankp)
        recs = load_run(runp, kind)
        if bank is None or not recs:
            p(f"| {label} | TBD | | | | | | TBD | TBD |")
            summary["conditions"][label] = None
            continue
        rows = grade(recs, bank)
        s = summarize(rows, len(bank))
        flag = "" if s["done"] == s["bank"] else f" ⏳"
        p(f"| {label} | {s['done']}/{s['bank']}{flag} | {s['answered']} | **{s['correct']}** | "
          f"{s['wrong']} | {s['declined']} | {s['error']} | {pct(s['accuracy'])} | **{pct(s['precision'])}** |")
        summary["conditions"][label] = s
    p()

    # ---------- 表二：2x2 ----------
    p("## 二、agent 在闭卷对/错的题上做了什么\n")
    for label, cbp, agp, bankp in MATRICES:
        bank = load_bank(bankp)
        cbr = load_run(cbp, "closedbook"); agr = load_run(agp, "agent")
        p(f"### {label}\n")
        if bank is None or not cbr or not agr:
            p("TBD —— 缺少闭卷或 agent 的记录\n"); summary["matrices"][label] = None; continue
        cb = {q: s for q, s, _ in grade(cbr, bank)}
        ag = {q: s for q, s, _ in grade(agr, bank)}
        common = set(cb) & set(ag)
        cell = Counter()
        for q in common:
            cb_ok = cb[q] == "right"
            a = ag[q] if ag[q] in ("right", "wrong") else "declined"
            cell[(cb_ok, a)] += 1
        n1 = sum(cell[(True, k)] for k in ("right", "wrong", "declined"))
        n0 = sum(cell[(False, k)] for k in ("right", "wrong", "declined"))
        p("| | agent 答对 | agent 答错 | agent 不答 | 共 |")
        p("|---|---:|---:|---:|---:|")
        p(f"| 闭卷答**对** | {cell[(True,'right')]} | {cell[(True,'wrong')]} | {cell[(True,'declined')]} | {n1} |")
        p(f"| 闭卷答**错** | {cell[(False,'right')]} | **{cell[(False,'wrong')]}** | {cell[(False,'declined')]} | {n0} |")
        dh = 100*cell[(False,'declined')]/n0 if n0 else 0
        de = 100*cell[(True,'declined')]/n1 if n1 else 0
        p(f"\n弃答选择性：难题 **{dh:.0f}%** vs 简单题 **{de:.0f}%** ｜ "
          f"救回 {cell[(False,'right')]}，赔掉 {cell[(True,'wrong')]}\n")
        summary["matrices"][label] = {f"{a}_{b}": v for (a, b), v in cell.items()} | \
                                     {"decline_hard_pct": dh, "decline_easy_pct": de}

    # ---------- 表三：A/B ----------
    p("## 三、单变量 A/B\n")
    for label, ap_, bp_, bankp, la, lb in ABS:
        bank = load_bank(bankp)
        ra = load_run(ap_, "agent"); rb = load_run(bp_, "agent")
        p(f"### {label}\n")
        if bank is None or not ra or not rb:
            p("TBD\n"); summary["ab"][label] = None; continue
        sa = summarize(grade(ra, bank), len(bank))
        sb = summarize(grade(rb, bank), len(bank))
        da = agent_detail(ra); db = agent_detail(rb)
        p(f"| 指标 | {la} | {lb} |")
        p("|---|---:|---:|")
        for k, lab in (("answered","答出"),("correct","答对"),("accuracy","accuracy"),
                       ("precision","答出的正确率")):
            va, vb = sa[k], sb[k]
            if k in ("accuracy","precision"): va, vb = pct(va), pct(vb)
            p(f"| {lab} | {va} | {vb} |")
        p(f"| 提交 / 过格式闸 | {da['sub']} / {da['passed']} | {db['sub']} / {db['passed']} |")
        p(f"| 审查 通过 / 拒绝 | {da['rev_ok']} / {da['rev_no']} | {db['rev_ok']} / {db['rev_no']} |")
        p(f"| 模型调用 | {da['calls']} | {db['calls']} |")
        p()
        summary["ab"][label] = {la: sa, lb: sb}

    # ---------- 表四：agent 运行细节 ----------
    p("## 四、agent 运行细节\n")
    p("| 运行 | 提交 | 过格式闸 | 审查通过 | 审查拒绝 | 模型调用 | 每题 |")
    p("|---|---:|---:|---:|---:|---:|---:|")
    for label, bankp, runp, kind in RUNS:
        if kind != "agent":
            continue
        recs = load_run(runp, kind)
        if not recs:
            p(f"| {label} | TBD | | | | | |"); continue
        d = agent_detail(recs)
        n = len(recs)
        gate = f"{d['passed']} ({100*d['passed']/d['sub']:.0f}%)" if d["sub"] else "—"
        p(f"| {label} | {d['sub']} | {gate} | {d['rev_ok']} | {d['rev_no']} | "
          f"{d['calls']} | {d['calls']/n:.1f} |")
    p()

    # ---------- 表五：工具失败原因 ----------
    p("## 五、工具调用失败原因\n")
    for label, bankp, runp, kind in RUNS:
        if kind != "agent":
            continue
        recs = load_run(runp, kind)
        if not recs:
            continue
        tf = agent_detail(recs)["toolfail"]
        if not tf:
            continue
        p(f"**{label}**\n")
        p("| 原因 | 次数 |"); p("|---|---:|")
        for k, v in tf.most_common(6):
            p(f"| `{k}` | {v} |")
        p()

    if args.out:
        os.makedirs(args.out, exist_ok=True)
        open(os.path.join(args.out, "tables.md"), "w").write("\n".join(L) + "\n")
        json.dump(summary, open(os.path.join(args.out, "summary.json"), "w"),
                  indent=2, ensure_ascii=False)
        print(f"\n写出 {args.out}/tables.md 与 summary.json", file=sys.stderr)


if __name__ == "__main__":
    main()
