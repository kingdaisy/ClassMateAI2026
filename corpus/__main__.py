"""Command line for the course corpus database.

Run these from the repository root:

    python -m corpus init --db data/corpus.db
    python -m corpus ingest --db data/corpus.db --corpus csci566 materials/
    python -m corpus search --db data/corpus.db "decision tree stopping"
    python -m corpus export --db data/corpus.db --out data/passages.jsonl
"""

import argparse
import sys
from pathlib import Path

from corpus.db import SOURCE_TYPES, CorpusDB
from corpus.ingest import ingest_path

_COMMANDS = ("init", "ingest", "search", "export", "import-jsonl", "stats", "ocr")


def _place_db_after_command(argv: list[str]) -> list[str]:
    """Accept ``--db`` both before and after the subcommand."""
    if "--db" not in argv:
        return argv
    db_at = argv.index("--db")
    if db_at + 1 >= len(argv):
        return argv
    command_at = next((index for index, item in enumerate(argv) if item in _COMMANDS), None)
    if command_at is None or db_at > command_at:
        return argv
    db_flag = argv[db_at : db_at + 2]
    rest = argv[:db_at] + argv[db_at + 2 :]
    command_at = next(index for index, item in enumerate(rest) if item in _COMMANDS)
    return rest[: command_at + 1] + db_flag + rest[command_at + 1 :]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m corpus",
        description="Store course passages in SQLite and search them with FTS5.",
    )
    db_argument = argparse.ArgumentParser(add_help=False)
    db_argument.add_argument(
        "--db",
        default="data/corpus.db",
        help="SQLite database path (default: data/corpus.db)",
    )
    commands = parser.add_subparsers(dest="command", required=True)

    commands.add_parser("init", parents=[db_argument], help="Create an empty corpus database")

    ingest = commands.add_parser(
        "ingest", parents=[db_argument], help="Extract files into the database"
    )
    ingest.add_argument("path", type=Path, help="A file, or a folder of course materials")
    ingest.add_argument("--corpus", required=True, help="Corpus id, for example csci566")
    ingest.add_argument(
        "--type",
        choices=SOURCE_TYPES,
        help="Source type. Required for a single file. "
        "For a folder, inferred from slides/, notes/, or syllabus/.",
    )
    ingest.add_argument("--max-chars", type=int, default=1000)
    ingest.add_argument("--overlap", type=int, default=150)

    search = commands.add_parser("search", parents=[db_argument], help="Search passages")
    search.add_argument("query")
    search.add_argument("--k", type=int, default=5)
    search.add_argument("--corpus")
    search.add_argument("--type", choices=SOURCE_TYPES)

    export = commands.add_parser("export", parents=[db_argument], help="Write passages to JSONL")
    export.add_argument("--out", type=Path, required=True)
    export.add_argument("--corpus")

    import_jsonl = commands.add_parser(
        "import-jsonl", parents=[db_argument], help="Load a JSONL snapshot"
    )
    import_jsonl.add_argument("path", type=Path)

    stats = commands.add_parser("stats", parents=[db_argument], help="Count passages by source type")
    stats.add_argument("--corpus")

    ocr = commands.add_parser(
        "ocr",
        parents=[db_argument],
        help="OCR screenshot slides that have a large image and almost no text",
    )
    ocr.add_argument("--materials", type=Path, default=Path("materials"))
    ocr.add_argument("--corpus")
    ocr.add_argument("--limit", type=int, default=0, help="How many pages to OCR; 0 means all")
    ocr.add_argument("--preview", type=Path, help="Also write rendered page images to this directory")

    if argv is None:
        argv = sys.argv[1:]
    args = parser.parse_args(_place_db_after_command(list(argv)))
    try:
        if args.command == "ingest":
            return _ingest(args)
        if args.command == "search":
            return _search(args)
        if args.command == "export":
            return _export(args)
        if args.command == "import-jsonl":
            return _import_jsonl(args)
        if args.command == "stats":
            return _stats(args)
        if args.command == "ocr":
            return _ocr(args)
        return _init(args)
    except (OSError, ValueError, FileNotFoundError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


def _init(args: argparse.Namespace) -> int:
    with CorpusDB(args.db):
        pass
    print(f"Created {args.db}")
    return 0


def _require_db(path: str) -> CorpusDB | None:
    if not Path(path).exists():
        print(f"error: database not found: {path}", file=sys.stderr)
        print("Create one with: python -m corpus init --db " + path, file=sys.stderr)
        return None
    return CorpusDB(path)


def _ingest(args: argparse.Namespace) -> int:
    with CorpusDB(args.db) as db:
        report = ingest_path(
            db,
            args.path,
            corpus_id=args.corpus,
            source_type=args.type,
            max_chars=args.max_chars,
            overlap=args.overlap,
        )
    print(
        f"Ingested {report.files_ingested} files, {report.passages} passages "
        f"into {args.db} (corpus {args.corpus})."
    )
    for filename in report.files_empty:
        print(f"Empty text, no passages stored: {filename}")
    if report.files_skipped:
        preview = ", ".join(report.files_skipped[:8])
        extra = len(report.files_skipped) - 8
        suffix = f" (+{extra} more)" if extra > 0 else ""
        print(f"Skipped {len(report.files_skipped)} unsupported files: {preview}{suffix}")
    for filename, reason in report.files_failed:
        print(f"Failed {filename}: {reason}", file=sys.stderr)
    return 0 if report.ok else 1


def _search(args: argparse.Namespace) -> int:
    db = _require_db(args.db)
    if db is None:
        return 1
    with db:
        hits = db.search(args.query, k=args.k, corpus_id=args.corpus, source_type=args.type)
    if not hits:
        print("No passages matched.")
        return 0
    for index, hit in enumerate(hits, start=1):
        page = f"p.{hit['page_number']}" if hit["page_number"] else "no page"
        heading = f"  {hit['heading']}" if hit["heading"] else ""
        print(
            f"{index}. score={hit['score']:.3f}  {hit['source_type']}  "
            f"{hit['filename']}  {page}{heading}"
        )
        snippet = (hit.get("snippet") or hit["text"]).replace("\n", " ")
        print(f"   {snippet}")
        print(f"   id={hit['passage_id']}")
    return 0


def _export(args: argparse.Namespace) -> int:
    db = _require_db(args.db)
    if db is None:
        return 1
    with db:
        count = db.export_jsonl(args.out, corpus_id=args.corpus)
    print(f"Wrote {count} passages to {args.out}")
    return 0


def _import_jsonl(args: argparse.Namespace) -> int:
    with CorpusDB(args.db) as db:
        count = db.import_jsonl(args.path)
    print(f"Imported {count} passages into {args.db}")
    return 0


def _ocr(args: argparse.Namespace) -> int:
    from corpus.ocr import apply_ocr, find_candidates, sample_candidates

    db = _require_db(args.db)
    if db is None:
        return 1
    with db:
        candidates = sample_candidates(
            find_candidates(db, args.materials, corpus_id=args.corpus),
            args.limit,
        )
        if not candidates:
            print("No screenshot slides need OCR.")
            return 0
        print(f"OCR {len(candidates)} slides.")
        report = apply_ocr(db, args.materials, candidates, preview_dir=args.preview)
    print(f"Updated {report.updated} pages.")
    for label, reason in report.skipped:
        print(f"Skipped {label}: {reason}")
    for label, reason in report.failed:
        print(f"Failed {label}: {reason}", file=sys.stderr)
    return 0 if not report.failed else 1


def _stats(args: argparse.Namespace) -> int:
    db = _require_db(args.db)
    if db is None:
        return 1
    with db:
        rows = db.stats(corpus_id=args.corpus)
    if not rows:
        print("No passages.")
        return 0
    for row in rows:
        print(
            f"{row['corpus_id']}  {row['source_type']}: "
            f"{row['passages']} passages from {row['files']} files"
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
