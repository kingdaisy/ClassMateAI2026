"""OCR screenshot slides whose text lives in an embedded image."""

import json
import logging
import subprocess
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path

from corpus.chunking import chunk_text
from corpus.db import CorpusDB, Passage

MIN_SHORT_SIDE = 200
MIN_LONG_SIDE = 400
MAX_SUBSTANTIVE_CHARS = 40

_SWIFT = Path(__file__).with_name("ocr_pages.swift")
_BINARY = Path(__file__).with_name(".ocr-pages")


@dataclass(frozen=True)
class OcrCandidate:
    corpus_id: str
    filename: str
    page_number: int
    section_index: int
    text: str


@dataclass
class OcrReport:
    candidates: int = 0
    updated: int = 0
    skipped: list[tuple[str, str]] = field(default_factory=list)
    failed: list[tuple[str, str]] = field(default_factory=list)


def substantive_text(text: str) -> str:
    """Drop repeated slide numbers and the lecturer footer."""
    kept: list[str] = []
    for line in text.splitlines():
        stripped = " ".join(line.split())
        if not stripped:
            continue
        letters = "".join(character for character in stripped.lower() if character.isalpha())
        if letters == "yzhao":
            continue
        if stripped.isdigit() and len(stripped) <= 4:
            continue
        kept.append(stripped)
    return " ".join(kept)


def image_is_content(width: int, height: int) -> bool:
    short, long = sorted((width, height))
    return short >= MIN_SHORT_SIDE and long >= MIN_LONG_SIDE


def page_needs_ocr(text: str, images: list[tuple[int, int]], *, has_form: bool) -> bool:
    if len(substantive_text(text)) >= MAX_SUBSTANTIVE_CHARS:
        return False
    if any(image_is_content(width, height) for width, height in images):
        return True
    return has_form


def find_candidates(db: CorpusDB, materials: Path, *, corpus_id: str | None = None) -> list[OcrCandidate]:
    grouped: dict[tuple[str, str, int], list[dict]] = defaultdict(list)
    for row in db.iter_passages(corpus_id=corpus_id):
        if row["source_type"] != "slide" or row["page_number"] is None:
            continue
        if row.get("text_origin") == "ocr":
            continue
        key = (row["corpus_id"], row["filename"], row["page_number"])
        grouped[key].append(row)

    candidates: list[OcrCandidate] = []
    readers: dict[str, object] = {}
    logging.getLogger("pypdf").setLevel(logging.ERROR)
    for (row_corpus, filename, page_number), rows in sorted(grouped.items()):
        pdf_path = materials / filename
        if not pdf_path.is_file():
            continue
        try:
            images, has_form = _page_images(pdf_path, page_number, readers)
        except Exception:
            continue
        text = "\n".join(row["text"] for row in rows)
        if not page_needs_ocr(text, images, has_form=has_form):
            continue
        section_index = min(row["section_index"] for row in rows)
        candidates.append(
            OcrCandidate(row_corpus, filename, page_number, section_index, text)
        )
    return candidates


def sample_candidates(candidates: list[OcrCandidate], limit: int) -> list[OcrCandidate]:
    """Spread a small check across files instead of taking the first file only."""
    if limit <= 0 or limit >= len(candidates):
        return candidates
    by_file: dict[str, list[OcrCandidate]] = defaultdict(list)
    for candidate in candidates:
        by_file[candidate.filename].append(candidate)
    chosen: list[OcrCandidate] = []
    while len(chosen) < limit and any(by_file.values()):
        for filename in list(by_file):
            if len(chosen) >= limit:
                break
            bucket = by_file[filename]
            if not bucket:
                continue
            chosen.append(bucket.pop(0))
    return chosen


def apply_ocr(
    db: CorpusDB,
    materials: Path,
    candidates: list[OcrCandidate],
    *,
    preview_dir: Path | None = None,
) -> OcrReport:
    report = OcrReport(candidates=len(candidates))
    by_file: dict[str, list[OcrCandidate]] = defaultdict(list)
    for candidate in candidates:
        by_file[candidate.filename].append(candidate)
    for filename, pages in by_file.items():
        pdf_path = materials / filename
        recognized: dict[int, dict] = {}
        page_numbers = [page.page_number for page in pages]
        for start in range(0, len(page_numbers), 12):
            recognized.update(
                recognize_pdf(
                    pdf_path,
                    page_numbers[start : start + 12],
                    preview_dir=preview_dir,
                )
            )
        for candidate in pages:
            label = f"{candidate.filename} p.{candidate.page_number}"
            result = recognized.get(candidate.page_number)
            if result is None:
                report.failed.append((label, "no OCR result"))
                continue
            if result.get("error"):
                report.failed.append((label, str(result["error"])))
                continue
            ocr_text = (result.get("text") or "").strip()
            if len(substantive_text(ocr_text)) <= len(substantive_text(candidate.text)):
                report.skipped.append((label, "OCR did not add text"))
                continue
            passages = _passages_from_ocr(candidate, ocr_text)
            db.replace_page(
                candidate.corpus_id,
                candidate.filename,
                candidate.page_number,
                passages,
            )
            report.updated += 1
    if report.updated:
        db.optimize()
    return report


def recognize_pdf(
    pdf_path: Path,
    pages: list[int],
    *,
    preview_dir: Path | None = None,
) -> dict[int, dict]:
    if not pages:
        return {}
    binary = _ensure_binary()
    command = [str(binary)]
    if preview_dir is not None:
        preview_dir.mkdir(parents=True, exist_ok=True)
        command.extend(["--png-dir", str(preview_dir)])
    command.append(str(pdf_path))
    command.extend(str(page) for page in pages)
    completed = subprocess.run(command, check=False, capture_output=True, text=True)
    if completed.returncode != 0:
        detail = completed.stderr.strip() or completed.stdout.strip() or "OCR failed"
        raise RuntimeError(detail)
    results: dict[int, dict] = {}
    for line in completed.stdout.splitlines():
        if not line.strip():
            continue
        payload = json.loads(line)
        results[int(payload["page"])] = payload
    return results


def _passages_from_ocr(candidate: OcrCandidate, ocr_text: str) -> list[Passage]:
    chunks = chunk_text(ocr_text)
    if not chunks:
        raise ValueError("OCR text is empty")
    safe_name = candidate.filename.replace("::", "_")
    heading = _heading(chunks[0].text)
    passages: list[Passage] = []
    for chunk_index, chunk in enumerate(chunks):
        passage_id = (
            f"{candidate.corpus_id}::{safe_name}::p{candidate.page_number}"
            f"::s{candidate.section_index}::c{chunk_index}"
        )
        passages.append(
            Passage(
                passage_id=passage_id,
                corpus_id=candidate.corpus_id,
                source_type="slide",
                filename=candidate.filename,
                page_number=candidate.page_number,
                section_index=candidate.section_index,
                heading=heading,
                chunk_index=chunk_index,
                char_start=chunk.char_start,
                char_end=chunk.char_end,
                text=chunk.text,
                text_origin="ocr",
            )
        )
    return passages


def _heading(text: str) -> str | None:
    first = text.split("\n", 1)[0].strip()
    if not first or len(first) > 120:
        return None
    return first


def _page_images(
    pdf_path: Path,
    page_number: int,
    readers: dict[str, object],
) -> tuple[list[tuple[int, int]], bool]:
    reader = readers.get(str(pdf_path))
    if reader is None:
        from pypdf import PdfReader

        reader = PdfReader(str(pdf_path), strict=False)
        readers[str(pdf_path)] = reader
    page = reader.pages[page_number - 1]  # type: ignore[attr-defined]
    resources = page.get("/Resources")
    if resources is None:
        return [], False
    resources = resources.get_object()
    xobjects = resources.get("/XObject")
    if xobjects is None:
        return [], False
    xobjects = xobjects.get_object()
    images: list[tuple[int, int]] = []
    has_form = False
    for name in xobjects:
        obj = xobjects[name].get_object()
        subtype = str(obj.get("/Subtype"))
        if subtype == "/Form":
            has_form = True
            continue
        if subtype != "/Image":
            continue
        width, height = obj.get("/Width"), obj.get("/Height")
        if width is None or height is None:
            continue
        images.append((int(width), int(height)))
    return images, has_form


def _ensure_binary() -> Path:
    if _BINARY.exists() and _BINARY.stat().st_mtime >= _SWIFT.stat().st_mtime:
        return _BINARY
    subprocess.run(
        ["swiftc", "-O", "-o", str(_BINARY), str(_SWIFT)],
        check=True,
    )
    return _BINARY
