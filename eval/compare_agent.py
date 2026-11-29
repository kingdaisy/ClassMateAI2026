"""Reproducible paired comparison. Run from repo root with backend environment.

Smoke precedes frozen comparison. Never pretend missing credentials are a zero score.
"""

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

from datasets import load_dataset

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "backend"))
from corpusdb_retriever import CorpusDBRetriever  # noqa: E402
from course_workflow.agent import AgentConfig, run_agent_question  # noqa: E402
from course_workflow.models import GeminiModel, load_local_env  # noqa: E402
from course_workflow.verification import add_verifier_arguments  # noqa: E402
from course_workflow.workflow import run_course_question  # noqa: E402
from run_system import Capture  # noqa: E402


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--db", required=True)
    p.add_argument("--out", default="results/agent-2026-11-14")
    p.add_argument("--model", default=None)
    add_verifier_arguments(p)
    a = p.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    if not Path(a.db).is_file():
        p.error("Database is missing; ingest materials first")
    if (out / "manifest.json").exists():
        history = out / "history" / datetime.now(UTC).strftime("%Y%m%dT%H%M%S%fZ")
        history.mkdir(parents=True, exist_ok=True)
        for filename in ["manifest.json", "development_smoke.jsonl"]:
            if (out / filename).exists():
                shutil.copy2(out / filename, history / filename)
    load_local_env()
    model = GeminiModel(a.model)
    model.timeout_ms, model.max_service_attempts = 30000, 1
    config = AgentConfig(
        answer_verifier=a.answer_verifier, faithfulness_threshold=a.faithfulness_threshold
    )
    retriever = CorpusDBRetriever(a.db)
    datasets = {
        name: ROOT / "data/evaluation/csci566_pilot_v1" / filename
        for name, filename in [
            ("benchmark40", "benchmark.json"),
            ("course12", "course_openended_v2.json"),
            ("web8", "web_search_openended_v1.json"),
        ]
    }
    manifest = {
        "created_at": datetime.now(UTC).isoformat(),
        "source_head": subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip(),
        "remote_heads": subprocess.check_output(
            [
                "git",
                "for-each-ref",
                "--format=%(refname:short) %(objectname)",
                "refs/remotes/origin",
            ],
            text=True,
        ).splitlines(),
        "source_sha256": {
            str(f.relative_to(ROOT)): sha(f)
            for folder in ["backend/course_workflow", "eval", "corpus"]
            for f in sorted((ROOT / folder).glob("*.py"))
        },
        "tests_sha256": {
            str(f.relative_to(ROOT)): sha(f)
            for f in sorted((ROOT / "backend/tests").glob("test_agent*.py"))
        },
        "dependency_sha256": {
            p: sha(ROOT / p) for p in ["backend/pyproject.toml", "backend/uv.lock"]
        },
        "corpus_db_sha256": sha(a.db),
        "corpus_db": str(Path(a.db).resolve()),
        "corpus_stats": retriever.db.stats(),
        "documents": retriever.documents("csci566"),
        "materials_sha256": {
            str(f.relative_to(ROOT)): sha(f)
            for f in sorted((ROOT / "materials").rglob("*"))
            if f.is_file() and f.suffix in (".pdf", ".txt")
        },
        "model": model.model_id,
        "generation": {"temperature": 0, "max_output_tokens": 4096},
        "model_timeout_ms": model.timeout_ms,
        "max_service_attempts": 1,
        "agent_config": config.model_dump(),
        "baseline_budget": {
            "retrieval_limit": 8,
            "max_model_calls": 4,
            "max_service_attempts": 1,
            "model_timeout_ms": 30000,
        },
        "credentials": {
            k: bool(os.getenv(k, "").strip()) for k in ["GEMINI_API_KEY", "TAVILY_API_KEY"]
        },
        "datasets": {
            k: {
                "path": str(v.relative_to(ROOT)),
                "sha256": sha(v),
                "designated_n": len(load_dataset(v)),
                "attempted_n_per_system": 0,
            }
            for k, v in datasets.items()
        },
        "notes": [
            "Baseline uses the same SQLite retriever, corpus, rendered question, model and generation settings.",
            "Agent has a larger explicit investigation budget; compare resources alongside quality.",
            "No model-judged rubric scores; human semantic ratings required.",
        ],
    }
    smoke = []
    for name, run in [("baseline", run_course_question), ("agent", run_agent_question)]:
        cap = Capture()
        kwargs = {"retriever": retriever, "model": model, "recorder": cap}
        if name == "agent":
            kwargs["config"] = config
        run("Explain what gradient clipping changes and what it preserves.", "csci566", **kwargs)
        smoke.append({"id": "dev-smoke-clipping", "condition": name, "trace": cap.record})
    (out / "development_smoke.jsonl").write_text("".join(json.dumps(r) + "\n" for r in smoke))
    manifest["development_smoke"] = {r["condition"]: r["trace"]["result"]["status"] for r in smoke}
    blocked = not manifest["credentials"]["GEMINI_API_KEY"] or any(
        r["trace"]["result"]["status"] == "error" for r in smoke
    )
    manifest["additional_runner_preflight"] = {}
    for system in ["baseline", "agent"]:
        path = out / f"runner-{system}-smoke.jsonl"
        if path.exists():
            rows = [json.loads(line) for line in path.read_text().splitlines() if line]
            manifest["additional_runner_preflight"][system] = {
                "file": path.name,
                "attempted_n": len(rows),
                "question_ids": [r["id"] for r in rows],
                "statuses": [r["trace"]["result"]["status"] for r in rows],
                "phase": "preflight; excluded from frozen comparison, retained in attempt accounting",
            }
    manifest["comparison_status"] = "blocked_before_freeze" if blocked else "configuration_frozen"
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2))
    if blocked:
        print(
            "Live comparison blocked; saved development smoke errors and designated counts. No quality scores."
        )
        return
    for name, path in datasets.items():
        if name == "web8" and not manifest["credentials"]["TAVILY_API_KEY"]:
            manifest["datasets"][name]["blocked_reason"] = "TAVILY_API_KEY missing"
            continue
        runs = out / f"{name}.jsonl"
        with runs.open("w") as f:
            for system in ["baseline", "agent"]:
                command = [
                    sys.executable,
                    str(ROOT / "eval/run_system.py"),
                    str(path),
                    str(out / f"{name}-{system}.jsonl"),
                    "--system",
                    system,
                    "--condition",
                    system,
                    "--db",
                    a.db,
                    "--model",
                    model.model_id,
                    "--answer-verifier",
                    a.answer_verifier,
                    "--faithfulness-threshold",
                    str(a.faithfulness_threshold),
                ]
                subprocess.run(command, check=True)
                f.write((out / f"{name}-{system}.jsonl").read_text())
        manifest["datasets"][name]["attempted_n_per_system"] = len(load_dataset(path))
        subprocess.run(
            [
                sys.executable,
                str(ROOT / "eval/grade_agent.py"),
                str(path),
                str(runs),
                str(out / name),
            ],
            check=True,
        )
    manifest["comparison_status"] = "completed_available_sets"
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main()
