from corpus.db import CorpusDB, Passage
from corpus.ocr import image_is_content, page_needs_ocr, sample_candidates, substantive_text
from corpus.ocr import OcrCandidate


def test_footer_and_slide_number_are_not_substantive():
    text = "103\n103\n103\nY. Zhao\n"
    assert substantive_text(text) == ""
    assert page_needs_ocr(text, [(1260, 709)], has_form=False)
    assert not page_needs_ocr(text, [(9, 1044), (664, 59)], has_form=False)
    assert page_needs_ocr(text, [(252, 161)], has_form=True)


def test_real_slide_text_is_left_alone():
    text = "Decision trees stop when leaves are pure.\n" + "Y. Zhao\n"
    assert not page_needs_ocr(text, [(1600, 900)], has_form=False)
    assert image_is_content(1260, 709)
    assert not image_is_content(1749, 20)


def test_sample_candidates_rotates_across_files():
    candidates = [
        OcrCandidate("csci566", "slides/a.pdf", page, 0, "")
        for page in (1, 2, 3)
    ] + [
        OcrCandidate("csci566", "slides/b.pdf", page, 0, "")
        for page in (4, 5)
    ]
    chosen = sample_candidates(candidates, 3)
    assert [item.filename for item in chosen] == [
        "slides/a.pdf",
        "slides/b.pdf",
        "slides/a.pdf",
    ]


def test_replace_page_keeps_other_pages_and_marks_ocr(tmp_path):
    db = CorpusDB(tmp_path / "corpus.db")
    db.replace_document(
        "csci566",
        "slides/week.pdf",
        [
            Passage(
                passage_id="csci566::slides/week.pdf::p4::s3::c0",
                corpus_id="csci566",
                source_type="slide",
                filename="slides/week.pdf",
                page_number=4,
                section_index=3,
                heading=None,
                chunk_index=0,
                char_start=0,
                char_end=8,
                text="4\nY. Zhao",
            ),
            Passage(
                passage_id="csci566::slides/week.pdf::p5::s4::c0",
                corpus_id="csci566",
                source_type="slide",
                filename="slides/week.pdf",
                page_number=5,
                section_index=4,
                heading="Perceptron",
                chunk_index=0,
                char_start=0,
                char_end=24,
                text="A perceptron draws a line.",
            ),
        ],
    )
    db.replace_page(
        "csci566",
        "slides/week.pdf",
        4,
        [
            Passage(
                passage_id="csci566::slides/week.pdf::p4::s3::c0",
                corpus_id="csci566",
                source_type="slide",
                filename="slides/week.pdf",
                page_number=4,
                section_index=3,
                heading="Office hours",
                chunk_index=0,
                char_start=0,
                char_end=28,
                text="Office hours are after class.",
                text_origin="ocr",
            )
        ],
    )
    assert db.search("Y. Zhao") == []
    hit = db.search("office hours")[0]
    assert hit["page_number"] == 4
    assert hit["text_origin"] == "ocr"
    assert db.search("perceptron")[0]["page_number"] == 5
    assert db.count_passages() == db.count_index_rows() == 2
    db.close()
