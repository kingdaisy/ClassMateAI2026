"""把题库按固定种子打乱选项，生成 permuted_bank.json。

所有条件（闭卷、只课件、只网络、课件+网络）都读这一个文件，保证选项顺序一致。

用法:
    python permute_bank.py bank.json permuted_bank.json
"""
import json
import random
import sys

SEED = 20261106
LETTERS = ["A", "B", "C", "D"]


def permute(bank, seed=SEED, gold_file="F26-midterm-review-250p.pdf"):
    rng = random.Random(seed)
    out = []
    for item in bank:
        letters = [k for k in LETTERS if k in item["options"]]
        order = letters[:]
        rng.shuffle(order)
        # 新位置 i 放原来的 order[i]
        new_options = {letters[i]: item["options"][order[i]] for i in range(len(letters))}
        new_answer = letters[order.index(item["answer"])]
        out.append({
            "id": str(item["id"]),
            "q": item["q"],
            "options": new_options,
            "answer": new_answer,
            "gold": item.get("gold") or [],
            "gold_file": item.get("gold_file", gold_file),
            "inSlides": item.get("inSlides", True if item.get("gold") else None),
        })
    return out


if __name__ == "__main__":
    src, dst = sys.argv[1], sys.argv[2]
    bank = json.load(open(src, encoding="utf-8"))
    pb = permute(bank)
    json.dump(pb, open(dst, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    dist = {k: sum(1 for x in pb if x["answer"] == k) for k in LETTERS}
    print(f"{len(pb)} 题已打乱，种子 {SEED}，答案分布 {dist}")
