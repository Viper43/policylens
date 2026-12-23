"""Store section vectors in FAISS and find the closest ones to a question."""
import hashlib
import json
from pathlib import Path

import faiss
import numpy as np

from .config import DATA_DIR, EMBED_MODEL, INDEX_DIR, SETTINGS
from .embeddings import embed_sections
from .loaders import load_folder
from .splitter import Chunk, split_documents


def fingerprint(folder: Path, method: str) -> str:
    """Changes whenever a PDF, the splitting method, the splitter code or the model changes."""
    digest = hashlib.sha256(f"{method}|{EMBED_MODEL}".encode())
    for name in ("config.py", "loaders.py", "splitter.py"):
        code = (Path(__file__).parent / name).read_text(encoding="utf-8")
        if name == "config.py":  # only the skip list matters here, not the other settings
            code = code.split("SKIPPED_SECTIONS = {")[1].split("}")[0]
        digest.update(code.encode())
    for path in sorted(folder.glob("*.pdf")):
        digest.update(path.name.encode() + path.read_bytes())
    return digest.hexdigest()


class VectorStore:
    def __init__(self, index: faiss.Index, chunks: list[Chunk]):
        self.index = index
        self.chunks = chunks

    @classmethod
    def build(cls, chunks: list[Chunk], texts: list[str] | None = None) -> "VectorStore":
        """Index the chunks. Give texts to search by something other than the chunk's own words."""
        vectors = embed_sections(texts or [c.text for c in chunks])
        index = faiss.IndexFlatIP(vectors.shape[1])  # exact search: plenty fast for this size
        index.add(vectors)
        return cls(index, chunks)

    def search(self, vector: np.ndarray, k: int) -> list[tuple[Chunk, float]]:
        scores, ids = self.index.search(vector.reshape(1, -1), min(k, len(self.chunks)))
        return [(self.chunks[i], float(s)) for i, s in zip(ids[0], scores[0])]

    def save(self, folder: Path, mark: str) -> None:
        folder.mkdir(parents=True, exist_ok=True)
        faiss.write_index(self.index, str(folder / "index.faiss"))
        payload = {"fingerprint": mark, "chunks": [c.to_dict() for c in self.chunks]}
        (folder / "chunks.json").write_text(json.dumps(payload, indent=1), encoding="utf-8")

    @classmethod
    def load(cls, folder: Path, mark: str) -> "VectorStore | None":
        """Load a saved index, or return None if it is missing or out of date."""
        index_file, chunk_file = folder / "index.faiss", folder / "chunks.json"
        if not (index_file.exists() and chunk_file.exists()):
            return None
        payload = json.loads(chunk_file.read_text(encoding="utf-8"))
        if payload["fingerprint"] != mark:
            return None
        return cls(faiss.read_index(str(index_file)), [Chunk(**c) for c in payload["chunks"]])


def open_store(method: str = SETTINGS.splitter, data: Path = DATA_DIR, folder: Path = INDEX_DIR) -> VectorStore:
    """Load the index for this method, building it first if the documents have changed."""
    mark = fingerprint(data, method)
    store = VectorStore.load(folder / method, mark)
    if store is None:
        documents, _ = load_folder(data)
        store = VectorStore.build(split_documents(documents, method))
        store.save(folder / method, mark)
    return store
