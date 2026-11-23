"""Explicit full-agent dataset runs with public inputs, shared admission and frozen sources.

Prepare once, run each named model once (or resume saved outcomes), then report offline.
Open-ended semantic metrics remain unrated until independent assessment.
"""

import argparse
import gzip
import hashlib
import json
import os
import sqlite3
import subprocess
import sys
import tarfile
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "backend"), str(ROOT)]

from corpusdb_retriever import CorpusDBRetriever
from course_workflow.agent import AgentConfig, run_agent_question
from course_workflow.models import create_model
from datasets import load_dataset

MODELS = {
    "gemini35": ("gemini", "gemini-3.5-flash-lite"),
    "nvidia-minimax-flash": ("nvidia", "minimaxai/minimax-m3.1-flash"),
}
DEFAULT_MODEL_KEYS = ("gemini35", "nvidia-minimax-flash")
DEFAULT_CONFIG = {
    "max_actions": 12,
    "max_model_calls": 16,
    "max_submissions": 3,
    "total_seconds": 3600,
    "call_seconds": 300,
    "web_enabled": False,
    "calculator_enabled": True,
}
COLUMNS = (
    "passage_id",
    "corpus_id",
    "source_type",
    "filename",
    "page_number",
    "section_index",
    "heading",
    "chunk_index",
    "char_start",
    "char_end",
    "text",
    "text_origin",
)


def now():
    return datetime.now(UTC).isoformat()


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n")
    temp.replace(path)


def project_question(item):
    options = item.get("options") or {}
    question = item["question"]
    if options:
        question += "\n\nOptions:\n" + "\n".join(
            f"{k}. {v}" for k, v in options.items()
        )
        question += '\n\nChoose exactly one option. Start your answer with "Answer: <letter>", then explain.'
    return {"question": question, "options": dict(options) if options else None}


def read_results(path):
    return (
        [json.loads(s) for s in path.read_text().splitlines() if s.strip()]
        if path.exists()
        else []
    )


def append_result(path, row):
    if any(r["id"] == row["id"] for r in read_results(path)):
        raise ValueError(
            "Duplicate saved result; use a new directory for an intentional rerun"
        )
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a") as handle:
        handle.write(json.dumps(row, ensure_ascii=False) + "\n")
        handle.flush()
        os.fsync(handle.fileno())


def terminal_status(trace):
    for call in trace.get("model_calls", []):
        code = call.get("http_status")
        if code in (400, 401, 402, 403, 404, 410, 422, 429):
            return code
    return None


def run_items(items, path, condition, execute):
    saved = read_results(path)
    ids = {item["id"] for item in items}
    done = {r["id"] for r in saved}
    if (
        len(done) != len(saved)
        or done - ids
        or any(r["condition"] != condition for r in saved)
    ):
        raise ValueError("Unexpected or duplicate saved result")
    stop_reason = None
    for item in items:
        if item["id"] in done:
            continue
        print(f"START {condition} {item['id']}", flush=True)
        trace = execute(project_question(item))
        append_result(path, {"id": item["id"], "condition": condition, "trace": trace})
        done.add(item["id"])
        print(f"DONE {condition} {item['id']}: {trace['result']['status']}", flush=True)
        code = terminal_status(trace)
        if code:
            stop_reason = f"terminal_service_status_{code}"
            break
    return {
        "designated": len(items),
        "completed": len(done),
        "unattempted_ids": [item["id"] for item in items if item["id"] not in done],
        "stop_reason": stop_reason,
        "finished_at_utc": now(),
    }


def validate_admission(limiter, settings):
    if str(limiter.path.resolve()) != settings["limiter_file"]:
        raise ValueError(
            "Shared admission path changed; preserve the original quota state"
        )
    actual = {k: getattr(limiter, k) for k in ("rpm", "tpm", "rpd", "tpd")}
    if actual != settings["limits"]:
        raise ValueError(
            "Provider limits changed after freeze; preserve the original experiment"
        )


def corpus_hash(path):
    result = hashlib.sha256()
    with sqlite3.connect(path) as conn:
        for row in conn.execute(
            f"SELECT {','.join(COLUMNS)} FROM passages ORDER BY passage_id"
        ):
            result.update(
                (
                    json.dumps(list(row), ensure_ascii=False, separators=(",", ":"))
                    + "\n"
                ).encode()
            )
    return result.hexdigest()


def rebuild_corpus(snapshot, path):
    from corpus.db import CorpusDB

    if path.exists():
        raise ValueError("Corpus destination exists; preserve it or select a new path")
    path.parent.mkdir(parents=True, exist_ok=True)
    with CorpusDB(path) as db, gzip.open(snapshot, "rt") as source:
        db.conn.executemany(
            f"INSERT INTO passages ({','.join(COLUMNS)}) VALUES ({','.join('?' for _ in COLUMNS)})",
            (
                [
                    json.loads(line).get(k, "extract" if k == "text_origin" else None)
                    for k in COLUMNS
                ]
                for line in source
            ),
        )
        db.conn.commit()


def source_files():
    return sorted(
        [
            p
            for folder in ("backend/course_workflow", "corpus")
            for p in (ROOT / folder).glob("*.py")
        ]
        + [
            ROOT / "eval" / name
            for name in (
                "course_dataset_run.py",
                "corpusdb_retriever.py",
                "datasets.py",
                "grade_agent.py",
                "adapters.py",
            )
        ]
    )


def prepare(out, dataset, db, model_keys=None):
    model_keys = list(
        dict.fromkeys(DEFAULT_MODEL_KEYS if model_keys is None else model_keys)
    )
    if not model_keys or set(model_keys) - set(MODELS):
        raise ValueError("Select known model keys before preparing an experiment")
    if out.exists() and any(out.iterdir()):
        raise ValueError("Output directory is not empty; preserve previous experiments")
    out.mkdir(parents=True, exist_ok=True)
    bank = load_dataset(dataset)
    raw = json.loads(dataset.read_text()) if dataset.suffix == ".json" else None
    dataset_name = (
        raw.get("dataset_name", dataset.stem) if isinstance(raw, dict) else dataset.stem
    )
    public = [
        {"id": q["id"], "question": q["q"], "options": q["options"]} for q in bank
    ]
    (out / "dataset.json").write_bytes(dataset.read_bytes())
    write_json(out / "public-inputs.json", public)
    with sqlite3.connect(db) as source, sqlite3.connect(out / "corpus.db") as dest:
        source.backup(dest)
    snapshot = ROOT / "results/agent-2026-11-14/corpus-snapshot.jsonl.gz"
    files = source_files()
    manifest = {
        "created_at_utc": now(),
        "dataset_path": str(dataset.relative_to(ROOT)),
        "dataset_name": dataset_name,
        "dataset_sha256": digest(dataset),
        "public_inputs_sha256": digest(out / "public-inputs.json"),
        "designated_ids": [q["id"] for q in bank],
        "corpus_content_sha256": corpus_hash(out / "corpus.db"),
        "corpus_snapshot_path": str(snapshot.relative_to(ROOT)),
        "corpus_snapshot_sha256": digest(snapshot),
        "parent_commit": subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
        ).strip(),
        "runtime_provenance": "Uncommitted runtime frozen by hashes/archive before execution; committed unchanged with results.",
        "source_sha256": {str(p.relative_to(ROOT)): digest(p) for p in files},
        "agent_config": AgentConfig(**DEFAULT_CONFIG).model_dump(),
        "models": {},
        "course_only": True,
        "semantic_scoring": "unrated; requires independent blinded/manual assessment",
    }
    for key in model_keys:
        provider, model_id = MODELS[key]
        model = create_model(provider, model_id, timeout_ms=60000)
        manifest["models"][key] = {
            "provider": provider,
            "model": model_id,
            "transport_timeout_ms": 60000,
            "max_output_tokens": 4096,
            "max_output_token_ceiling": 8192,
            "max_service_attempts": 3,
            "limits": {
                k: getattr(model.limiter, k) for k in ("rpm", "tpm", "rpd", "tpd")
            },
            "limiter_file": str(model.limiter.path.resolve()),
        }
        if model.limiter.path.exists():
            write_json(
                out / key / "admission-before.json",
                json.loads(model.limiter.path.read_text()),
            )
    with tarfile.open(out / "runtime-source.tar.gz", "w:gz") as archive:
        for p in files:
            archive.add(p, arcname=str(p.relative_to(ROOT)))
    write_json(out / "manifest.json", manifest)
    print(
        f"Prepared {len(bank)} designated questions for each model; no requests sent.",
        flush=True,
    )


def verify(out):
    manifest = json.loads((out / "manifest.json").read_text())
    for relative, expected in manifest["source_sha256"].items():
        if digest(ROOT / relative) != expected:
            raise ValueError(
                f"Runtime source changed: {relative}; start a separate experiment"
            )
    if (
        digest(out / "dataset.json") != manifest["dataset_sha256"]
        or digest(out / "public-inputs.json") != manifest["public_inputs_sha256"]
    ):
        raise ValueError("Frozen dataset/public inputs changed")
    if corpus_hash(out / "corpus.db") != manifest["corpus_content_sha256"]:
        raise ValueError("Frozen corpus content changed")
    return manifest


def run_model(out, key, resume):
    manifest = verify(out)
    items = json.loads((out / "public-inputs.json").read_text())
    if [q["id"] for q in items] != manifest["designated_ids"]:
        raise ValueError("Designated IDs differ")
    path = out / key / "runs.jsonl"
    if path.exists() and not resume:
        raise ValueError("Results exist; use --resume to skip all saved outcomes")
    settings = manifest["models"][key]
    model = create_model(
        settings["provider"],
        settings["model"],
        timeout_ms=settings["transport_timeout_ms"],
    )
    if not os.getenv(model.key_env, " ").strip():
        raise ValueError(f"Missing {model.key_env}")
    validate_admission(model.limiter, settings)
    for name in (
        "max_output_tokens",
        "max_output_token_ceiling",
        "max_service_attempts",
    ):
        setattr(model, name, settings[name])
    retriever = CorpusDBRetriever(str(out / "corpus.db"))
    config = AgentConfig(**manifest["agent_config"])
    write_json(
        out / key / "settings.json",
        {
            **settings,
            "agent_config": config.model_dump(),
            "limiter_file": str(model.limiter.path),
        },
    )
    journal = out / key / "invocations.jsonl"
    original_complete = model.complete
    active = {"id": None}

    def logged_complete(**kwargs):
        event = {
            "question_id": active["id"],
            "task": kwargs["task"],
            "started_at_utc": now(),
        }
        with journal.open("a") as handle:
            handle.write(json.dumps({**event, "event": "start"}) + "\n")
            handle.flush()
            os.fsync(handle.fileno())
        try:
            reply = original_complete(**kwargs)
            event.update(
                status="success",
                transport_attempts=reply.transport_attempts,
                usage=reply.usage,
            )
            return reply
        except BaseException as exc:
            event.update(
                status="interrupted" if isinstance(exc, KeyboardInterrupt) else "error",
                error_type=type(exc).__name__,
                http_status=getattr(exc, "http_status", None),
                transport_attempts=getattr(exc, "transport_attempts", []),
            )
            raise
        finally:
            with journal.open("a") as handle:
                handle.write(
                    json.dumps({**event, "event": "end", "ended_at_utc": now()}) + "\n"
                )
                handle.flush()
                os.fsync(handle.fileno())

    model.complete = logged_complete
    pending = [q for q in items if q["id"] not in {r["id"] for r in read_results(path)}]
    iterator = iter(pending)

    def execute(public):
        item = next(iterator)
        active["id"] = item["id"]
        verify(out)
        write_json(
            out / key / "progress.json",
            {
                "active_id": item["id"],
                "started_at_utc": now(),
                "completed": len(read_results(path)),
            },
        )

        class Capture:
            def write(self, trace):
                self.trace = trace

        capture = Capture()
        try:
            run_agent_question(
                public["question"],
                "csci566",
                retriever=retriever,
                model=model,
                options=public["options"],
                config=config,
                recorder=capture,
            )
        except KeyboardInterrupt:
            # The agent records its complete partial trace before propagating.
            append_result(
                path, {"id": item["id"], "condition": key, "trace": capture.trace}
            )
            raise
        return capture.trace

    try:
        completion = run_items(items, path, key, execute)
        write_json(out / key / "completion.json", completion)
        write_json(out / key / "progress.json", {**completion, "active_id": None})
    except KeyboardInterrupt:
        saved_ids = {r["id"] for r in read_results(path)}
        completion = {
            "designated": len(items),
            "completed": len(saved_ids),
            "unattempted_ids": [q["id"] for q in items if q["id"] not in saved_ids],
            "stop_reason": "interrupted_by_user",
            "finished_at_utc": now(),
        }
        write_json(out / key / "completion.json", completion)
        write_json(out / key / "progress.json", {**completion, "active_id": None})
        raise
    finally:
        retriever.db.close()
        if model.limiter.path.exists():
            write_json(
                out / key / "admission-after.json",
                json.loads(model.limiter.path.read_text()),
            )


def report(out):
    from grade_agent import summarize

    bank = load_dataset(out / "dataset.json")
    manifest = (
        json.loads((out / "manifest.json").read_text())
        if (out / "manifest.json").exists()
        else {}
    )
    model_keys = manifest.get("models", DEFAULT_MODEL_KEYS)
    dataset_name = manifest.get("dataset_name", "course12")
    lines = [
        f"# {dataset_name}: revised course agent comparison",
        "",
        f"Same {len(bank)} open-ended course questions, public inputs, 3,179-passage corpus and frozen revised agent. Gold/reference answers and rubrics are used only offline.",
        "",
        "| Model | Completed | Answered | Abstained | Errors | Missing | Model calls | HTTP 429 | Local quota blocks |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    summary = {}
    for key in model_keys:
        rows = read_results(out / key / "runs.jsonl")
        # Include missing outcomes in the dataset denominator even if no row exists yet.
        stats = (
            summarize(bank, rows)[0][key]
            if rows
            else {
                "designated": len(bank),
                "attempted": 0,
                "missing": len(bank),
                "semantic_validation": "unrated; requires blinded human review",
            }
        )
        calls = [c for r in rows for c in r["trace"].get("model_calls", [])]
        observations = [
            o for r in rows for o in r["trace"].get("tool_observations", [])
        ]
        attempts = [a for c in calls for a in c.get("transport_attempts", [])]
        status = Counter(r["trace"]["result"]["status"] for r in rows)
        values = {
            "designated": len(bank),
            "completed": len(rows),
            "answered": status["answered"],
            "abstained": status["abstained"],
            "errors": len(rows) - status["answered"] - status["abstained"],
            "missing": len(bank) - len(rows),
            "logical_model_calls": len(calls),
            "request_attempts": sum(a.get("request_sent", True) for a in attempts),
            "http_429": sum(
                a.get("http_status") == 429 and a.get("request_sent", True)
                for a in attempts
            ),
            "local_quota_blocks": sum(a.get("request_sent") is False for a in attempts),
            "submission_validation_rejections": sum(
                o.get("failure_kind") == "submission_validation" for o in observations
            ),
            "reviewer_rejections": sum(
                o.get("failure_kind") == "reviewer_rejection" for o in observations
            ),
            "action_schema_failures": sum(
                c.get("task") == "agent_action"
                and c.get("failure_kind") == "response_schema"
                for c in calls
            ),
            "review_response_schema_failures": sum(
                o.get("failure_kind") == "review_response_schema" for o in observations
            ),
            "api_latency_ms": sum(a.get("latency_ms", 0) for a in attempts),
            "client_wait_ms": sum(
                a.get("client_throttle_wait_ms", 0) for a in attempts
            ),
            "reported_total_tokens": sum(
                (c.get("usage") or {}).get("total_token_count", 0) for c in calls
            )
            + sum(
                (a.get("usage") or {}).get("total_token_count", 0)
                for a in attempts
                if a.get("status") == "error"
            ),
            "terminal_error_categories": dict(
                Counter(
                    r["trace"]["result"].get("error_category")
                    for r in rows
                    if r["trace"]["result"]["status"] == "error"
                )
            ),
            "offline_metrics": stats,
        }
        summary[key] = values
        lines.append(
            f"| {key} | {len(rows)}/{len(bank)} | {values['answered']} | {values['abstained']} | {values['errors']} | {values['missing']} | {len(calls)} | {values['http_429']} | {values['local_quota_blocks']} |"
        )
        if rows:
            command = [
                sys.executable,
                str(ROOT / "eval/grade_agent.py"),
                str(out / "dataset.json"),
                str(out / key / "runs.jsonl"),
                str(out / key / "ratings"),
            ]
            subprocess.run(command, check=True, cwd=ROOT)
    lines += [
        "",
        "These are answer-delivery counts, not independently graded correctness. Required-answer-unit coverage, unsupported claims and prohibited claims remain unrated. Each model folder contains raw traces and a blinded rating sheet/key for independent assessment. Reviewer acceptance is not an independent accuracy score.",
        "",
        "Course-only disables web. "
        f"Calculator enabled: {manifest.get('agent_config', {}).get('calculator_enabled', False)}. Each provider retained one worker, its shared rolling admission state and at most three transport attempts per logical call. Wall times include client pacing and are not isolated inference-speed measurements.",
        "",
        "Reproduce with eval/course_dataset_run.py; see docs/agent/COURSE12.md. Runtime source hashes/archive, dataset copy and portable corpus-snapshot reference are in manifest.json. All errors, abstentions and missing cases stay in designated denominators.",
        "",
    ]
    write_json(out / "summary.json", summary)
    (out / "report.md").write_text("\n".join(lines))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument(
        "--dataset",
        type=Path,
        default=ROOT / "data/evaluation/csci566_pilot_v1/course_openended_v2.json",
    )
    parser.add_argument("--db", type=Path)
    parser.add_argument("--env-file", type=Path)
    parser.add_argument("--prepare", action="store_true")
    parser.add_argument("--model-key", choices=list(MODELS))
    parser.add_argument(
        "--models",
        nargs="+",
        choices=list(MODELS),
        default=list(DEFAULT_MODEL_KEYS),
        help="Models to freeze during --prepare; no inference is sent by preparation",
    )
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--report", action="store_true")
    parser.add_argument("--rebuild-corpus", action="store_true")
    args = parser.parse_args()
    if args.env_file:
        from dotenv import load_dotenv

        load_dotenv(args.env_file, override=False)
    args.out = args.out.resolve()
    if args.prepare:
        if not args.db or not args.db.is_file():
            parser.error("--prepare requires an existing --db")
        prepare(args.out, args.dataset.resolve(), args.db.resolve(), args.models)
    elif args.rebuild_corpus:
        manifest = json.loads((args.out / "manifest.json").read_text())
        snapshot = ROOT / manifest["corpus_snapshot_path"]
        if digest(snapshot) != manifest["corpus_snapshot_sha256"]:
            raise ValueError("Corpus snapshot hash differs")
        rebuild_corpus(snapshot, args.out / "corpus.db")
        if corpus_hash(args.out / "corpus.db") != manifest["corpus_content_sha256"]:
            raise ValueError("Rebuilt corpus differs from recorded experiment")
    elif args.report:
        report(args.out)
    elif args.model_key:
        run_model(args.out, args.model_key, args.resume)
    else:
        parser.error("Select --prepare, --model-key, --report, or --rebuild-corpus")


if __name__ == "__main__":
    main()
