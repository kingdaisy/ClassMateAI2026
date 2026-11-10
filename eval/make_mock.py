"""生成假数据，只用来验证判卷脚本能跑通。所有记录都带 "mock": true。

用法:
    python make_mock.py
会在 mock/ 下生成 mock_bank.json 和 mock_records.jsonl
"""
import json
import random

rng = random.Random(0)
bank = []
for i in range(40):
    in_slides = i < 32
    gold = [rng.randint(6, 249)] if in_slides else []
    bank.append({"id": f"m{i}", "q": f"mock question {i}",
                 "options": {k: f"opt {k}" for k in "ABCD"},
                 "answer": rng.choice("ABCD"), "gold": gold, "inSlides": in_slides})
json.dump(bank, open("mock/mock_bank.json", "w"), indent=1)

# 记录必须基于打乱后的题库生成
from permute_bank import permute
bank = permute(bank)

recs = []
for cond in ("closed-book", "slide-only", "slide+web"):
    for q in bank:
        r = {"id": q["id"], "condition": cond, "mock": True, "error": None}
        if cond == "closed-book":
            r.update(path="closed", citations=[], abstained=False)
        else:
            score = rng.random()
            r["gateScore"] = round(score, 2)
            if score >= 0.5:
                r.update(path="slide", abstained=False,
                         citations=q["gold"] if rng.random() < 0.7 else [rng.randint(6, 249)])
            elif cond == "slide+web" and score >= 0.15:
                r.update(path="web", abstained=False, citations=["https://example.com"])
            else:
                r.update(path="none", abstained=True, citations=[])
        r["choice"] = q["answer"] if rng.random() < 0.7 else rng.choice("ABCD")
        if rng.random() < 0.03:
            r["error"] = "parse_failed"
        recs.append(r)

with open("mock/mock_records.jsonl", "w") as f:
    for r in recs:
        f.write(json.dumps(r) + "\n")
print(f"假题 {len(bank)} 道，假记录 {len(recs)} 条")
