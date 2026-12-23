"""Every setting in one place. Change behaviour here, not inside the other files."""
import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
INDEX_DIR = ROOT / "vector_db"
DEMO_FILE = ROOT / "demo" / "answers.json"

load_dotenv(ROOT / ".env")

# The embedding model is free and runs on this computer.
EMBED_MODEL = "BAAI/bge-small-en-v1.5"
# bge models expect this text in front of a question (but not in front of a document section).
QUERY_PREFIX = "Represent this sentence for searching relevant passages: "

# Sections that are left out of the search index, whichever splitting method is used.
# They were written for an AI or list sources, so they would match questions without answering them.
SKIPPED_SECTIONS = {
    "purpose",
    "purpose and use",
    "ai safety rules",
    "health ai answer protocol",
    "rag-ready workflows",
    "rag test questions",
    "source note",
    "source & governance note",
    "sources",
}


@dataclass(frozen=True)
class Settings:
    """Switches chosen by measurement. See eval/results/ for the numbers behind them."""

    splitter: str = "section"      # section, fixed_500, fixed_1000 or page
    top_k: int = 4                 # sections given to the AI
    min_score: float = 0.60        # below this, the best match is too weak and we refuse
    use_reranker: bool = False     # let the AI reorder the closest sections
    use_rewording: bool = False    # also search with an AI rewording of the question
    rerank_pool: int = 10          # how many sections the reranker looks at


SETTINGS = Settings()


def groq_key() -> str | None:
    return os.getenv("Inkwell_Token") or None


def chat_model() -> str | None:
    return os.getenv("OPEN_AI_MODEL") or None


def demo_mode() -> bool:
    """Demo mode makes no AI calls. It is on when asked for, or when the key or model is missing."""
    return os.getenv("POLICYLENS_DEMO") == "1" or not (groq_key() and chat_model())
