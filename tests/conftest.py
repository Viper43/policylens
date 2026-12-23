"""Shared test helpers. The tests never use the key and never call the AI."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "eval"))

from policylens.splitter import Chunk  # noqa: E402


@pytest.fixture(autouse=True)
def no_key(monkeypatch):
    monkeypatch.delenv("Inkwell_Token", raising=False)
    monkeypatch.delenv("POLICYLENS_DEMO", raising=False)


def make_chunk(number: int, text: str, title: str = "Title") -> Chunk:
    return Chunk(number, "Doc.pdf", title, text, 0, len(text), 3, 3)


class FakeStore:
    """Returns fixed sections with fixed scores."""

    def __init__(self, texts_and_scores):
        self.items = [(make_chunk(i, text), score) for i, (text, score) in enumerate(texts_and_scores)]
        self.chunks = [c for c, _ in self.items]

    def search(self, vector, k):
        return self.items[:k]


class FakeLLM:
    """Gives prepared replies in order and remembers what it was asked."""

    def __init__(self, *replies):
        self.replies = list(replies)
        self.asked = []

    def ask_json(self, system, user, schema, max_tokens=900):
        self.asked.append(user)
        return self.replies.pop(0)


@pytest.fixture
def fake_vectors(monkeypatch):
    monkeypatch.setattr("policylens.retriever.embed_questions", lambda questions: [None] * len(questions))
