"""Reading PDFs, page numbers and splitting."""
import pytest
from common import load_questions, locate_evidence
from reportlab.pdfgen.canvas import Canvas

from policylens.config import DATA_DIR
from policylens.loaders import ScannedPDFError, load_folder, load_pdf
from policylens.splitter import METHODS, find_sections, split_documents


@pytest.fixture(scope="module")
def documents():
    return load_folder(DATA_DIR)[0]


def write_pdf(path, pages):
    canvas = Canvas(str(path))
    for lines in pages:
        for number, line in enumerate(lines):
            canvas.drawString(50, 780 - 20 * number, line)
        canvas.showPage()
    canvas.save()
    return path


def test_every_pdf_is_read(documents):
    assert len(documents) == 9
    assert load_folder(DATA_DIR)[1] == []


def test_page_numbers_follow_the_pdf(tmp_path):
    filler = "This line is long enough to count as real text on the page."
    path = write_pdf(tmp_path / "a.pdf", [["1. First", filler], ["2. Second", filler], ["3. Third", filler]])
    chunks = split_documents([load_pdf(path)])
    assert [(c.title, c.page_start) for c in chunks] == [("First", 1), ("Second", 2), ("Third", 3)]


def test_a_section_across_two_pages_keeps_both_page_numbers(tmp_path):
    filler = "This line is long enough to count as real text on the page."
    path = write_pdf(tmp_path / "a.pdf", [["1. First", filler], [filler]])
    chunk = split_documents([load_pdf(path)])[0]
    assert (chunk.page_start, chunk.page_end) == (1, 2)


def test_scanned_pdf_is_reported_not_indexed(tmp_path):
    write_pdf(tmp_path / "scan.pdf", [[], []])
    with pytest.raises(ScannedPDFError):
        load_pdf(tmp_path / "scan.pdf")
    documents, skipped = load_folder(tmp_path)
    assert documents == [] and "scan.pdf" in skipped[0]


def test_numbers_inside_sentences_are_not_headings():
    text = "1. Real heading\nThe limit is\n10. That was the end of a sentence\n2. Next heading\nText"
    assert [s.title for s in find_sections(text)] == ["Real heading", "Next heading"]


@pytest.mark.parametrize("method", METHODS)
def test_pieces_match_the_document_text(documents, method):
    texts = {d.name: d.text for d in documents}
    chunks = split_documents(documents, method)
    assert chunks
    for c in chunks:
        assert texts[c.doc][c.start:c.end] == c.text
        assert c.page_start <= c.page_end


@pytest.mark.parametrize("method", METHODS)
def test_parts_written_for_an_ai_are_left_out(documents, method):
    text = "\n".join(c.text for c in split_documents(documents, method))
    for phrase in ("Expected AI behavior", "Regulatory baseline used", "Never promise approval"):
        assert phrase not in text


def test_unknown_method_is_refused(documents):
    with pytest.raises(ValueError):
        split_documents(documents, "magic")


def test_every_supporting_quote_is_in_the_documents():
    rows = load_questions()
    places = locate_evidence(rows)  # raises if a quote is missing
    assert all(places[r["id"]] for r in rows if r["kind"] == "answerable")
