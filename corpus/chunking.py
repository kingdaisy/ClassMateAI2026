"""Split one page or section into overlapping passages."""

import re
from dataclasses import dataclass

DEFAULT_MAX_CHARS = 1000
DEFAULT_OVERLAP = 150

_BREAKS = ("\n\n", "\n", ". ", "? ", "! ", "; ")


@dataclass(frozen=True)
class TextChunk:
    text: str
    char_start: int
    char_end: int


def normalize_text(text: str) -> str:
    text = text.replace("\x00", "")
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    lines = [line.rstrip() for line in text.split("\n")]
    text = "\n".join(lines)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def chunk_text(
    text: str,
    *,
    max_chars: int = DEFAULT_MAX_CHARS,
    overlap: int = DEFAULT_OVERLAP,
) -> list[TextChunk]:
    """Return passages in reading order.

    Offsets refer to the normalized text of this page. A page shorter than
    ``max_chars`` stays one passage, which is the usual case for a slide.
    """
    if max_chars < 1:
        raise ValueError("max_chars must be positive")
    if overlap < 0 or overlap >= max_chars:
        raise ValueError("overlap must be >= 0 and < max_chars")

    normalized = normalize_text(text)
    if not normalized:
        return []
    if len(normalized) <= max_chars:
        return [TextChunk(normalized, 0, len(normalized))]

    chunks: list[TextChunk] = []
    start = 0
    length = len(normalized)
    while start < length:
        start = _skip_space(normalized, start)
        if start >= length:
            break
        if length - start <= max_chars:
            chunks.append(TextChunk(normalized[start:], start, length))
            break

        split = _best_split(normalized, start, start + max_chars)
        if split <= start:
            split = min(length, start + max_chars)

        raw_end = split
        while raw_end > start and normalized[raw_end - 1].isspace():
            raw_end -= 1
        if raw_end <= start:
            raw_end = min(length, start + max_chars)
            split = raw_end

        chunks.append(TextChunk(normalized[start:raw_end], start, raw_end))
        if split >= length:
            break

        next_start = _snap_back(normalized, max(start + 1, split - overlap), start + 1)
        if next_start <= start:
            next_start = min(length, max(split, start + 1))
        start = next_start
    return chunks


def _skip_space(text: str, index: int) -> int:
    while index < len(text) and text[index].isspace():
        index += 1
    return index


def _best_split(text: str, start: int, window_end: int) -> int:
    window_end = min(window_end, len(text))
    window = text[start:window_end]
    min_index = max(1, len(window) // 2)
    for separator in _BREAKS:
        found = window.rfind(separator, min_index)
        if found != -1:
            return start + found + len(separator)
    space = window.rfind(" ", min_index)
    if space != -1:
        return start + space + 1
    return window_end


def _snap_back(text: str, pos: int, floor: int) -> int:
    """Move a chunk start back to a word boundary without passing ``floor``."""
    if pos <= floor:
        return floor
    if pos < len(text) and not text[pos - 1].isspace() and not text[pos].isspace():
        boundary = max(text.rfind(" ", floor, pos), text.rfind("\n", floor, pos))
        if boundary != -1:
            return boundary + 1
    return pos
