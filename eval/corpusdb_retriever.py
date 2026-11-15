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
            meta = {
                k: r[k]
                for k in (
                    "score",
                    "heading",
                    "section_index",
                    "chunk_index",
                    "text_origin",
                    "source_type",
                )
                if r.get(k) is not None
            }
            out.append(
                {
                    "passage_id": r["passage_id"],
                    "text": r["text"],
                    "source_filename": r["filename"],
                    "page_number": r.get("page_number"),
                    "source_locator": None
                    if r.get("page_number")
                    else f"section {r.get('section_index')}",
                    "metadata": meta,
                }
            )
        return out

    def documents(self, corpus_id):
        """Storage filenames are stable document IDs; titles are human-readable hints."""
        rows = self.db.conn.execute(
            "SELECT filename, MAX(page_number) AS last_page, COUNT(*) AS chunks "
            "FROM passages WHERE corpus_id=? GROUP BY filename ORDER BY filename",
            (self.corpus_id_override or corpus_id,),
        ).fetchall()
        return [
            {
                "document_id": r["filename"],
                "title": r["filename"],
                "last_indexed_page": r["last_page"],
                "chunks": r["chunks"],
            }
            for r in rows
        ]

    def read_pages(self, corpus_id, document_id, page_number, neighbors=0):
        """Reassemble full extracted page text using original chunk character offsets."""
        rows = self.db.conn.execute(
            "SELECT * FROM passages WHERE corpus_id=? AND filename=? "
            "AND page_number BETWEEN ? AND ? ORDER BY page_number, char_start",
            (
                self.corpus_id_override or corpus_id,
                document_id,
                max(1, page_number - neighbors),
                page_number + neighbors,
            ),
        ).fetchall()
        pages = {}
        for r in rows:
            pages.setdefault(r["page_number"], []).append(r)
        out = []
        import hashlib

        for page, chunks in pages.items():
            text, end = "", 0
            for c in chunks:
                if c["char_start"] > end:
                    text += "\n"
                text += c["text"][max(0, end - c["char_start"]) :]
                end = max(end, c["char_end"])
            if text.strip():
                digest = hashlib.sha256(f"{corpus_id}:{document_id}:{page}".encode()).hexdigest()[
                    :20
                ]
                out.append(
                    {
                        "passage_id": f"page-{digest}",
                        "text": text,
                        "source_filename": document_id,
                        "page_number": page,
                        "source_locator": None,
                        "metadata": {
                            "kind": "course",
                            "complete_extracted_page": True,
                            "chunk_ids": [c["passage_id"] for c in chunks],
                        },
                    }
                )
        return out
