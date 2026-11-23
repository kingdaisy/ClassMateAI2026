"""Run Part 2's real LangGraph workflow over the shuffled bank and save traces.

Each output line is {"id", "condition", "prompt_format", "trace": <Part 2 record>}.
grade.py reads these directly through adapters.py.

Usage (from the repository root after the branches are merged):
    export GEMINI_API_KEY=...
    python eval/run_system.py eval/permuted_bank.json runs/slide_only.jsonl \
        --condition slide-only --retriever corpusdb --db corpus/course.db --limit 10

    # without the backend installed, to test the plumbing (records marked mock)
    python eval/run_system.py eval/permuted_bank.json runs/dry.jsonl --dry

Retrievers:
    corpusdb  Part 1 SQLite FTS5 index (real retrieval)          <- use for results
    fixture   Part 2's hand-picked evidence pages (38 pages)      <- plumbing check only
"""

import argparse
import json
import random
import sys
import time
from pathlib import Path

from datasets import load_dataset, runtime_input

HERE = Path(__file__).resolve().parent

MCQ_TEMPLATE = (
    "{q}\n\nOptions:\nA. {A}\nB. {B}\nC. {C}\nD. {D}\n\n"
    'Choose exactly one option. Start your answer with "Answer: <letter>", then explain.'
)


class Capture:
    def __init__(self):
        self.record = None

    def write(self, record):
        self.record = record


def load_backend(args):
    root = Path(args.repo_root).resolve()
    for p in (root, root / "backend"):
        if str(p) not in sys.path:
            sys.path.insert(0, str(p))
    from course_workflow.models import GeminiModel, load_local_env
    from course_workflow.workflow import run_course_question

    if args.system == "agent":
        from functools import partial

        from course_workflow.agent import AgentConfig, run_agent_question

        run_course_question = partial(
            run_agent_question,
            config=AgentConfig(
                web_enabled=not args.course_only,
                policy_format_example=args.policy_format_example,
                review_requires_contradiction_flag=not args.lenient_review,
                calculator_enabled=args.calculator,
                max_actions=args.max_actions,
                max_model_calls=args.max_model_calls,
                total_seconds=args.total_seconds,
            ),
        )

    load_local_env()
    if args.model == "fake":
        # Offline stand-in: drives the loop with no model service. NOT a measurement.
        from course_workflow.offline_model import ScriptedOfflineModel

        model = ScriptedOfflineModel()
        print(
            "model=fake: scripted offline stand-in, not a measurement.",
            file=sys.stderr,
        )
    elif args.provider == "openai":
        from course_workflow.openai_model import OpenAIModel

        model = OpenAIModel(
            args.model,
            base_url=args.base_url,
            inline_schema=args.schema_transport == "inline",
        )
        model.timeout_ms = 30000
        model.max_service_attempts = 1
    else:
        model = GeminiModel(args.model) if args.model else GeminiModel()
        model.timeout_ms = 30000
        model.max_service_attempts = 1
    if args.retriever == "corpusdb":
        sys.path.insert(0, str(HERE))
        from corpusdb_retriever import CorpusDBRetriever

        retriever = CorpusDBRetriever(args.db, corpus_id_override=args.db_corpus_id)
    else:
        from course_workflow.fixtures import DEFAULT_PACK, FixtureRetriever, load_evidence_pages

        manifest = json.loads((DEFAULT_PACK / "corpus_manifest.json").read_text())
        retriever = FixtureRetriever(load_evidence_pages(DEFAULT_PACK), manifest["corpus_id"])
    return run_course_question, model, retriever


def dry_trace(q, rng):
    """Trace in Part 2's exact schema_version 1 shape, filled with random values."""
    status = rng.choices(["answered", "abstained", "error"], [0.8, 0.17, 0.03])[0]
    page = (q.get("gold") or [rng.randint(6, 249)])[0]
    fname = "F26-midterm-review-250p.pdf"
    if rng.random() < 0.3:
        page = rng.randint(6, 249)
    passages = [
        {
            "passage_id": f"p{page}-{i}",
            "text": "…",
            "source_filename": fname,
            "page_number": page + i,
            "source_locator": None,
            "metadata": {},
        }
        for i in range(3)
    ]
    decision = "sufficient" if status == "answered" else "insufficient"
    letter = q.get("answer") if rng.random() < 0.75 else rng.choice("ABCD")
    result = {
        "run_id": "dry",
        "question": q["q"],
        "corpus_id": "dry",
        "status": status,
        "answer_text": f"Answer: {letter} — because [{passages[0]['passage_id']}]"
        if status == "answered"
        else "insufficient evidence",
        "citations": [],
        "abstention_reason": None,
        "error_category": None,
    }
    if status == "answered":
        c = dict(passages[0])
        c.pop("text")
        result["citations"] = [c]
    elif status == "abstained":
        result["abstention_reason"] = "insufficient"
    else:
        result["error_category"] = "model_error"
    return {
        "schema_version": 1,
        "run_id": "dry",
        "question": q["q"],
        "corpus_id": "dry",
        "model_identifier": "dry-model",
        "model_mode": "fake",
        "prompt_version": "course-only-v1",
        "retrieved_passages": passages,
        "evidence_assessment": {
            "decision": decision,
            "supporting_passage_ids": [passages[0]["passage_id"]],
            "explanation": "…",
            "missing_information": [],
            "confidence": round(rng.random(), 3),
        },
        "result": result,
        "model_calls": [{"task": "assess"}, {"task": "generate"}][
            : 2 if status == "answered" else 1
        ],
        "errors": [],
        "timings_ms": {"total": rng.randint(800, 4000)},
        "mock": True,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("bank")
    ap.add_argument("out")
    ap.add_argument("--condition", default="slide-only")
    ap.add_argument("--system", choices=["baseline", "agent"], default="baseline")
    ap.add_argument("--course-only", action="store_true")
    ap.add_argument(
        "--policy-format-example",
        action="store_true",
        help="diagnostic: lead the policy with the submission rules and append a "
        "worked example; makes this a different condition from the archived runs",
    )
    ap.add_argument(
        "--calculator",
        action=argparse.BooleanOptionalAction,
        default=None,
        help="set the calculator independently of web access; default follows "
        "--course-only, as the archived runs did",
    )
    ap.add_argument(
        "--lenient-review",
        action="store_true",
        help="diagnostic: drop contradictions_and_uncertainties_handled from the "
        "acceptance conjunction; a different condition from the archived runs",
    )
    ap.add_argument("--max-actions", type=int, default=12)
    ap.add_argument("--max-model-calls", type=int, default=16)
    ap.add_argument("--total-seconds", type=float, default=180)
    ap.add_argument("--retriever", choices=["corpusdb", "fixture"], default="corpusdb")
    ap.add_argument("--db", default="corpus/course.db", help="Part 1 SQLite file")
    ap.add_argument(
        "--db-corpus-id", default=None, help="corpus_id used at ingest time (None = all)"
    )
    ap.add_argument("--corpus-id", default="csci566", help="corpus_id passed to the workflow")
    ap.add_argument("--repo-root", default=".")
    ap.add_argument(
        "--provider",
        choices=("gemini", "openai"),
        default="gemini",
        help="which live model service to drive the agent with",
    )
    ap.add_argument(
        "--base-url",
        default=None,
        help="OpenAI-compatible endpoint (default: https://api.openai.com/v1)",
    )
    ap.add_argument(
        "--model",
        default=None,
        help='model id for the chosen provider, or "fake" for the offline '
        "stand-in (not a measurement)",
    )
    ap.add_argument(
        "--schema-transport",
        choices=["strict", "inline"],
        default="strict",
        help=(
            "openai only. strict: schema sent out of band, rewritten by _strictify "
            "(min/max and item counts dropped). inline: schema stated in the prompt "
            "with response_format=json_object, nothing rewritten. Use inline to test "
            "whether strict mode itself, rather than the model, explains a result."
        ),
    )
    ap.add_argument("--retrieval-limit", type=int, default=8)
    ap.add_argument("--limit", type=int)
    ap.add_argument("--dry", action="store_true", help="no backend; random trace-shaped records")
    args = ap.parse_args()

    bank = load_dataset(args.bank)[: args.limit]
    rng = random.Random(0)
    if not args.dry:
        run, model, retriever = load_backend(args)

    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as f:
        for i, q in enumerate(bank, 1):
            fmt = "native-options"
            if args.dry:
                trace = dry_trace(q, rng)
            else:
                cap = Capture()
                kwargs = dict(
                    retriever=retriever,
                    model=model,
                    recorder=cap,
                    retrieval_limit=args.retrieval_limit,
                )
                public = runtime_input(q)
                if not public["options"]:
                    question, fmt = public["question"], "open"
                else:
                    question, fmt = (
                        MCQ_TEMPLATE.format(q=public["question"], **public["options"]),
                        "options-in-question",
                    )
                if args.system == "agent" and public["options"]:
                    kwargs["options"] = public["options"]
                t0 = time.time()
                err = "no_trace_recorded"
                try:
                    run(question, args.corpus_id, **kwargs)
                    trace = cap.record
                except Exception as e:  # workflow should never raise; record it if it does
                    trace = None
                    err = f"runner_exception: {type(e).__name__}"
                if trace is None:
                    trace = {
                        "schema_version": 1,
                        "result": {"status": "error", "error_category": err},
                        "timings_ms": {"total": round((time.time() - t0) * 1000, 3)},
                    }
            trace["evaluation_system"] = args.system
            line = {
                "id": q["id"],
                "condition": args.condition,
                "prompt_format": fmt,
                "trace": trace,
            }
            if args.dry:
                line["mock"] = True
            f.write(json.dumps(line, ensure_ascii=False) + "\n")
            status = (trace.get("result") or {}).get("status")
            print(f"[{i}/{len(bank)}] {q['id']} -> {status}")


if __name__ == "__main__":
    main()
