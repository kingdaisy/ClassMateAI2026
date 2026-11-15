"""把两份 PDF 转成评测用的 JSON。

用法:
    pdftotext -layout bank.pdf bank.txt
    pdftotext -layout midterm.pdf mid.txt
    python parse_pdfs.py bank.txt mid.txt out_dir/

输出:
    bank.json     练习题库：id, part, q, options{A-D}, answer, gloss, gold[页码]
    midterm.json  往年真题（held-out）：id, q, options, answer, type
"""
import json
import re
import sys

LET = "ABCD"


def clean_bank_lines(text):
    out = []
    for ln in text.splitlines():
        s = ln.strip()
        if s.startswith("CSCI 566 Midterm Practice Bank v2") or re.fullmatch(r"Page \d+ of \d+", s):
            continue
        out.append(s)
    return out


def expand_pages(s):
    pages = set()
    for m in re.finditer(r"p\.\s*([\d–\-,\s]+)", s):
        for part in m.group(1).split(","):
            part = part.strip()
            r = re.fullmatch(r"(\d+)\s*[–\-]\s*(\d+)", part)
            if r:
                a, b = int(r.group(1)), int(r.group(2))
                if 0 < b - a < 40:
                    pages.update(range(a, b + 1))
            elif part.isdigit():
                pages.add(int(part))
    return sorted(pages)


def parse_bank(text):
    lines = clean_bank_lines(text)
    items, cur, part = [], None, None
    for s in lines:
        m = re.match(r"Part (\d+) ·", s)
        if m:
            part = int(m.group(1))
            continue
        m = re.match(r"^(\d+)\.(\d+) (.+)", s)
        if m and part is not None and int(m.group(1)) == part:
            cur = {"id": f"{m.group(1)}.{m.group(2)}", "part": part, "lines": [m.group(3)]}
            items.append(cur)
        elif cur is not None:
            cur["lines"].append(s)

    out = []
    for it in items:
        q, opts, gloss, ans_txt, state, last = [], {}, "", "", "q", None
        for s in it["lines"]:
            if not s:
                continue
            om = re.match(r"^([A-D])\. (.*)", s)
            if state in ("q", "opt") and om:
                state, last = "opt", om.group(1)
                opts[last] = om.group(2)
            elif s.startswith("题意"):
                state, gloss = "gloss", s.split("：", 1)[-1].strip()
            elif s.startswith("Answer:"):
                state, ans_txt = "ans", s
            elif s.startswith("其他"):
                state = "other"
            elif state == "q":
                q.append(s)
            elif state == "opt":
                opts[last] += " " + s
            elif state == "ans":
                ans_txt += " " + s
        am = re.match(r"Answer:\s*([A-D])", ans_txt)
        out.append({
            "id": it["id"], "part": it["part"], "q": " ".join(q),
            "options": opts, "answer": am.group(1) if am else None,
            "gloss": gloss, "gold": expand_pages(ans_txt),
        })
    return out


def parse_midterm(text):
    body = text.split("53                       54")[-1]
    lines = body.splitlines()
    # 只在「下一个题号」处切分，避免题干换行时以 "1. Assume" 开头被误切
    blocks, cur, expect = [], None, 1
    for ln in lines:
        m = re.match(r"\s*(\d{1,2})\.\s", ln)
        if m and int(m.group(1)) == expect:
            cur = [ln]
            blocks.append((expect, cur))
            expect += 1
        elif cur is not None:
            cur.append(ln)
    out = []
    for num, bl in blocks:
        rest = re.sub(r"^\s*\d{1,2}\.\s", "", "\n".join(bl), count=1)
        am = re.search(r"(?:Answer|Ans):\s*\n?\s*([^\n]+)", rest)
        answer_raw = am.group(1).strip() if am else None
        stem_part = re.split(r"\n\s*[a-d]\.\s", rest)[0]
        stem = re.sub(r"(?:Answer|Ans):\s*\n?\s*[^\n]+", "", stem_part)
        stem = re.sub(r"\s+", " ", stem).strip()
        opt_texts = re.findall(r"\n\s*[a-d]\.\s(.*?)(?=\n\s*[a-d]\.\s|\n\s*\n|\Z)", rest, re.S)
        opts = {LET[i]: re.sub(r"\s+", " ", t).strip() for i, t in enumerate(opt_texts[:4])}
        is_mc = len(opts) == 4 and bool(answer_raw) and bool(re.fullmatch(r"[A-D]", answer_raw))
        out.append({
            "id": f"M{num}", "q": stem, "options": opts,
            "answer": answer_raw, "type": "mc" if is_mc else "other",
        })
    return out


if __name__ == "__main__":
    bank_txt, mid_txt, out_dir = sys.argv[1], sys.argv[2], sys.argv[3]
    bank = parse_bank(open(bank_txt, encoding="utf-8").read())
    mid = parse_midterm(open(mid_txt, encoding="utf-8").read())
    json.dump(bank, open(f"{out_dir}/bank.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    json.dump(mid, open(f"{out_dir}/midterm.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"bank: {len(bank)} 题; midterm: {len(mid)} 题")
