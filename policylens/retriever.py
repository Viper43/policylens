"""Find the sections closest in meaning to a question.

Two optional steps can be switched on in config.py: rewording and reranking.
Both use the AI model, so they cost one extra request per question.
"""
from dataclasses import dataclass

from .config import SETTINGS, Settings
from .embeddings import embed_questions
from .splitter import Chunk
from .vector_store import VectorStore

# Sections are labelled with letters for the AI, because the documents' own headings start with
# numbers and the AI mixed the two up when sections were numbered.
LETTERS = "ABCDEFGHIJKLMNOPQRST"

REWORD_PROMPT = (
    "You help search Indian insurance documents. Rewrite the customer's question as one short, "
    "formal question using the words an insurance document would use. Keep the meaning. "
    "Do not answer it and do not add facts."
)
REWORD_SCHEMA = {
    "type": "object",
    "properties": {"question": {"type": "string"}},
    "required": ["question"],
    "additionalProperties": False,
}
RERANK_PROMPT = (
    "You sort sections of insurance documents by how directly they answer a question. "
    "Return the section letters in order, best first. Include every letter once."
)


def rerank_schema(sections: int) -> dict:
    return {
        "type": "object",
        "properties": {"order": {"type": "array",
                                 "items": {"type": "string", "enum": list(LETTERS[:sections])}}},
        "required": ["order"],
        "additionalProperties": False,
    }


@dataclass(frozen=True)
class Hit:
    chunk: Chunk
    score: float  # cosine similarity: 1 means the same meaning


@dataclass(frozen=True)
class SearchResult:
    hits: list[Hit]
    best_score: float  # closest match to the question as it was asked; used to decide on refusing


class Retriever:
    def __init__(self, store: VectorStore, llm=None, settings: Settings = SETTINGS):
        self.store = store
        self.llm = llm
        self.settings = settings

    def search(self, question: str) -> SearchResult:
        s = self.settings
        use_ai = self.llm is not None
        pool = s.rerank_pool if use_ai and (s.use_reranker or s.use_rewording) else s.top_k

        questions = [question]
        if use_ai and s.use_rewording:
            questions.append(self.reword(question))

        best: dict[int, Hit] = {}
        best_score = 0.0
        for number, vector in enumerate(embed_questions(questions)):
            for chunk, score in self.store.search(vector, pool):
                if number == 0:
                    best_score = max(best_score, score)
                if chunk.id not in best or score > best[chunk.id].score:
                    best[chunk.id] = Hit(chunk, score)
        hits = sorted(best.values(), key=lambda h: h.score, reverse=True)[:pool]

        # A question that is too far from everything will be refused, so don't spend a request on it.
        if use_ai and s.use_reranker and best_score >= s.min_score:
            hits = self.rerank(question, hits)
        return SearchResult(hits[:s.top_k], best_score)

    def reword(self, question: str) -> str:
        reply = self.llm.ask_json(REWORD_PROMPT, question, REWORD_SCHEMA, max_tokens=400)
        return reply["question"].strip() or question

    def rerank(self, question: str, hits: list[Hit]) -> list[Hit]:
        listing = "\n\n".join(f"Section {letter}\n{h.chunk.text[:450]}" for letter, h in zip(LETTERS, hits))
        reply = self.llm.ask_json(
            RERANK_PROMPT, f"Question: {question}\n\nSections:\n{listing}",
            rerank_schema(len(hits)), max_tokens=600)
        order = list(dict.fromkeys(LETTERS.index(letter) for letter in reply["order"]))
        order += [n for n in range(len(hits)) if n not in order]  # keep any it forgot
        return [hits[n] for n in order if n < len(hits)]
