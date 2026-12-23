"""The web service, in demo mode with a small fake index."""
import pytest
from conftest import FakeStore
from fastapi.testclient import TestClient

import api
from policylens.llm_helper import DailyLimitReached
from policylens.pipeline import PolicyLens


@pytest.fixture
def client(fake_vectors, monkeypatch):
    demo = PolicyLens(store=FakeStore([("Cashless rule", 0.9)]), demo=True)
    monkeypatch.setattr(api, "lens", lambda: demo)
    return TestClient(api.app)


def test_health(client):
    assert client.get("/health").json() == {"status": "ok", "mode": "demo", "sections": 1}


def test_documents(client):
    assert client.get("/documents").json() == [{"name": "Doc.pdf", "sections": 1}]


def test_ask_returns_the_section_and_page(client):
    body = client.post("/ask", json={"question": "A question with no saved answer"}).json()
    assert body["status"] == "section_only"
    assert body["sources"][0]["page"] == 3


@pytest.mark.parametrize("question", ["", "a", "x" * 501])
def test_bad_questions_are_rejected(client, question):
    assert client.post("/ask", json={"question": question}).status_code == 422


def test_used_up_limit_gives_a_clear_error(client, monkeypatch):
    class Busy:
        def ask(self, question):
            raise DailyLimitReached("wait")

    monkeypatch.setattr(api, "lens", lambda: Busy())
    response = client.post("/ask", json={"question": "How long?"})
    assert response.status_code == 429
    assert "free AI limit" in response.json()["detail"]
