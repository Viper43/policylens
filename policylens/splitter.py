"""Cut documents into sections small enough to search.

Four methods are available so they can be compared (see eval/compare_splitting.py):
  section     one piece per heading, which is how people wrote the documents
  fixed_500   500 characters with 100 of overlap
  fixed_1000  1000 characters with 200 of overlap (the first version of this project)
  page        one piece per page
"""
import re
from dataclasses import asdict, dataclass

from langchain_text_splitters import RecursiveCharacterTextSplitter

from .config import SKIPPED_SECTIONS
from .loaders import Document

METHODS = ("section", "fixed_500", "fixed_1000", "page")
MAX_SECTION = 1600   # longer sections are cut, because bge-small reads about 512 tokens
MIN_BODY = 40        # a heading with less text than this below it is only a title

NUMBERED = re.compile(r"^(\d{1,2})\. ([A-Z0-9].{2,90})$")
CAPITALS = re.compile(r"^[A-Z][A-Z &'/\-]{6,}$")
NAMED = re.compile(r"^(Scenario [A-Z]: .+|Sources|Purpose|Purpose and use)$")


@dataclass(frozen=True)
class Chunk:
    id: int
    doc: str
    title: str
    text: str
    start: int
    end: int
    page_start: int
    page_end: int

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass(frozen=True)
class Section:
    title: str
    start: int
    body_start: int
    end: int


def find_sections(text: str) -> list[Section]:
    """Find headings and return the stretch of text that belongs to each one."""
    headings, position, expected = [], 0, 1
    for line in text.split("\n"):
        numbered = NUMBERED.match(line)
        # Numbers must count up, so a sentence that starts with "10. " is not taken for a heading.
        if numbered and int(numbered.group(1)) in (1, expected):
            expected = int(numbered.group(1)) + 1
            headings.append((numbered.group(2), position, position + len(line)))
        elif CAPITALS.match(line) or NAMED.match(line):
            headings.append((line, position, position + len(line)))
        position += len(line) + 1
    ends = [start for _, start, _ in headings[1:]] + [len(text)]
    return [Section(title, start, body, end) for (title, start, body), end in zip(headings, ends)]


def searchable_sections(document: Document) -> list[Section]:
    return [
        s for s in find_sections(document.text)
        if s.title.lower() not in SKIPPED_SECTIONS
        and len(document.text[s.body_start:s.end].strip()) >= MIN_BODY
    ]


def _cut(text: str, size: int, overlap: int) -> list[tuple[int, int]]:
    """Cut text with LangChain's splitter and return (start, end) positions."""
    splitter = RecursiveCharacterTextSplitter(
        separators=["\n\n", "\n", ". ", " ", ""],
        chunk_size=size, chunk_overlap=overlap, add_start_index=True,
    )
    return [
        (piece.metadata["start_index"], piece.metadata["start_index"] + len(piece.page_content))
        for piece in splitter.create_documents([text])
    ]


def _runs(sections: list[Section]) -> list[tuple[int, int]]:
    """Join neighbouring sections, so fixed-size cutting ignores headings but not skipped parts."""
    runs: list[list[int]] = []
    for s in sections:
        if runs and runs[-1][1] == s.start:
            runs[-1][1] = s.end
        else:
            runs.append([s.start, s.end])
    return [(a, b) for a, b in runs]


def _spans(document: Document, sections: list[Section], method: str) -> list[tuple[int, int]]:
    text = document.text
    if method == "section":
        spans = []
        for s in sections:
            if s.end - s.start <= MAX_SECTION:
                spans.append((s.start, s.end))
            else:
                spans += [(s.start + a, s.start + b) for a, b in _cut(text[s.start:s.end], MAX_SECTION, 200)]
        return spans
    if method == "page":
        limits = list(document.page_starts) + [len(text)]
        return [
            (max(a, p), min(b, q))
            for a, b in _runs(sections)
            for p, q in zip(limits, limits[1:])
            if max(a, p) < min(b, q)
        ]
    size, overlap = {"fixed_500": (500, 100), "fixed_1000": (1000, 200)}[method]
    return [(a + x, a + y) for a, b in _runs(sections) for x, y in _cut(text[a:b], size, overlap)]


def split_documents(documents: list[Document], method: str = "section") -> list[Chunk]:
    if method not in METHODS:
        raise ValueError(f"Unknown splitting method {method!r}. Choose one of {METHODS}.")
    chunks: list[Chunk] = []
    for document in documents:
        sections = searchable_sections(document)
        for start, end in _spans(document, sections, method):
            piece = document.text[start:end]
            start += len(piece) - len(piece.lstrip())
            piece = piece.strip()
            if not piece:
                continue
            end = start + len(piece)
            title = next((s.title for s in reversed(sections) if s.start <= start), document.name)
            chunks.append(Chunk(
                len(chunks), document.name, title, piece, start, end,
                document.page_at(start), document.page_at(end - 1),
            ))
    return chunks
