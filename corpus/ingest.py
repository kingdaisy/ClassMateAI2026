"""Read course files and write passages into the SQLite corpus."""

from dataclasses import dataclass, field
from pathlib import Path

from corpus.chunking import DEFAULT_MAX_CHARS, DEFAULT_OVERLAP, chunk_text
from corpus.db import CorpusDB, Passage, check_corpus_id, check_source_type
from corpus.extract import SUPPORTED_SUFFIXES, ExtractError, PageText, extract_file

SKIP_DIRECTORIES = {".git", "node_modules", "__pycache__", ".venv", "dist"}
_TYPE_DIRECTORIES = {
    "slide": "slide",
    "slides": "slide",
    "note": "note",
    "notes": "note",
    "syllabus": "syllabus",
    "syllabi": "syllabus",
}


@dataclass
class IngestReport:
    files_ingested: int = 0
    passages: int = 0
    files_empty: list[str] = field(default_factory=list)
    files_failed: list[tuple[str, str]] = field(default_factory=list)
    files_skipped: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.files_failed


def ingest_path(
    db: CorpusDB,
    path: str | Path,
    *,
    corpus_id: str,
    source_type: str | None = None,
    max_chars: int = DEFAULT_MAX_CHARS,
    overlap: int = DEFAULT_OVERLAP,
) -> IngestReport:
    root = Path(path)
    if not root.exists():
        raise FileNotFoundError(path)
    corpus_id = check_corpus_id(corpus_id)
    if source_type is not None:
        source_type = check_source_type(source_type)
    if root.is_file() and source_type is None:
        raise ValueError("--type is required when ingesting a single file")

    supported, skipped = collect_files(root)
    report = IngestReport(files_skipped=skipped)
    changed = False
    for file in supported:
        filename = file.name if root.is_file() else file.relative_to(root).as_posix()
        file_type = source_type or infer_source_type(file, root)
        if file_type is None:
            report.files_failed.append(
                (
                    filename,
                    "pass --type, or put the file in a slides/, notes/, or syllabus/ folder",
                )
            )
            continue
        try:
            pages = extract_file(file)
            passages = pages_to_passages(
                pages,
                corpus_id=corpus_id,
                filename=filename,
                source_type=file_type,
                max_chars=max_chars,
                overlap=overlap,
            )
        except ExtractError as exc:
            report.files_failed.append((filename, str(exc)))
            continue
        db.replace_document(corpus_id, filename, passages)
        changed = True
        if passages:
            report.files_ingested += 1
            report.passages += len(passages)
        else:
            report.files_empty.append(filename)
    if changed:
        db.optimize()
    return report


def pages_to_passages(
    pages: list[PageText],
    *,
    corpus_id: str,
    filename: str,
    source_type: str,
    max_chars: int,
    overlap: int,
) -> list[Passage]:
    passages: list[Passage] = []
    safe_name = filename.replace("::", "_")
    for page in pages:
        chunks = chunk_text(page.text, max_chars=max_chars, overlap=overlap)
        page_label = str(page.page_number) if page.page_number is not None else "na"
        heading = _clean_heading(page.heading)
        for chunk_index, chunk in enumerate(chunks):
            passage_id = (
                f"{corpus_id}::{safe_name}::p{page_label}"
                f"::s{page.section_index}::c{chunk_index}"
            )
            passages.append(
                Passage(
                    passage_id=passage_id,
                    corpus_id=corpus_id,
                    source_type=source_type,
                    filename=filename,
                    page_number=page.page_number,
                    section_index=page.section_index,
                    heading=heading,
                    chunk_index=chunk_index,
                    char_start=chunk.char_start,
                    char_end=chunk.char_end,
                    text=chunk.text,
                )
            )
    return passages


def collect_files(root: Path) -> tuple[list[Path], list[str]]:
    if root.is_file():
        if root.suffix.lower() in SUPPORTED_SUFFIXES:
            return [root], []
        return [], [root.name]
    supported: list[Path] = []
    skipped: list[str] = []
    for file in iter_files(root):
        relative = file.relative_to(root).as_posix()
        if file.suffix.lower() in SUPPORTED_SUFFIXES:
            supported.append(file)
        else:
            skipped.append(relative)
    return supported, skipped


def iter_files(root: Path):
    files: list[Path] = []
    for path in root.rglob("*"):
        if not path.is_file() or path.is_symlink():
            continue
        relative_parts = path.relative_to(root).parts
        if any(part.startswith(".") or part in SKIP_DIRECTORIES for part in relative_parts):
            continue
        files.append(path)
    return sorted(files)


def infer_source_type(path: Path, root: Path) -> str | None:
    if root.is_file():
        return None
    parents = path.relative_to(root).parts[:-1]
    for part in reversed(parents):
        mapped = _TYPE_DIRECTORIES.get(part.lower())
        if mapped is not None:
            return mapped
    return None


def _clean_heading(heading: str | None) -> str | None:
    if heading is None:
        return None
    cleaned = " ".join(heading.split())
    if not cleaned:
        return None
    if len(cleaned) > 300:
        cleaned = cleaned[:300].rstrip()
    return cleaned
