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
import inspect
import json
import random
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent

MCQ_TEMPLATE = (
    "{q}\n\nOptions:\nA. {A}\nB. {B}\nC. {C}\nD. {D}\n\n"
    "Choose exactly one option. Start your answer with \"Answer: <letter>\", then explain."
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

    load_local_env()
    model = GeminiModel(args.model) if args.model else GeminiModel()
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
    passages = [{"passage_id": f"p{page}-{i}", "text": "…", "source_filename": fname,
                 "page_number": page + i, "source_locator": None, "metadata": {}} for i in range(3)]
    decision = "sufficient" if status == "answered" else "insufficient"
    letter = q.get("answer") if rng.random() < 0.75 else rng.choice("ABCD")
    result = {"run_id": "dry", "question": q["q"], "corpus_id": "dry", "status": status,
              "answer_text": f"Answer: {letter} — because [{passages[0]['passage_id']}]" if status == "answered"
              else "insufficient evidence", "citations": [], "abstention_reason": None, "error_category": None}
    if status == "answered":
        c = dict(passages[0]); c.pop("text")
        result["citations"] = [c]
    elif status == "abstained":
        result["abstention_reason"] = "insufficient"
    else:
        result["error_category"] = "model_error"
    return {
        "schema_version": 1, "run_id": "dry", "question": q["q"], "corpus_id": "dry",
        "model_identifier": "dry-model", "model_mode": "fake", "prompt_version": "course-only-v1",
        "retrieved_passages": passages,
        "evidence_assessment": {"decision": decision, "supporting_passage_ids": [passages[0]["passage_id"]],
                                "explanation": "…", "missing_information": [],
                                "confidence": round(rng.random(), 3)},
        "result": result, "model_calls": [{"task": "assess"}, {"task": "generate"}][: 2 if status == "answered" else 1],
        "errors": [], "timings_ms": {"total": rng.randint(800, 4000)}, "mock": True,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("bank")
    ap.add_argument("out")
    ap.add_argument("--condition", default="slide-only")
    ap.add_argument("--retriever", choices=["corpusdb", "fixture"], default="corpusdb")
    ap.add_argument("--db", default="corpus/course.db", help="Part 1 SQLite file")
    ap.add_argument("--db-corpus-id", default=None, help="corpus_id used at ingest time (None = all)")
    ap.add_argument("--corpus-id", default="csci566", help="corpus_id passed to the workflow")
    ap.add_argument("--repo-root", default=".")
    ap.add_argument("--model", default=None, help="Gemini model id (default: backend default)")
    ap.add_argument("--retrieval-limit", type=int, default=8)
    ap.add_argument("--limit", type=int)
    ap.add_argument("--dry", action="store_true", help="no backend; random trace-shaped records")
    args = ap.parse_args()

    if args.bank.endswith(".jsonl"):  # open-ended set, e.g. course_path_dev_v1/questions.jsonl
        bank = [json.loads(l) for l in open(args.bank, encoding="utf-8") if l.strip()][: args.limit]
    else:
        bank = json.load(open(args.bank, encoding="utf-8"))[: args.limit]
    for q in bank:
        q.setdefault("q", q.get("question"))
    rng = random.Random(0)
    if not args.dry:
        run, model, retriever = load_backend(args)
        takes_options = "options" in inspect.signature(run).parameters

    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as f:
        for i, q in enumerate(bank, 1):
            fmt = "native-options"
            if args.dry:
                trace = dry_trace(q, rng)
            else:
                cap = Capture()
                kwargs = dict(retriever=retriever, model=model, recorder=cap,
                              retrieval_limit=args.retrieval_limit)
                if not q.get("options"):
                    question, fmt = q["q"], "open"
                elif takes_options:
                    question = q["q"]
                    kwargs["options"] = q["options"]
                else:
                    question, fmt = MCQ_TEMPLATE.format(q=q["q"], **q["options"]), "options-in-question"
                t0 = time.time()
                err = "no_trace_recorded"
                try:
                    run(question, args.corpus_id, **kwargs)
                    trace = cap.record
                except Exception as e:  # workflow should never raise; record it if it does
                    trace = None
                    err = f"runner_exception: {type(e).__name__}"
                if trace is None:
                    trace = {"schema_version": 1, "result": {"status": "error", "error_category": err},
                             "timings_ms": {"total": round((time.time() - t0) * 1000, 3)}}
            line = {"id": q["id"], "condition": args.condition, "prompt_format": fmt, "trace": trace}
            if args.dry:
                line["mock"] = True
            f.write(json.dumps(line, ensure_ascii=False) + "\n")
            status = (trace.get("result") or {}).get("status")
            print(f"[{i}/{len(bank)}] {q['id']} -> {status}")


if __name__ == "__main__":
    main()
