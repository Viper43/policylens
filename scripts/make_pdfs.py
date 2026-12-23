"""Turn the text in data/sources/*.md into the PDFs in data/.

Run from the project folder:  python scripts/make_pdfs.py
"""
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

DATA = Path(__file__).resolve().parent.parent / "data"

TITLE = ParagraphStyle("title", fontName="Helvetica-Bold", fontSize=18, leading=23, spaceAfter=6)
NOTE = ParagraphStyle("note", fontName="Helvetica-Oblique", fontSize=9.5, leading=13,
                      textColor=HexColor("#444444"), spaceAfter=8)
HEADING = ParagraphStyle("heading", fontName="Helvetica-Bold", fontSize=12, leading=16,
                         spaceBefore=10, spaceAfter=3, keepWithNext=1)
BODY = ParagraphStyle("body", fontName="Helvetica", fontSize=10.5, leading=15, spaceAfter=4)
BULLET = ParagraphStyle("bullet", parent=BODY, leftIndent=12, bulletIndent=2, spaceAfter=2)


def to_flowables(markdown: str) -> list:
    """Convert the small part of Markdown used in data/sources: #, ##, >, - and paragraphs."""
    flowables = []
    for line in markdown.splitlines():
        line = line.strip()
        if not line:
            continue
        if line.startswith("## "):
            flowables.append(Paragraph(escape(line[3:]), HEADING))
        elif line.startswith("# "):
            flowables.append(Paragraph(escape(line[2:]), TITLE))
        elif line.startswith("> "):
            flowables.append(Paragraph(escape(line[2:]), NOTE))
        elif line.startswith("- "):
            flowables.append(Paragraph(escape(line[2:]), BULLET, bulletText="-"))
        else:
            flowables.append(Paragraph(escape(line), BODY))
    flowables.append(Spacer(1, 1))
    return flowables


def make_pdf(source: Path) -> Path:
    text = source.read_text(encoding="utf-8")
    target = DATA / f"{source.stem}.pdf"
    SimpleDocTemplate(
        str(target), pagesize=A4, title=text.splitlines()[0].lstrip("# "),
        author="PolicyLens project", invariant=1,
        leftMargin=20 * mm, rightMargin=20 * mm, topMargin=18 * mm, bottomMargin=18 * mm,
    ).build(to_flowables(text))
    return target


if __name__ == "__main__":
    for md in sorted((DATA / "sources").glob("*.md")):
        print("wrote", make_pdf(md).name)
