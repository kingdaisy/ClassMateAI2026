"""Run a real tool agent from the repository root, in the deadline-owning process."""

import argparse
import json
import sys
from pathlib import Path

from .agent import AgentConfig, run_agent_question
from .models import create_live_model
from .verification import add_verifier_arguments


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("question")
    parser.add_argument("--db", required=True)
    parser.add_argument("--corpus-id", default="csci566")
    parser.add_argument("--model-id")
    parser.add_argument("--provider", choices=["gemini", "groq"], default="gemini")
    parser.add_argument("--total-seconds", type=float)
    parser.add_argument("--course-only", action="store_true")
    parser.add_argument("--log-path", default="runs/agent_runs.jsonl")
    add_verifier_arguments(parser)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[2]
    sys.path.insert(0, str(root))
    from eval.corpusdb_retriever import CorpusDBRetriever

    if not Path(args.db).is_file():
        parser.error("Database is missing; ingest the course materials first")
    retriever = CorpusDBRetriever(args.db)
    model = create_live_model(args.provider, args.model_id, timeout_ms=30000)
    model.max_service_attempts = 1
    result = run_agent_question(
        args.question,
        args.corpus_id,
        retriever=retriever,
        model=model,
        config=AgentConfig(
            web_enabled=not args.course_only,
            answer_verifier=args.answer_verifier,
            faithfulness_threshold=args.faithfulness_threshold,
            total_seconds=args.total_seconds or (600 if args.provider == "groq" else 180),
        ),
        log_path=args.log_path,
    )
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 1 if result["status"] == "error" else 0


if __name__ == "__main__":
    raise SystemExit(main())
