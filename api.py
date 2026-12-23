"""PolicyLens as a web service.

Run from the project folder:  python -m uvicorn api:app --port 8000
Then open http://localhost:8000/docs to try it.
"""
from dataclasses import asdict
from functools import lru_cache

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from policylens.embeddings import embed_questions
from policylens.llm_helper import DailyLimitReached
from policylens.pipeline import PolicyLens

app = FastAPI(title="PolicyLens", description="Answers health insurance questions from documents.")


@lru_cache(maxsize=1)
def lens() -> PolicyLens:
    embed_questions(["ready"])  # load the model once, before the first question
    return PolicyLens()


class Question(BaseModel):
    question: str = Field(min_length=3, max_length=500, examples=["How long does cashless approval take?"])


@app.post("/ask")
def ask(body: Question) -> dict:
    try:
        return asdict(lens().ask(body.question))
    except DailyLimitReached as error:
        raise HTTPException(429, "The free AI limit is used up for now. Try again later.") from error
    except RuntimeError as error:
        raise HTTPException(503, "The AI service is not available right now.") from error


@app.get("/documents")
def documents() -> list[dict]:
    """Each document with the number of sections that can be searched."""
    counts: dict[str, int] = {}
    for chunk in lens().store.chunks:
        counts[chunk.doc] = counts.get(chunk.doc, 0) + 1
    return [{"name": name, "sections": count} for name, count in counts.items()]


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "mode": "demo" if lens().demo else "ai", "sections": len(lens().store.chunks)}
