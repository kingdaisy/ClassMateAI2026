"""Run the seven suggested terminal questions with live Gemini and fixture context.

Run from the backend in the terminal with GEMINI_API_KEY available:
    uv run python examples/check_suggested_questions.py

No gold labels or reference answers are used. Rates describe this small selected
question set, not a held-out benchmark. HTTP/service errors stay separate.
"""

import argparse
import json
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

from course_workflow import run_course_question
from course_workflow.cli import show_service_retry
from course_workflow.fixtures import DEFAULT_PACK, FixtureRetriever, load_evidence_pages
from course_workflow.models import GeminiModel

QUESTIONS = [
    "What is gradient clipping, and which problem does it address?",
    "Why does a bagging bootstrap sample contain about 63% unique training rows? "
    "What are the omitted rows called?",
    "In the worked two-hidden-unit ReLU example, what are the hidden activations, "
    "prediction, and squared loss?",
    "For a 7×7×3 input, eight 3×3 convolution filters, stride 1, and padding 1, "
    "what are the output shape and total parameters including biases?",
    "Does an LSTM forget-gate value near one retain or discard old memory? "
    "How do the input and output gates differ?",
    "Why should GNN node updates read the previous layer instead of overwriting "
    "node values in place?",
    "With inverted dropout, activation 2 and keep probability 0.5, what values "
    "can occur during training, and what happens at evaluation?",
]


def summarize(results):
    counts = Counter(r["status"] for r in results)
    attempted = len(results)
    evaluated = counts["answered"] + counts["abstained"]
    return {
        "attempted": attempted,
        "answered": counts["answered"],
        "abstained": counts["abstained"],
        "errors": counts["error"],
        "abstention_rate_all_attempts": counts["abstained"] / attempted if attempted else None,
        "abstention_rate_excluding_errors": counts["abstained"] / evaluated if evaluated else None,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model-id", default="gemini-3.5-flash-lite")
    parser.add_argument("--output-dir", type=Path, default=Path("runs"))
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%S%fZ")
    trace = args.output_dir / f"suggested_questions_{stamp}.jsonl"
    report_path = args.output_dir / "suggested_questions_summary.json"
    corpus = json.loads((DEFAULT_PACK / "corpus_manifest.json").read_text())["corpus_id"]
    pages = load_evidence_pages()
    model = GeminiModel(args.model_id, on_retry=show_service_retry)
    retriever = FixtureRetriever(pages, corpus)
    results = []
    report = {
        "model": model.model_id,
        "model_mode": model.mode,
        "context": f"All {len(pages)} prepared fixture pages; no genuine retrieval or oracle selection",
        "complete": False,
        "planned_questions": len(QUESTIONS),
        "trace_path": str(trace.resolve()),
        "results": results,
        "note": "Seven suggested development questions; not a held-out benchmark. Errors are separate.",
    }

    def save():
        report.update(summarize(results))
        report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n")

    save()
    print(
        f"LIVE {model.model_id}; {len(pages)} fixture pages; {len(QUESTIONS)} questions.",
        flush=True,
    )
    print(f"Report: {report_path.resolve()}", flush=True)
    for index, question in enumerate(QUESTIONS, 1):
        print(f"[{index}/{len(QUESTIONS)}] {question}", flush=True)
        result = run_course_question(
            question, corpus, retriever=retriever, model=model, retrieval_limit=100, log_path=trace
        )
        results.append({"number": index, **result.model_dump(mode="json")})
        save()
        print(f"  {result.status.upper()} — {len(result.citations)} citation(s)", flush=True)
        if result.error_category == "configuration_error":
            print(result.answer_text, flush=True)
            print("Stopped: credentials unavailable; remaining questions were not attempted.")
            return 1
    report["complete"] = True
    save()
    print(json.dumps(summarize(results), indent=2), flush=True)
    print(f"Saved report: {report_path.resolve()}")
    print(f"Saved raw traces: {trace.resolve()}")
    return 1 if report["errors"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
