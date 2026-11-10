"""闭卷基线：不给课件，让模型直接做打乱后的题库。

输出 records.jsonl，格式和系统一致，可以直接喂给 grade.py。

用法（在你自己电脑上跑，需要 API key）:
    # OpenAI 兼容接口（OpenAI / DeepSeek / 通义 等）
    export OPENAI_API_KEY=...
    python run_closedbook.py permuted_bank.json closedbook.jsonl --provider openai --model gpt-4o-mini

    # Anthropic
    export ANTHROPIC_API_KEY=...
    python run_closedbook.py permuted_bank.json closedbook.jsonl --provider anthropic --model claude-sonnet-4-5

    # Gemini（和第二部分系统同一家模型，对比更公平）
    export GEMINI_API_KEY=...
    python run_closedbook.py permuted_bank.json closedbook_gemini.jsonl --provider gemini --model gemini-3.5-flash-lite

    # 不调 API，只测流程（随机作答，记录带 mock 标记）
    python run_closedbook.py permuted_bank.json closedbook.jsonl --provider dry

参数:
    --limit N     只跑前 N 题（先跑 10 题试试）
    --base-url    OpenAI 兼容接口的地址（默认 https://api.openai.com/v1）

只依赖 Python 标准库。
"""
import argparse
import json
import os
import random
import re
import time
import urllib.request

PROMPT = """Answer the multiple-choice question. Reply with exactly one line in this format:
ANSWER: <letter> CONFIDENCE: <number between 0 and 1>

Question: {q}
A. {A}
B. {B}
C. {C}
D. {D}"""

PROMPT_VERSION = "cb-v1"


def call_openai(model, prompt, base_url):
    req = urllib.request.Request(
        base_url.rstrip("/") + "/chat/completions",
        data=json.dumps({"model": model, "temperature": 0, "max_tokens": 30,
                         "messages": [{"role": "user", "content": prompt}]}).encode(),
        headers={"Content-Type": "application/json",
                 "Authorization": "Bearer " + os.environ["OPENAI_API_KEY"]})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)["choices"][0]["message"]["content"]


def call_anthropic(model, prompt):
    req = urllib.request.Request(
        "https://api.anthropic.com/v1/messages",
        data=json.dumps({"model": model, "max_tokens": 30, "temperature": 0,
                         "messages": [{"role": "user", "content": prompt}]}).encode(),
        headers={"Content-Type": "application/json", "anthropic-version": "2023-06-01",
                 "x-api-key": os.environ["ANTHROPIC_API_KEY"]})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)["content"][0]["text"]


def call_gemini(model, prompt):
    """Same provider as Part 2's GeminiModel (Google Generative Language REST API)."""
    req = urllib.request.Request(
        f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
        data=json.dumps({"contents": [{"role": "user", "parts": [{"text": prompt}]}],
                         "generationConfig": {"temperature": 0, "maxOutputTokens": 64}}).encode(),
        headers={"Content-Type": "application/json",
                 "x-goog-api-key": os.environ["GEMINI_API_KEY"]})
    with urllib.request.urlopen(req, timeout=60) as r:
        data = json.load(r)
    return "".join(p.get("text", "") for p in data["candidates"][0]["content"]["parts"])


def parse(text):
    m = re.search(r"ANSWER:\s*\(?([A-D])\)?", text or "", re.I)
    c = re.search(r"CONFIDENCE:\s*([01](?:\.\d+)?)", text or "", re.I)
    return (m.group(1).upper() if m else None), (float(c.group(1)) if c else None)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("bank")
    ap.add_argument("out")
    ap.add_argument("--provider", choices=["openai", "anthropic", "gemini", "dry"], required=True)
    ap.add_argument("--model", default="dry")
    ap.add_argument("--base-url", default="https://api.openai.com/v1")
    ap.add_argument("--limit", type=int)
    ap.add_argument("--condition", default="closed-book")
    args = ap.parse_args()

    bank = json.load(open(args.bank, encoding="utf-8"))[: args.limit]
    rng = random.Random(0)
    with open(args.out, "w", encoding="utf-8") as f:
        for i, q in enumerate(bank, 1):
            prompt = PROMPT.format(q=q["q"], **q["options"])
            t0, raw, err = time.time(), "", None
            try:
                if args.provider == "openai":
                    raw = call_openai(args.model, prompt, args.base_url)
                elif args.provider == "anthropic":
                    raw = call_anthropic(args.model, prompt)
                elif args.provider == "gemini":
                    raw = call_gemini(args.model, prompt)
                else:
                    raw = f"ANSWER: {rng.choice('ABCD')} CONFIDENCE: {rng.random():.2f}"
            except Exception as e:  # 网络或接口错误：记为 error，不算拒答
                err = f"api_error: {e}"
            choice, conf = parse(raw)
            if not err and choice is None:
                err = "parse_failed"
            rec = {"id": q["id"], "condition": args.condition, "model": args.model,
                   "promptVersion": PROMPT_VERSION, "seed": 20261106,
                   "choice": choice, "path": "closed", "confidence": conf,
                   "citations": [], "abstained": False,
                   "latencyMs": int((time.time() - t0) * 1000), "llmCalls": 1,
                   "raw": raw, "error": err}
            if args.provider == "dry":
                rec["mock"] = True
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            print(f"[{i}/{len(bank)}] {q['id']} -> {choice} {'ERR ' + err if err else ''}")


if __name__ == "__main__":
    main()
