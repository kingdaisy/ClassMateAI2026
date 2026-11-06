import argparse
import json
import sys
from collections import Counter
from pathlib import Path

from .evaluation import load_questions, oracle_fixture
from .fixtures import DEFAULT_PACK, FixtureRetriever, load_evidence_pages
from .models import FakeModel, GeminiModel
from .terminal import run_terminal
from .workflow import run_course_question


def show_service_retry(event):
    print(
        f"Gemini HTTP {event['http_status']}: retrying in {event['delay_seconds']:g}s "
        f"(attempt {event['next_attempt']}/{event['max_attempts']})…",
        file=sys.stderr,
        flush=True,
    )


def parser():
    root = argparse.ArgumentParser(description="Part 2 course-only LangGraph prototype")
    commands = root.add_subparsers(dest="command", required=True)
    for name in ("question", "batch", "chat"):
        cmd = commands.add_parser(name)
        cmd.add_argument("--model", choices=("live", "fake"), default="live")
        cmd.add_argument("--model-id", help="Gemini model ID; otherwise GEMINI_MODEL/default")
        cmd.add_argument(
            "--evidence-mode",
            choices=("fixture",) if name == "chat" else ("fixture", "oracle"),
            default="fixture",
            help="Static passages or evaluator-selected gold page locators; neither searches",
        )
        cmd.add_argument(
            "--passage-id",
            action="append",
            default=[],
            help="Static fixture ID (repeatable), e.g. b4:p128",
        )
        cmd.add_argument(
            "--fake-decision",
            choices=("sufficient", "insufficient", "conflicting"),
            default="insufficient",
            help="Explicitly scripted offline decision for ALL inputs",
        )
        cmd.add_argument("--retrieval-limit", type=int, default=100 if name == "chat" else 8)
        cmd.add_argument("--pack", type=Path, default=DEFAULT_PACK)
        cmd.add_argument("--log", type=Path, default=Path("runs/course_runs.jsonl"))
        if name == "question":
            source = cmd.add_mutually_exclusive_group(required=True)
            source.add_argument("--question")
            source.add_argument("--question-id", help="Development-pack question, e.g. Q05")
            cmd.add_argument("--corpus-id", help="Defaults to pack manifest's corpus ID")
        elif name == "batch":
            cmd.add_argument("--question-ids", nargs="+", help="Optional subset, e.g. Q05 Q15")
        else:
            cmd.add_argument("--corpus-id", help="Defaults to pack manifest's corpus ID")
    return root


def main(argv=None):
    cli = parser()
    args = cli.parse_args(argv)
    if args.model != "fake" and args.fake_decision != "insufficient":
        cli.error("--fake-decision only applies to --model fake")
    if args.evidence_mode == "oracle" and args.passage_id:
        cli.error("Use oracle locators or explicit fixture IDs, not both")
    if args.command == "question" and args.evidence_mode == "oracle" and not args.question_id:
        cli.error("Oracle mode requires --question-id; use fixture IDs for your own question")
    try:
        manifest = json.loads((args.pack / "corpus_manifest.json").read_text())
        if args.command == "chat":
            lookup = {p.passage_id: p for p in load_evidence_pages(args.pack)}
            selected = (
                [lookup[i] for i in args.passage_id] if args.passage_id else list(lookup.values())
            )
            if len({p.passage_id for p in selected}) != len(selected):
                cli.error("Duplicate --passage-id values")
            if not 1 <= args.retrieval_limit <= 100:
                cli.error("--retrieval-limit must be between 1 and 100")
            return run_terminal(
                retriever=FixtureRetriever(selected, manifest["corpus_id"]),
                model=FakeModel(args.fake_decision)
                if args.model == "fake"
                else GeminiModel(args.model_id, on_retry=show_service_retry),
                corpus_id=args.corpus_id or manifest["corpus_id"],
                retrieval_limit=args.retrieval_limit,
                log_path=args.log,
            )
        questions = load_questions(args.pack)
        by_id = {q["id"]: q for q in questions}
        if args.command == "question":
            if args.question_id:
                rows = [by_id[args.question_id]]
                if args.corpus_id and args.corpus_id != rows[0]["corpus_id"]:
                    cli.error("--corpus-id must match the selected question's corpus")
            else:
                rows = [
                    {
                        "id": None,
                        "question": args.question,
                        "corpus_id": args.corpus_id or manifest["corpus_id"],
                    }
                ]
        else:
            rows = [by_id[i] for i in args.question_ids] if args.question_ids else questions
        if args.evidence_mode == "fixture":
            lookup = {p.passage_id: p for p in load_evidence_pages(args.pack)}
            if not args.passage_id:
                cli.error(
                    "Fixture mode requires --passage-id. For development inputs use "
                    "--evidence-mode oracle explicitly. No search is implemented."
                )
            selected = [lookup[i] for i in args.passage_id]
            if len({p.passage_id for p in selected}) != len(selected):
                cli.error("Duplicate --passage-id values")
        model = (
            FakeModel(args.fake_decision)
            if args.model == "fake"
            else GeminiModel(args.model_id, on_retry=show_service_retry)
        )
        print(
            f"model={model.mode}; evidence={args.evidence_mode}; no genuine retrieval. "
            + (
                "OFFLINE engineering exercise only."
                if args.model == "fake"
                else "Live Gemini requested."
            ),
            file=sys.stderr,
        )
        results = []
        for row in rows:
            retriever = (
                oracle_fixture(row["id"], args.pack)
                if args.evidence_mode == "oracle"
                else (FixtureRetriever(selected, manifest["corpus_id"]))
            )
            result = run_course_question(
                row["question"],
                row["corpus_id"],
                retriever=retriever,
                model=model,
                retrieval_limit=args.retrieval_limit,
                log_path=args.log,
            )
            results.append((row["id"], result))
        if args.command == "question":
            output = results[0][1].model_dump(mode="json")
        else:
            output = dict(
                count=len(results),
                model_mode=model.mode,
                evidence_mode=args.evidence_mode,
                statuses=dict(Counter(r.status for _, r in results)),
                trace_path=str(args.log.resolve()),
                note="Development plumbing check, not grounding accuracy or genuine retrieval evaluation. "
                "Fake decisions are operator-scripted; no comparison with gold answers was performed.",
                results=[
                    {
                        "question_id": i,
                        "run_id": r.run_id,
                        "status": r.status,
                        "error_category": r.error_category,
                    }
                    for i, r in results
                ],
            )
        print(json.dumps(output, indent=2, ensure_ascii=False))
        return 1 if any(r.status == "error" for _, r in results) else 0
    except (KeyError, ValueError, OSError) as exc:
        # Configuration/data errors before workflow entry; never echo exception contents.
        cli.error(
            f"Cannot load the requested input/fixture ({type(exc).__name__}). "
            "Check --pack, question ID, and passage IDs."
        )


if __name__ == "__main__":
    raise SystemExit(main())
