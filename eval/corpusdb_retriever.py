"""Glue between Part 1 (corpus/db.py, SQLite FTS5) and Part 2 (Retriever protocol).

Part 2 expects:  retrieve(question, corpus_id, limit) -> list[Passage-like dict]
Part 1 provides: CorpusDB(path).search(question, k=..., corpus_id=...) -> list[dict]

This file belongs with Part 2 once the branches merge; it lives here so evaluation
can run real retrieval before then.
"""


class CorpusDBRetriever:
    mode = "sqlite-fts5"

    def __init__(self, db_path, *, corpus_id_override=None, source_type=None):
        from corpus.db import CorpusDB  # Part 1 package; repo root must be on sys.path

        self.db = CorpusDB(db_path)
        self.corpus_id_override = corpus_id_override
        self.source_type = source_type

    def retrieve(self, question, corpus_id, limit):
        rows = self.db.search(
            question,
            k=limit,
            corpus_id=self.corpus_id_override or corpus_id,
            source_type=self.source_type,
        )
        out = []
        for r in rows:
            if not (r.get("text") or "").strip():
                continue
            meta = {k: r[k] for k in ("score", "heading", "section_index", "chunk_index",
                                      "text_origin", "source_type") if r.get(k) is not None}
            out.append({
                "passage_id": r["passage_id"],
                "text": r["text"],
                "source_filename": r["filename"],
                "page_number": r.get("page_number"),
                "source_locator": None if r.get("page_number") else f"section {r.get('section_index')}",
                "metadata": meta,
            })
        return out
