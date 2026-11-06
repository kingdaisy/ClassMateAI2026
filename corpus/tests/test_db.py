import json

from corpus.db import CorpusDB, Passage, build_fts_query


def _passage(text, *, filename="lecture.pdf", page=3, source_type="slide", heading=None, chunk=0):
    return Passage(
        passage_id=f"csci566::{filename}::p{page}::s0::c{chunk}",
        corpus_id="csci566",
        source_type=source_type,
        filename=filename,
        page_number=page,
        section_index=0,
        heading=heading,
        chunk_index=chunk,
        char_start=0,
        char_end=len(text),
        text=text,
    )


def test_search_returns_filename_page_and_keeps_index_in_sync(tmp_path):
    db = CorpusDB(tmp_path / "corpus.db")
    db.replace_document(
        "csci566",
        "lecture.pdf",
        [_passage("Decision trees stop when leaves are pure.")],
    )
    db.replace_document(
        "csci566",
        "notes.md",
        [
            _passage(
                "Gradient descent updates weights with a learning rate.",
                filename="notes.md",
                page=None,
                source_type="note",
            )
        ],
    )

    hits = db.search("stopping conditions of a decision tree")
    assert hits[0]["filename"] == "lecture.pdf"
    assert hits[0]["page_number"] == 3
    assert hits[0]["score"] > 0
    assert db.count_passages() == db.count_index_rows() == 2

    db.replace_document(
        "csci566",
        "lecture.pdf",
        [_passage("Bootstrap samples contain about 63 percent unique examples.")],
    )
    assert db.search("decision tree") == []
    assert db.search("bootstrap")[0]["text"].startswith("Bootstrap")
    assert db.count_passages() == db.count_index_rows() == 2
    db.close()


def test_heading_is_searchable_and_filters_work(tmp_path):
    db = CorpusDB(tmp_path / "corpus.db")
    db.replace_document(
        "csci566",
        "week2.pptx",
        [
            _passage(
                "About 63 percent of the rows are unique.",
                filename="week2.pptx",
                heading="Bootstrap",
                source_type="slide",
            )
        ],
    )
    db.replace_document(
        "csci566",
        "syllabus.pdf",
        [
            _passage(
                "The midterm covers the topics listed in this document.",
                filename="syllabus.pdf",
                source_type="syllabus",
                page=1,
            )
        ],
    )
    assert db.search("bootstrap")[0]["heading"] == "Bootstrap"
    syllabus = db.search("midterm topics", source_type="syllabus")
    assert len(syllabus) == 1
    assert syllabus[0]["source_type"] == "syllabus"
    assert db.search("bootstrap", source_type="syllabus") == []
    db.close()


def test_rollback_does_not_leave_stale_index_rows(tmp_path):
    db = CorpusDB(tmp_path / "corpus.db")
    try:
        with db.transaction():
            db.replace_document(
                "csci566",
                "lecture.pdf",
                [_passage("Decision trees stop when leaves are pure.")],
            )
            raise RuntimeError("boom")
    except RuntimeError:
        pass
    assert db.search("decision") == []
    assert db.count_passages() == db.count_index_rows() == 0
    db.close()


def test_jsonl_roundtrip_and_rebuild(tmp_path):
    db = CorpusDB(tmp_path / "corpus.db")
    db.replace_document(
        "csci566",
        "notes.md",
        [
            _passage(
                "XOR 异或会挑战贪心停止规则。",
                filename="notes.md",
                page=None,
                source_type="note",
                heading="XOR",
            )
        ],
    )
    exported = tmp_path / "passages.jsonl"
    assert db.export_jsonl(exported) == 1
    payload = json.loads(exported.read_text(encoding="utf-8"))
    assert payload["heading"] == "XOR"
    assert "异或" in payload["text"]

    other = CorpusDB(tmp_path / "other.db")
    assert other.import_jsonl(exported) == 1
    other.rebuild_index()
    found = other.search("xor")[0]
    assert found["filename"] == "notes.md"
    assert "异或" in found["text"]
    assert other.count_passages() == other.count_index_rows() == 1
    db.close()
    other.close()


def test_empty_question_and_punctuation_do_not_match():
    assert build_fts_query("???") is None
    assert build_fts_query("what is the") is None
    query = build_fts_query('what is (XOR)?')
    assert query == '"xor"'
    assert build_fts_query("midterm什么时候考？") == '"midterm" OR "什么时候考"'
