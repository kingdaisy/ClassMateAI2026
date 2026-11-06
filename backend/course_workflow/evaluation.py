"""Evaluator-only oracle fixtures. Runtime workflow and models never import this.

Gold page locators select supplied evidence; reference answers, answer units,
expected decisions, and prohibited claims are never passed to the workflow.
"""

import json
from pathlib import Path

from .fixtures import DEFAULT_PACK, FixtureRetriever, load_evidence_pages


def load_questions(pack: Path = DEFAULT_PACK) -> list[dict]:
    return [
        json.loads(line)
        for line in (pack / "questions.jsonl").read_text().splitlines()
        if line.strip()
    ]


def oracle_fixture(question_id: str, pack: Path = DEFAULT_PACK) -> FixtureRetriever:
    questions = {q["id"]: q for q in load_questions(pack)}
    if question_id not in questions:
        raise ValueError(f"Unknown development question ID: {question_id}")
    # These are the ONLY evaluator fields used; no output decisions derived here.
    keys = [
        json.loads(line)
        for line in (pack / "answer_keys.jsonl").read_text().splitlines()
        if line.strip()
    ]
    row = next(r for r in keys if r["id"] == question_id)
    locators = row["gold_evidence_pages"] + row["related_but_insufficient_pages"]
    lookup = {(p.source_filename, p.page_number): p for p in load_evidence_pages(pack)}
    selected = []
    seen = set()
    for locator in locators:
        key = (locator["filename"], locator["pdf_page"])
        if key not in seen:
            selected.append(lookup[key])  # Missing fixture is an error, never invented evidence.
            seen.add(key)
    retriever = FixtureRetriever(selected, questions[question_id]["corpus_id"])
    retriever.mode = "oracle-evidence-evaluator-no-search"
    return retriever
