"""Paced, resumable same-question legacy vs DeepEval agent experiment.

Default is preparation only. --run makes live calls, with one worker,
provider-aware pacing, no service retries, and an HTTP circuit breaker.
Gold labels stay in the offline scorer; the agent receives only public input.
"""

import argparse
import hashlib
import json
import os
import signal
import sqlite3
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "backend"))

from course_workflow.agent import AgentConfig, run_agent_question  # noqa: E402
from course_workflow.models import create_live_model, load_local_env  # noqa: E402

from eval.corpusdb_retriever import CorpusDBRetriever  # noqa: E402
from eval.datasets import load_dataset, runtime_input  # noqa: E402
from eval.grade_agent import summarize  # noqa: E402

CONDITIONS = ("legacy", "deepeval")


def write_json(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def append_jsonl(path, data):
    with path.open("a", encoding="utf-8") as stream:
        stream.write(json.dumps(data, ensure_ascii=False) + "\n")
        stream.flush()
        os.fsync(stream.fileno())


def read_rows(path):
    return (
        [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]
        if path.exists()
        else []
    )


def corpus_hash(path):
    with sqlite3.connect(f"{path.resolve().as_uri()}?mode=ro", uri=True) as db:
        rows = db.execute("SELECT * FROM passages ORDER BY passage_id").fetchall()
    return hashlib.sha256(json.dumps(rows, ensure_ascii=False).encode()).hexdigest()


def validate_rows(bank, rows):
    allowed = {q["id"] for q in bank}
    seen = set()
    for row in rows:
        key = (row["id"], row["condition"])
        if key in seen or row["id"] not in allowed or row["condition"] not in CONDITIONS:
            raise ValueError("Duplicate or unknown question/condition in saved outcomes")
        seen.add(key)
    return seen


def interrupted_trace(out, item, prompt, error):
    calls = []
    for event in read_rows(out / "invocations.jsonl"):
        if any(event.get(key) != value for key, value in item.items()):
            continue
        if event["event"] == "start":
            calls.append({"task": event["task"]})
        elif calls:
            calls[-1].update(
                {k: event[k] for k in ("usage", "http_status", "error_type") if k in event}
            )
    return {
        "question": prompt,
        "result": {
            "status": "error",
            "error_category": type(error).__name__,
            "answer_text": "Interrupted or failed runner; see invocation journal.",
            "citations": [],
        },
        "model_calls": calls,
        "retrieved_passages": [],
        "timings_ms": {},
        "partial_trace": True,
    }


def report(out, bank, rows, state):
    seen = validate_rows(bank, rows)
    paired_ids = {q["id"] for q in bank if all((q["id"], c) in seen for c in CONDITIONS)}
    pairs = [q for q in bank if q["id"] in paired_ids]
    paired_rows = [r for r in rows if r["id"] in paired_ids]
    metrics, _ = summarize(pairs, paired_rows) if pairs else ({}, [])
    write_json(out / "paired-metrics.json", metrics)
    status = {
        "state": state,
        "planned_questions": len(bank),
        "planned_outcomes": len(bank) * 2,
        "completed_outcomes": len(rows),
        "complete_pairs": len(pairs),
        "new_live_results": bool(rows),
    }
    write_json(out / "status.json", status)
    lines = [
        "# DeepEval verifier comparison",
        "",
        f"Status: **{state}**.",
        "",
        f"Completed {len(rows)}/{len(bank) * 2} outcomes; {len(pairs)} complete question pairs.",
        "",
        "Only completed pairs enter the matched comparison below. Unattempted questions are pending, not zero-accuracy results.",
        "",
    ]
    if not metrics:
        lines += [
            "No completed live comparison is available. No verifier quality improvement is claimed.",
            "",
        ]
    else:
        lines += [
            "| Condition | Correct/all paired | Answered | Abstained | Errors | Model calls | Reported tokens |",
            "|---|---:|---:|---:|---:|---:|---:|",
        ]
        for condition in CONDITIONS:
            m = metrics[condition]
            tokens = sum(
                (call.get("usage") or {}).get("total_token_count", 0)
                for r in paired_rows
                if r["condition"] == condition
                for call in r["trace"].get("model_calls", [])
            )
            lines.append(
                f"| {condition} | {m['mcq_correct']}/{len(pairs)} | {m['answered']} | {m['abstained']} | {m['errors']} | {m['llm_calls']} | {tokens} |"
            )
    lines += [
        "",
        "Both conditions use the same current agent, model, corpus and resource limits. Only the verifier flag changes.",
        "Errors and abstentions count as incorrect in paired MCQ accuracy. All attempts remain in runs.jsonl; no best-of selection.",
        "Wall time includes client pacing; unreported failed-call tokens are not estimated. Claim support remains independently unrated.",
        "Historical scores are references only; they are not mixed into the new matched experiment.",
        "",
    ]
    (out / "REPORT.md").write_text("\n".join(lines), encoding="utf-8")


class PacedModel:
    def __init__(self, provider, model_id, out):
        self.delegate = create_live_model(provider, model_id, timeout_ms=30000)
        self.delegate.max_service_attempts = 1
        self.model_id, self.mode = self.delegate.model_id, self.delegate.mode
        self.interval = 1 if provider == "groq" else 10
        self.out = out
        self.item = {}
        self.wait_seconds = 0.0
        state = out / "pacing-state.json"
        self.last_start = (
            json.loads(state.read_text(encoding="utf-8"))["start"] if state.exists() else 0
        )

    def before_call(self, **kwargs):
        delay = max(0.0, self.interval - (time.time() - self.last_start))
        start_wait = time.perf_counter()
        try:
            time.sleep(delay)
            if hasattr(self.delegate, "before_call"):
                self.delegate.before_call(**kwargs)
        finally:
            self.wait_seconds += time.perf_counter() - start_wait

    def complete(self, **kwargs):
        self.last_start = time.time()
        write_json(self.out / "pacing-state.json", {"start": self.last_start})
        journal = self.out / "invocations.jsonl"
        append_jsonl(
            journal,
            {
                **self.item,
                "event": "start",
                "at": self.last_start,
                "task": kwargs["task"],
            },
        )
        try:
            reply = self.delegate.complete(**kwargs)
        except BaseException as exc:
            append_jsonl(
                journal,
                {
                    **self.item,
                    "event": "error",
                    "at": time.time(),
                    "error_type": type(exc).__name__,
                    "http_status": getattr(exc, "http_status", None),
                },
            )
            raise
        append_jsonl(
            journal,
            {**self.item, "event": "end", "at": time.time(), "usage": reply.usage},
        )
        return reply


class Capture:
    record = None

    def write(self, trace):
        self.record = trace


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=Path("results/verifier-comparison-2026-11-22"))
    parser.add_argument("--model")
    parser.add_argument("--provider", choices=["gemini", "groq"], default="gemini")
    parser.add_argument("--total-seconds", type=float)
    parser.add_argument(
        "--limit",
        type=int,
        default=7,
        help="Initial 7 topic-balanced IDs; use 20 to continue",
    )
    parser.add_argument("--run", action="store_true")
    args = parser.parse_args()
    load_local_env()
    model_id = (
        args.model
        or os.getenv(f"{args.provider.upper()}_MODEL")
        or ("openai/gpt-oss-120b" if args.provider == "groq" else "gemini-3.5-flash-lite")
    )
    key_name = f"{args.provider.upper()}_API_KEY"
    config = AgentConfig(
        web_enabled=False,
        total_seconds=args.total_seconds or (600 if args.provider == "groq" else 180),
    )
    out = args.out
    bank = load_dataset(out / "selected-bank.json")
    db = out / "corpus.db"
    if not 1 <= args.limit <= len(bank):
        parser.error("limit must be within the prepared bank")
    frozen = {
        "model": model_id,
        "provider": args.provider,
        "conditions": list(CONDITIONS),
        "dataset_sha256": hashlib.sha256((out / "selected-bank.json").read_bytes()).hexdigest(),
        "corpus_logical_sha256": corpus_hash(db),
        "question_ids": [q["id"] for q in bank],
        "config": config.model_dump(),
        "minimum_request_interval_seconds": 1 if args.provider == "groq" else 10,
        "groq_estimated_tokens_per_minute": 7500 if args.provider == "groq" else None,
        "groq_large_request_policy": "exclusive_window_provider_enforced"
        if args.provider == "groq"
        else None,
        "groq_max_completion_tokens": 2048 if args.provider == "groq" else None,
        "groq_reasoning_effort": "low" if args.provider == "groq" else None,
        "groq_response_format": "json_schema_best_effort_plus_local_validation"
        if args.provider == "groq"
        else None,
        "groq_action_transport": "native_named_tools_local_controller"
        if args.provider == "groq"
        else None,
        "groq_strict_faithfulness_verdicts": args.provider == "groq"
        and model_id in {"openai/gpt-oss-120b", "openai/gpt-oss-20b"},
        "service_attempts": 1,
        "workers": 1,
        "source_sha256": {
            str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
            for folder in ["backend/course_workflow", "eval", "corpus"]
            for p in sorted((ROOT / folder).glob("*.py"))
        },
        "lock_sha256": hashlib.sha256((ROOT / "backend/uv.lock").read_bytes()).hexdigest(),
    }
    manifest = out / "manifest.json"
    if manifest.exists() and json.loads(manifest.read_text(encoding="utf-8")) != frozen:
        parser.error("Frozen code/config/data changed; use a new result directory")
    write_json(manifest, frozen)
    rows = read_rows(out / "runs.jsonl")
    seen = validate_rows(bank, rows)
    load_local_env()
    if not args.run:
        state = (
            "prepared"
            if os.getenv(key_name, "").strip()
            else f"blocked_missing_{args.provider}_key"
        )
        report(out, bank, rows, state)
        print(state, flush=True)
        return 0
    if not os.getenv(key_name, "").strip():
        report(out, bank, rows, f"blocked_missing_{args.provider}_key")
        print(f"Set {key_name} in backend/.env; no API calls made.", flush=True)
        return 2
    if not hasattr(signal, "SIGALRM"):
        report(out, bank, rows, "blocked_requires_posix_runtime")
        print("Use the prepared Linux container; no API calls made.", flush=True)
        return 2
    lock = out / "RUNNING.lock"
    try:
        handle = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        os.close(handle)
    except FileExistsError:
        parser.error("Another run or interrupted run owns RUNNING.lock; inspect before resuming")
    model = PacedModel(args.provider, model_id, out)
    retriever = CorpusDBRetriever(db)
    state, transient = "running", 0
    try:
        report(out, bank, rows, state)
        for index, item in enumerate(bank[: args.limit]):
            # Alternate order without conditioning on answers or previous correctness.
            conditions = CONDITIONS if index % 2 == 0 else CONDITIONS[::-1]
            for condition in conditions:
                if (item["id"], condition) in seen:
                    continue
                cap = Capture()
                model.item = {"id": item["id"], "condition": condition}
                public = runtime_input(item)
                prompt = (
                    public["question"]
                    + "\n\nOptions:\n"
                    + "\n".join(f"{k}. {v}" for k, v in public["options"].items())
                )
                prompt += '\nChoose exactly one option. Start your answer with "Answer: <letter>", then explain.'
                wait_before = model.wait_seconds
                print(f"Starting {item['id']} {condition}", flush=True)
                try:
                    run_agent_question(
                        prompt,
                        "csci566",
                        options=public["options"],
                        retriever=retriever,
                        model=model,
                        recorder=cap,
                        config=config.model_copy(update={"answer_verifier": condition}),
                    )
                except BaseException as exc:
                    row = {
                        **model.item,
                        "trace": cap.record or interrupted_trace(out, model.item, prompt, exc),
                    }
                    append_jsonl(out / "runs.jsonl", row)
                    rows.append(row)
                    raise
                cap.record["client_pacing_ms"] = round((model.wait_seconds - wait_before) * 1000, 3)
                row = {
                    **model.item,
                    "prompt_format": "options-in-question",
                    "trace": cap.record,
                }
                append_jsonl(out / "runs.jsonl", row)
                rows.append(row)
                seen.add((item["id"], condition))
                codes = {
                    call.get("http_status")
                    for call in cap.record["model_calls"]
                    if call.get("error_type") != "ModelOutputError"
                }
                transient = transient + 1 if 503 in codes else 0
                report(out, bank, rows, state)
                print(
                    f"Completed {item['id']} {condition}: {cap.record['result']['status']}",
                    flush=True,
                )
                if codes & {400, 401, 402, 403, 404, 429} or transient >= 3:
                    state = "stopped_service_circuit_breaker"
                    return 3
                if cap.record["result"].get("error_category") == "configuration_error":
                    state = "stopped_configuration_error"
                    return 4
        state = "completed" if len(rows) == len(bank) * 2 else "stage_completed"
        return 0
    except BaseException:
        state = "interrupted_or_failed"
        raise
    finally:
        report(out, bank, rows, state)
        retriever.db.close()
        lock.unlink()


if __name__ == "__main__":
    raise SystemExit(main())
