from corpus.chunking import chunk_text, normalize_text


def test_empty_text_has_no_chunks():
    assert chunk_text("  \n\t") == []


def test_short_text_stays_one_chunk():
    chunks = chunk_text("Decision trees stop when leaves are pure.")
    assert len(chunks) == 1
    assert chunks[0].char_start == 0
    assert chunks[0].text == "Decision trees stop when leaves are pure."


def test_long_text_overlaps_and_stays_within_bounds():
    paragraph = ("Alpha. " * 40).strip()
    text = paragraph + "\n\n" + ("Beta. " * 40).strip()
    chunks = chunk_text(text, max_chars=500, overlap=50)
    normalized = normalize_text(text)

    assert len(chunks) >= 2
    assert all(len(chunk.text) <= 500 for chunk in chunks)
    assert "Beta." not in chunks[0].text
    assert any("Beta." in chunk.text for chunk in chunks)
    assert chunks[-1].char_end == len(normalized)
    for chunk in chunks:
        assert normalized[chunk.char_start : chunk.char_end] == chunk.text
    for earlier, later in zip(chunks, chunks[1:]):
        assert later.char_start > earlier.char_start
        assert later.char_start < earlier.char_end


def test_text_without_spaces_still_finishes():
    text = "A" * 2500
    chunks = chunk_text(text, max_chars=400, overlap=40)
    assert chunks[-1].char_end == 2500
    assert all(len(chunk.text) <= 400 for chunk in chunks)


def test_overlap_must_be_smaller_than_the_window():
    try:
        chunk_text("hello", max_chars=100, overlap=100)
    except ValueError as exc:
        assert "overlap" in str(exc)
    else:
        raise AssertionError("expected ValueError")
