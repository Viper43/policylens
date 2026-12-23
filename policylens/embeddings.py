"""Turn text into lists of numbers, so that similar meanings end up close together."""
from functools import lru_cache

import numpy as np

from .config import EMBED_MODEL, QUERY_PREFIX


@lru_cache(maxsize=1)
def _model():
    from sentence_transformers import SentenceTransformer  # slow to import, so only when needed

    try:
        return SentenceTransformer(EMBED_MODEL, device="cpu", local_files_only=True)
    except OSError:  # first run on this computer: download it once (about 130 MB)
        return SentenceTransformer(EMBED_MODEL, device="cpu")


def _embed(texts: list[str]) -> np.ndarray:
    # Vectors have length 1, so multiplying two of them gives their cosine similarity.
    vectors = _model().encode(texts, normalize_embeddings=True, show_progress_bar=False)
    return np.asarray(vectors, dtype="float32")


def embed_sections(texts: list[str]) -> np.ndarray:
    return _embed(texts)


def embed_questions(questions: list[str]) -> np.ndarray:
    return _embed([QUERY_PREFIX + q for q in questions])
