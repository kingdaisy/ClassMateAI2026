"""SQLite store for course passages and their FTS5 search index."""

import json
import re
import sqlite3
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Iterator

SOURCE_TYPES = ("slide", "note", "syllabus")

_SCHEMA = """
PRAGMA user_version = 1;

CREATE TABLE IF NOT EXISTS passages (
    passage_id    TEXT PRIMARY KEY,
    corpus_id     TEXT NOT NULL,
    source_type   TEXT NOT NULL CHECK (source_type IN ('slide', 'note', 'syllabus')),
    filename      TEXT NOT NULL,
    page_number   INTEGER,
    section_index INTEGER NOT NULL,
    heading       TEXT,
    chunk_index   INTEGER NOT NULL,
    char_start    INTEGER NOT NULL,
    char_end      INTEGER NOT NULL,
    text          TEXT NOT NULL,
    text_origin   TEXT NOT NULL DEFAULT 'extract' CHECK (text_origin IN ('extract', 'ocr'))
);

CREATE INDEX IF NOT EXISTS idx_passages_document
    ON passages (corpus_id, filename, section_index, chunk_index);

CREATE VIRTUAL TABLE IF NOT EXISTS passages_fts USING fts5(
    passage_id UNINDEXED,
    heading,
    text,
    content='passages',
    content_rowid='rowid',
    tokenize='porter unicode61'
);

CREATE TRIGGER IF NOT EXISTS passages_ai AFTER INSERT ON passages BEGIN
    INSERT INTO passages_fts(rowid, passage_id, heading, text)
    VALUES (new.rowid, new.passage_id, coalesce(new.heading, ''), new.text);
END;

CREATE TRIGGER IF NOT EXISTS passages_ad AFTER DELETE ON passages BEGIN
    INSERT INTO passages_fts(passages_fts, rowid, passage_id, heading, text)
    VALUES (
        'delete',
        old.rowid,
        old.passage_id,
        coalesce(old.heading, ''),
        old.text
    );
END;

CREATE TRIGGER IF NOT EXISTS passages_au AFTER UPDATE ON passages BEGIN
    INSERT INTO passages_fts(passages_fts, rowid, passage_id, heading, text)
    VALUES (
        'delete',
        old.rowid,
        old.passage_id,
        coalesce(old.heading, ''),
        old.text
    );
    INSERT INTO passages_fts(rowid, passage_id, heading, text)
    VALUES (new.rowid, new.passage_id, coalesce(new.heading, ''), new.text);
END;
"""

_TOKEN = re.compile(r"\w+", re.UNICODE)
_SCRIPT_BOUNDARY = re.compile(r"(?<=[A-Za-z0-9])(?=[\u4e00-\u9fff])|(?<=[\u4e00-\u9fff])(?=[A-Za-z0-9])")
_STOPWORDS = frozenset(
    """
    a an the of to and or not near in on for is are was were be been being
    this that these those what why how will do does did with from about it
    as by at into over after before than then so if can could should would
    """.split()
)
_CORPUS_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
_PASSAGE_KEYS = (
    "passage_id",
    "corpus_id",
    "source_type",
    "filename",
    "page_number",
    "section_index",
    "heading",
    "chunk_index",
    "char_start",
    "char_end",
    "text",
    "text_origin",
)
TEXT_ORIGINS = ("extract", "ocr")


@dataclass(frozen=True)
class Passage:
    passage_id: str
    corpus_id: str
    source_type: str
    filename: str
    page_number: int | None
    section_index: int
    heading: str | None
    chunk_index: int
    char_start: int
    char_end: int
    text: str
    text_origin: str = "extract"

    def to_dict(self) -> dict:
        return {key: getattr(self, key) for key in _PASSAGE_KEYS}


class CorpusDB:
    """Passages are the source of truth. ``passages_fts`` is the search index."""

    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(self.path, isolation_level="DEFERRED")
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA busy_timeout = 5000")
        self.conn.executescript(_SCHEMA)
        self._migrate()
        self._tx = False

    def _migrate(self) -> None:
        columns = {row[1] for row in self.conn.execute("PRAGMA table_info(passages)")}
        if "text_origin" not in columns:
            self.conn.execute(
                "ALTER TABLE passages ADD COLUMN text_origin TEXT NOT NULL DEFAULT 'extract'"
            )
            self.conn.commit()

    def close(self) -> None:
        self.conn.close()

    def __enter__(self) -> "CorpusDB":
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.close()

    @contextmanager
    def transaction(self) -> Iterator["CorpusDB"]:
        if self._tx:
            yield self
            return
        self._tx = True
        try:
            yield self
            self.conn.commit()
        except Exception:
            self.conn.rollback()
            raise
        finally:
            self._tx = False

    def replace_document(self, corpus_id: str, filename: str, passages: list[Passage]) -> int:
        """Replace every passage from one file. An empty list deletes that file."""
        corpus_id = check_corpus_id(corpus_id)
        filename = check_filename(filename)
        for passage in passages:
            if passage.corpus_id != corpus_id or passage.filename != filename:
                raise ValueError(
                    f"{passage.passage_id} does not belong to {corpus_id}/{filename}"
                )
        with self.transaction():
            self.conn.execute(
                "DELETE FROM passages WHERE corpus_id = ? AND filename = ?",
                (corpus_id, filename),
            )
            for passage in passages:
                self._insert(passage)
        return len(passages)

    def replace_page(
        self,
        corpus_id: str,
        filename: str,
        page_number: int,
        passages: list[Passage],
    ) -> int:
        """Replace every chunk from one PDF page. Other pages of the file stay."""
        corpus_id = check_corpus_id(corpus_id)
        filename = check_filename(filename)
        if page_number < 1:
            raise ValueError("page_number must be a positive integer")
        for passage in passages:
            if (
                passage.corpus_id != corpus_id
                or passage.filename != filename
                or passage.page_number != page_number
            ):
                raise ValueError(
                    f"{passage.passage_id} does not belong to {corpus_id}/{filename} p.{page_number}"
                )
        with self.transaction():
            self.conn.execute(
                """
                DELETE FROM passages
                WHERE corpus_id = ? AND filename = ? AND page_number = ?
                """,
                (corpus_id, filename, page_number),
            )
            for passage in passages:
                self._insert(passage)
        return len(passages)

    def search(
        self,
        question: str,
        *,
        k: int = 5,
        corpus_id: str | None = None,
        source_type: str | None = None,
    ) -> list[dict]:
        """Return up to ``k`` passages. ``score`` is higher for a closer match."""
        if k < 1:
            raise ValueError("k must be >= 1")
        if corpus_id is not None:
            corpus_id = check_corpus_id(corpus_id)
        if source_type is not None:
            check_source_type(source_type)
        match = build_fts_query(question)
        if match is None:
            return []

        filters = ["passages_fts MATCH ?"]
        params: list = [match]
        if corpus_id is not None:
            filters.append("p.corpus_id = ?")
            params.append(corpus_id)
        if source_type is not None:
            filters.append("p.source_type = ?")
            params.append(source_type)
        params.append(k)
        sql = f"""
            SELECT
                p.passage_id, p.corpus_id, p.source_type, p.filename,
                p.page_number, p.section_index, p.heading, p.chunk_index,
                p.char_start, p.char_end, p.text, p.text_origin,
                -bm25(passages_fts) AS score,
                snippet(passages_fts, 2, '[', ']', '…', 12) AS snippet
            FROM passages_fts
            JOIN passages AS p ON p.rowid = passages_fts.rowid
            WHERE {" AND ".join(filters)}
            ORDER BY bm25(passages_fts)
            LIMIT ?
        """
        try:
            rows = self.conn.execute(sql, params).fetchall()
        except sqlite3.OperationalError as exc:
            raise ValueError(f"search failed: {exc}") from exc
        return [_row_dict(row) for row in rows]

    def export_jsonl(self, path: str | Path, *, corpus_id: str | None = None) -> int:
        destination = Path(path)
        destination.parent.mkdir(parents=True, exist_ok=True)
        rows = self.iter_passages(corpus_id=corpus_id)
        count = 0
        with destination.open("w", encoding="utf-8") as handle:
            for row in rows:
                handle.write(json.dumps(row, ensure_ascii=False) + "\n")
                count += 1
        return count

    def import_jsonl(self, path: str | Path) -> int:
        """Replace each corpus present in the file, then insert its passages."""
        source = Path(path)
        passages: list[Passage] = []
        with source.open(encoding="utf-8") as handle:
            for line_number, line in enumerate(handle, start=1):
                if not line.strip():
                    continue
                try:
                    payload = json.loads(line)
                except json.JSONDecodeError as exc:
                    raise ValueError(f"{source}:{line_number}: {exc}") from exc
                passages.append(passage_from_dict(payload))
        ids = [passage.passage_id for passage in passages]
        if len(ids) != len(set(ids)):
            raise ValueError(f"{source}: duplicate passage_id")
        corpora = sorted({passage.corpus_id for passage in passages})
        with self.transaction():
            for corpus_id in corpora:
                self.conn.execute("DELETE FROM passages WHERE corpus_id = ?", (corpus_id,))
            for passage in passages:
                self._insert(passage)
        if passages:
            self.optimize()
        return len(passages)

    def iter_passages(self, *, corpus_id: str | None = None) -> list[dict]:
        if corpus_id is not None:
            corpus_id = check_corpus_id(corpus_id)
        rows = self.conn.execute(
            """
            SELECT passage_id, corpus_id, source_type, filename, page_number,
                   section_index, heading, chunk_index, char_start, char_end, text,
                   text_origin
            FROM passages
            WHERE (? IS NULL OR corpus_id = ?)
            ORDER BY corpus_id, filename, section_index, chunk_index
            """,
            (corpus_id, corpus_id),
        ).fetchall()
        return [{key: row[key] for key in _PASSAGE_KEYS} for row in rows]

    def stats(self, *, corpus_id: str | None = None) -> list[dict]:
        if corpus_id is not None:
            corpus_id = check_corpus_id(corpus_id)
        rows = self.conn.execute(
            """
            SELECT corpus_id, source_type,
                   COUNT(*) AS passages,
                   COUNT(DISTINCT filename) AS files
            FROM passages
            WHERE (? IS NULL OR corpus_id = ?)
            GROUP BY corpus_id, source_type
            ORDER BY corpus_id, source_type
            """,
            (corpus_id, corpus_id),
        ).fetchall()
        return [
            {
                "corpus_id": row["corpus_id"],
                "source_type": row["source_type"],
                "passages": row["passages"],
                "files": row["files"],
            }
            for row in rows
        ]

    def count_passages(self) -> int:
        return self.conn.execute("SELECT COUNT(*) FROM passages").fetchone()[0]

    def count_index_rows(self) -> int:
        return self.conn.execute("SELECT COUNT(*) FROM passages_fts").fetchone()[0]

    def optimize(self) -> None:
        self.conn.execute("INSERT INTO passages_fts(passages_fts) VALUES('optimize')")
        self.conn.commit()

    def rebuild_index(self) -> None:
        self.conn.execute("INSERT INTO passages_fts(passages_fts) VALUES('rebuild')")
        self.conn.commit()

    def _insert(self, passage: Passage) -> None:
        check_passage(passage)
        self.conn.execute(
            """
            INSERT INTO passages (
                passage_id, corpus_id, source_type, filename, page_number,
                section_index, heading, chunk_index, char_start, char_end, text,
                text_origin
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                passage.passage_id,
                passage.corpus_id,
                passage.source_type,
                passage.filename,
                passage.page_number,
                passage.section_index,
                passage.heading,
                passage.chunk_index,
                passage.char_start,
                passage.char_end,
                passage.text,
                passage.text_origin,
            ),
        )


def build_fts_query(question: str) -> str | None:
    """Turn a student question into an FTS5 OR query, or None if nothing remains."""
    separated = _SCRIPT_BOUNDARY.sub(" ", question)
    tokens = _TOKEN.findall(separated.lower())
    # Stopwords alone would match almost every passage, so they are dropped.
    content = [token for token in tokens if len(token) >= 2 and token not in _STOPWORDS]
    if not content:
        return None
    unique: list[str] = []
    seen: set[str] = set()
    for token in content:
        if token not in seen:
            seen.add(token)
            unique.append(token)
        if len(unique) == 32:
            break
    return " OR ".join(f'"{token}"' for token in unique)


def check_corpus_id(corpus_id: str) -> str:
    if not isinstance(corpus_id, str) or _CORPUS_ID.fullmatch(corpus_id) is None:
        raise ValueError(
            "corpus id must be 1-64 characters of letters, digits, '.', '_' or '-'"
        )
    return corpus_id


def check_source_type(source_type: str) -> str:
    if source_type not in SOURCE_TYPES:
        raise ValueError(f"source_type must be one of {', '.join(SOURCE_TYPES)}")
    return source_type


def check_filename(filename: str) -> str:
    if not isinstance(filename, str) or not filename or filename.strip() != filename:
        raise ValueError("filename must be a non-empty relative path")
    filename = filename.replace("\\", "/")
    parts = filename.split("/")
    if filename.startswith("/") or ".." in parts or any(part == "" for part in parts):
        raise ValueError(f"filename must be a relative path: {filename}")
    return filename


def check_passage(passage: Passage) -> None:
    check_corpus_id(passage.corpus_id)
    check_source_type(passage.source_type)
    check_filename(passage.filename)
    if not passage.passage_id or not isinstance(passage.passage_id, str):
        raise ValueError("passage_id is required")
    if passage.page_number is not None and (
        not isinstance(passage.page_number, int) or passage.page_number < 1
    ):
        raise ValueError("page_number must be empty or a positive integer")
    if not isinstance(passage.section_index, int) or passage.section_index < 0:
        raise ValueError("section_index must be >= 0")
    if not isinstance(passage.chunk_index, int) or passage.chunk_index < 0:
        raise ValueError("chunk_index must be >= 0")
    if passage.char_start < 0 or passage.char_end < passage.char_start:
        raise ValueError("invalid character offsets")
    if not isinstance(passage.text, str) or not passage.text.strip():
        raise ValueError("passage text is empty")
    if passage.text_origin not in TEXT_ORIGINS:
        raise ValueError(f"text_origin must be one of {', '.join(TEXT_ORIGINS)}")


def passage_from_dict(payload: dict) -> Passage:
    required = [key for key in _PASSAGE_KEYS if key != "text_origin"]
    missing = [key for key in required if key not in payload]
    if missing:
        raise ValueError(f"passage is missing {', '.join(missing)}")
    heading = payload["heading"]
    page_number = payload["page_number"]
    return Passage(
        passage_id=payload["passage_id"],
        corpus_id=payload["corpus_id"],
        source_type=payload["source_type"],
        filename=check_filename(payload["filename"]),
        page_number=page_number,
        section_index=payload["section_index"],
        heading=heading if heading else None,
        chunk_index=payload["chunk_index"],
        char_start=payload["char_start"],
        char_end=payload["char_end"],
        text=payload["text"],
        text_origin=payload.get("text_origin") or "extract",
    )


def _row_dict(row: sqlite3.Row) -> dict:
    payload = {key: row[key] for key in row.keys()}
    if payload.get("heading") == "":
        payload["heading"] = None
    return payload
