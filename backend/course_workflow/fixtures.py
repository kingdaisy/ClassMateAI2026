"""Static fixture evidence only. This module does not read answer keys or search."""

import json
from pathlib import Path

from .schemas import Passage

DEFAULT_PACK = Path(__file__).resolve().parents[2] / "data/evaluation/course_path_dev_v1"


def load_evidence_pages(pack: Path = DEFAULT_PACK) -> list[Passage]:
    rows = [
        json.loads(line)
        for line in (pack / "evidence_pages.jsonl").read_text().splitlines()
        if line.strip()
    ]
    return [
        Passage(
            passage_id=f"{r['source_id']}:p{r['pdf_page']}",
            text=r["text"],
            source_filename=r["filename"],
            page_number=r["pdf_page"],
            source_locator=f"PDF page {r['pdf_page']} (one-based position)",
            metadata={k: v for k, v in r.items() if k not in ("text", "filename", "pdf_page")},
        )
        for r in rows
    ]


class FixtureRetriever:
    mode = "static-fixture-no-search"

    def __init__(self, passages: list[Passage], corpus_id: str):
        self.passages = passages
        self.corpus_id = corpus_id

    def retrieve(self, question: str, corpus_id: str, limit: int) -> list[Passage]:
        if corpus_id != self.corpus_id:
            raise ValueError("Fixture corpus does not match the requested corpus")
        return self.passages[:limit]
