"""Run from backend: uv run python examples/offline_examples.py

Explicitly scripted engineering examples, not semantic or retrieval evaluation.
Real course examples use original supplied page text; synthetic conflict/error
cases are clearly marked and never claim to be course statements.
"""

import argparse
from pathlib import Path

from course_workflow import Passage, run_course_question
from course_workflow.evaluation import load_questions, oracle_fixture
from course_workflow.fixtures import FixtureRetriever
from course_workflow.models import FakeModel, ModelReply


class MalformedModel(FakeModel):
    def __init__(self):
        super().__init__()
        self.model_id = "fake-malformed-engineering-fixture"

    def complete(self, **kwargs):
        return ModelReply(text='{"decision":"INVALID_SYNTHETIC_OUTPUT"}')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--log", type=Path, default=Path("runs/offline_examples.jsonl"))
    args = parser.parse_args()
    by_id = {q["id"]: q for q in load_questions()}
    for question_id, decision in (
        ("Q05", "sufficient"),
        ("Q13", "sufficient"),
        ("Q15", "insufficient"),
    ):
        row = by_id[question_id]
        result = run_course_question(
            row["question"],
            row["corpus_id"],
            retriever=oracle_fixture(question_id),
            model=FakeModel(decision),
            log_path=args.log,
        )
        print(f"OFFLINE oracle {question_id}: {result.status} ({result.run_id})")
    passages = [
        Passage(
            passage_id=f"synthetic:{i}",
            text=text,
            source_filename="ENGINEERING_SYNTHETIC.txt",
            source_locator=f"Synthetic statement {i}",
            metadata={"synthetic": True},
        )
        for i, text in enumerate(
            ("SYNTHETIC: switch X is enabled.", "SYNTHETIC: switch X is disabled."), 1
        )
    ]
    for model in (FakeModel("conflicting"), MalformedModel()):
        result = run_course_question(
            "SYNTHETIC ENGINEERING CASE: is switch X enabled?",
            "engineering-only",
            retriever=FixtureRetriever(passages, "engineering-only"),
            model=model,
            log_path=args.log,
        )
        print(f"SYNTHETIC {model.model_id}: {result.status} ({result.run_id})")
    print(f"Traces: {args.log.resolve()}; these examples do not measure grounding.")


if __name__ == "__main__":
    main()
