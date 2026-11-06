import os
import subprocess
import sys
from pathlib import Path

from corpus.db import CorpusDB
from corpus.extract import split_markdown
from corpus.ingest import ingest_path

ROOT = Path(__file__).resolve().parents[2]


def write_simple_pdf(path: Path, page_texts: list[str]) -> None:
    font = b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\n"
    kids = " ".join(f"{4 + 2 * index} 0 R" for index in range(len(page_texts)))
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>\n",
        f"<< /Type /Pages /Count {len(page_texts)} /Kids [{kids}] >>\n".encode(),
        font,
    ]
    for index, text in enumerate(page_texts):
        escaped = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
        stream = f"BT /F1 12 Tf 72 720 Td ({escaped}) Tj ET\n".encode("ascii")
        content = f"<< /Length {len(stream)} >>\nstream\n".encode() + stream + b"endstream\n"
        content_number = 5 + 2 * index
        page = (
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            f"/Contents {content_number} 0 R /Resources << /Font << /F1 3 0 R >> >> >>\n"
        ).encode()
        objects.append(page)
        objects.append(content)

    output = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for number, body in enumerate(objects, start=1):
        offsets.append(len(output))
        output += f"{number} 0 obj\n".encode() + body + b"endobj\n"
    xref = len(output)
    output += f"xref\n0 {len(objects) + 1}\n".encode()
    output += b"0000000000 65535 f \n"
    for offset in offsets[1:]:
        output += f"{offset:010d} 00000 n \n".encode()
    output += (
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\n"
        f"startxref\n{xref}\n%%EOF\n"
    ).encode()
    path.write_bytes(output)


def test_markdown_headings_keep_code_fences_intact():
    pages = split_markdown(
        "# Bootstrap\n"
        "Unique examples are about 63 percent.\n\n"
        "```\n# not a heading\n```\n\n"
        "## Decision trees ##\n"
        "Leaves stop when they are pure.\n"
    )
    assert [page.heading for page in pages] == ["Bootstrap", "Decision trees"]
    assert pages[0].page_number is None
    assert "# not a heading" in pages[0].text
    assert "pure" in pages[1].text


def test_ingest_folder_preserves_page_and_replaces_on_rerun(tmp_path):
    materials = tmp_path / "materials"
    slides = materials / "slides"
    notes = materials / "notes"
    syllabus = materials / "syllabus"
    for folder in (slides, notes, syllabus):
        folder.mkdir(parents=True)

    write_simple_pdf(
        slides / "trees.pdf",
        ["This page is a title slide.", "Decision trees stop when leaves are pure."],
    )
    (notes / "bootstrap.md").write_text(
        "# Bootstrap\nA bootstrap sample contains about 63 percent unique examples.\n",
        encoding="utf-8",
    )
    (syllabus / "course.txt").write_text(
        "The midterm date is March 12. Office hours are listed here.\n",
        encoding="utf-8",
    )
    (materials / "readme.docx").write_text("ignore me", encoding="utf-8")
    (notes / "empty.txt").write_text("   \n", encoding="utf-8")

    from pptx import Presentation
    from pptx.util import Inches

    presentation = Presentation()
    slide = presentation.slides.add_slide(presentation.slide_layouts[6])
    box = slide.shapes.add_textbox(Inches(0.5), Inches(0.5), Inches(8), Inches(1))
    box.text_frame.text = "Linear classifiers"
    slide.notes_slide.notes_text_frame.text = "Greedy stopping can fail on XOR."
    presentation.save(slides / "linear.pptx")

    db_path = tmp_path / "corpus.db"
    with CorpusDB(db_path) as db:
        report = ingest_path(db, materials, corpus_id="csci566")
        assert report.ok
        assert report.files_skipped == ["readme.docx"]
        assert report.files_empty == ["notes/empty.txt"]
        assert db.count_passages() == db.count_index_rows()

        tree = db.search("stopping conditions of a decision tree")[0]
        assert tree["filename"] == "slides/trees.pdf"
        assert tree["page_number"] == 2
        assert tree["source_type"] == "slide"

        bootstrap = db.search("why bootstrap samples have unique examples")[0]
        assert bootstrap["filename"] == "notes/bootstrap.md"
        assert bootstrap["page_number"] is None
        assert bootstrap["heading"] == "Bootstrap"
        assert bootstrap["source_type"] == "note"

        xor = db.search("XOR")[0]
        assert xor["filename"] == "slides/linear.pptx"
        assert xor["page_number"] == 1
        assert "XOR" in xor["text"]

        midterm = db.search("midterm date", source_type="syllabus")[0]
        assert midterm["filename"] == "syllabus/course.txt"

    write_simple_pdf(slides / "trees.pdf", ["Bagging averages several trees."])
    with CorpusDB(db_path) as db:
        ingest_path(db, materials, corpus_id="csci566")
        assert db.search("leaves are pure") == []
        rerun = db.search("bagging")[0]
        assert rerun["filename"] == "slides/trees.pdf"
        assert rerun["page_number"] == 1
        assert "Bagging" in rerun["text"]
        assert db.count_passages() == db.count_index_rows()


def test_cli_ingest_search_and_export(tmp_path):
    materials = tmp_path / "notes"
    materials.mkdir()
    (materials / "lecture.md").write_text(
        "# Entropy\nInformation gain picks the split with the largest reduction.\n",
        encoding="utf-8",
    )
    db_path = tmp_path / "corpus.db"
    exported = tmp_path / "passages.jsonl"
    env = os.environ.copy()
    env["PYTHONPATH"] = str(ROOT) + os.pathsep + env.get("PYTHONPATH", "")

    def run(*args):
        completed = subprocess.run(
            [sys.executable, "-m", "corpus", "--db", str(db_path), *args],
            cwd=ROOT,
            env=env,
            text=True,
            capture_output=True,
            check=False,
        )
        return completed

    ingest = run("ingest", "--corpus", "csci566", "--type", "note", str(materials))
    assert ingest.returncode == 0, ingest.stderr
    assert "1 passages" in ingest.stdout

    found = run("search", "information gain")
    assert found.returncode == 0, found.stderr
    assert "lecture.md" in found.stdout
    assert "no page" in found.stdout

    exported_run = run("export", "--out", str(exported))
    assert exported_run.returncode == 0, exported_run.stderr
    assert exported.read_text(encoding="utf-8").count("\n") == 1

    stats = run("stats")
    assert "csci566  note: 1 passages from 1 files" in stats.stdout
