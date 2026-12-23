"""Read PDFs and remember which page every piece of text came from."""
import re
from bisect import bisect_right
from dataclasses import dataclass
from pathlib import Path

from pypdf import PdfReader

MIN_CHARS_PER_PAGE = 40


class ScannedPDFError(ValueError):
    """The PDF holds pictures of pages, not text, so there is nothing to search."""


@dataclass(frozen=True)
class Document:
    name: str                    # file name, e.g. 04_Claims_Manual.pdf
    text: str                    # text of all pages joined together
    page_starts: tuple[int, ...] # where each page begins inside text

    def page_at(self, position: int) -> int:
        """Page number (starting at 1) for a position in the text."""
        return bisect_right(self.page_starts, position)


def clean(text: str) -> str:
    """Tidy spaces but keep line breaks, because headings are found line by line."""
    lines = (re.sub(r"[ \t\u00a0]+", " ", line).strip() for line in text.splitlines())
    return "\n".join(line for line in lines if line)


def load_pdf(path: Path) -> Document:
    return join_pages(path.name, [clean(page.extract_text() or "") for page in PdfReader(path).pages])


def join_pages(name: str, pages: list[str]) -> Document:
    if sum(map(len, pages)) < MIN_CHARS_PER_PAGE * max(len(pages), 1):
        raise ScannedPDFError(f"{name} looks scanned: it has almost no readable text.")
    starts, position = [], 0
    for page in pages:
        starts.append(position)
        position += len(page) + 1  # +1 for the line break that joins pages
    return Document(name, "\n".join(pages), tuple(starts))


def load_folder(folder: Path) -> tuple[list[Document], list[str]]:
    """Load every PDF. Returns the documents and a message for each file that was skipped."""
    documents, skipped = [], []
    for path in sorted(folder.glob("*.pdf")):
        try:
            documents.append(load_pdf(path))
        except ScannedPDFError as error:
            skipped.append(str(error))
    return documents, skipped
