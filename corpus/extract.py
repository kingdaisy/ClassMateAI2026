"""Extract page- or section-level text from course files."""

import re
from dataclasses import dataclass
from pathlib import Path

SUPPORTED_SUFFIXES = {".pdf", ".pptx", ".md", ".markdown", ".txt", ".text"}

_HEADING = re.compile(r"^(#{1,6})\s+(.*?)(?:\s+#+\s*)?$")


class ExtractError(RuntimeError):
    """A supported file could not be read."""


@dataclass(frozen=True)
class PageText:
    section_index: int
    page_number: int | None
    heading: str | None
    text: str


def extract_file(path: Path) -> list[PageText]:
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        return extract_pdf(path)
    if suffix == ".pptx":
        return extract_pptx(path)
    if suffix in {".md", ".markdown", ".txt", ".text"}:
        return extract_text_file(path)
    raise ExtractError(f"{path.name}: unsupported file type {suffix or '(none)'}")


def extract_pdf(path: Path) -> list[PageText]:
    try:
        from pypdf import PdfReader
    except ImportError as exc:
        raise ExtractError(
            "PDF extraction needs pypdf. Install it with: pip install -r corpus/requirements.txt"
        ) from exc

    try:
        reader = PdfReader(str(path), strict=False)
    except Exception as exc:
        raise ExtractError(f"{path.name}: {exc}") from exc

    pages: list[PageText] = []
    for index, page in enumerate(reader.pages):
        try:
            text = page.extract_text() or ""
        except Exception as exc:
            raise ExtractError(f"{path.name}: page {index + 1}: {exc}") from exc
        if not text.strip():
            continue
        pages.append(
            PageText(section_index=index, page_number=index + 1, heading=None, text=text)
        )
    return pages


def extract_pptx(path: Path) -> list[PageText]:
    try:
        from pptx import Presentation
        from pptx.enum.shapes import MSO_SHAPE_TYPE
    except ImportError as exc:
        raise ExtractError(
            "PPTX extraction needs python-pptx. Install it with: pip install -r corpus/requirements.txt"
        ) from exc

    try:
        presentation = Presentation(str(path))
    except Exception as exc:
        raise ExtractError(f"{path.name}: {exc}") from exc

    pages: list[PageText] = []
    for index, slide in enumerate(presentation.slides):
        parts = _shape_texts(slide.shapes, MSO_SHAPE_TYPE.GROUP)
        notes = _slide_notes(slide)
        if notes and notes not in parts:
            parts.append(notes)
        text = "\n\n".join(parts).strip()
        if not text:
            continue
        first_line = text.split("\n", 1)[0].strip()
        heading = first_line if 0 < len(first_line) <= 120 else None
        pages.append(
            PageText(section_index=index, page_number=index + 1, heading=heading, text=text)
        )
    return pages


def extract_text_file(path: Path) -> list[PageText]:
    try:
        raw = path.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ExtractError(f"{path.name}: file is not UTF-8") from exc
    if path.suffix.lower() in {".md", ".markdown"}:
        return split_markdown(raw)
    if not raw.strip():
        return []
    return [PageText(section_index=0, page_number=None, heading=None, text=raw)]


def split_markdown(raw: str) -> list[PageText]:
    """Split Markdown on ATX headings. Page numbers stay empty."""
    lines = raw.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    sections: list[tuple[str | None, str]] = []
    heading: str | None = None
    buffer: list[str] = []
    in_fence = False

    def flush() -> None:
        body = "\n".join(buffer).strip()
        title = heading.strip() if heading else None
        if not body and not title:
            return
        sections.append((title, body or title or ""))

    for line in lines:
        if line.startswith("```"):
            in_fence = not in_fence
            buffer.append(line)
            continue
        match = None if in_fence else _HEADING.match(line)
        if match:
            flush()
            heading = match.group(2).strip()
            buffer = []
            continue
        buffer.append(line)
    flush()

    return [
        PageText(section_index=index, page_number=None, heading=title, text=body)
        for index, (title, body) in enumerate(sections)
    ]


def _shape_texts(shapes, group_type) -> list[str]:
    texts: list[str] = []
    for shape in shapes:
        if shape.shape_type == group_type:
            texts.extend(_shape_texts(shape.shapes, group_type))
            continue
        if not getattr(shape, "has_text_frame", False):
            continue
        text = shape.text_frame.text.strip()
        if text:
            texts.append(text)
    return texts


def _slide_notes(slide) -> str:
    if not slide.has_notes_slide:
        return ""
    text_frame = slide.notes_slide.notes_text_frame
    if text_frame is None:
        return ""
    return text_frame.text.strip()
