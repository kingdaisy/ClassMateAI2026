"""Run a real tool agent from the repository root, in the deadline-owning process."""

import argparse
import json
import sys
from pathlib import Path

from .agent import AgentConfig, run_agent_question
from .models import GeminiModel
from .offline_model import ScriptedOfflineModel


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("question")
    parser.add_argument("--db", required=True)
    parser.add_argument("--corpus-id", default="csci566")
    parser.add_argument("--model-id")
    parser.add_argument(
        "--model",
        choices=("live", "fake"),
        default="live",
        help="fake drives the loop offline with a scripted stand-in; not a measurement",
    )
    parser.add_argument("--course-only", action="store_true", help="disable web access")
    parser.add_argument("--calculator", action=argparse.BooleanOptionalAction, default=True)
    parser.add_argument("--log-path", default="runs/agent_runs.jsonl")
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[2]
    sys.path.insert(0, str(root))
    from eval.corpusdb_retriever import CorpusDBRetriever

    if not Path(args.db).is_file():
        parser.error("Database is missing; ingest the course materials first")
    retriever = CorpusDBRetriever(args.db)
    if args.model == "fake":
        model = ScriptedOfflineModel()
        print("model=fake: scripted offline stand-in. Not a measurement.", file=sys.stderr)
    else:
        model = GeminiModel(args.model_id, timeout_ms=60000)
        model.max_service_attempts = 1
    result = run_agent_question(
        args.question,
        args.corpus_id,
        retriever=retriever,
        model=model,
        config=AgentConfig(web_enabled=not args.course_only, calculator_enabled=args.calculator),
        log_path=args.log_path,
    )
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 1 if result["status"] == "error" else 0


if __name__ == "__main__":
    raise SystemExit(main())
