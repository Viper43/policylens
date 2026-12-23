"""Shared by all the measuring scripts: loading questions and deciding what counts as a hit."""
import json
import re
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.stdout.reconfigure(encoding="utf-8")  # Windows terminals may not show every character otherwise

from policylens.config import DATA_DIR  # noqa: E402
from policylens.loaders import load_folder  # noqa: E402
from policylens.splitter import Chunk  # noqa: E402

RESULTS = ROOT / "eval" / "results"
SAVED_REPLIES = ROOT / "eval" / "saved_replies.jsonl"
SPLITS = ("tune", "held_back")


def load_questions(split: str | None = None, kind: str | None = None) -> list[dict]:
    lines = (ROOT / "eval" / "questions.jsonl").read_text(encoding="utf-8").splitlines()
    rows = [json.loads(line) for line in lines]
    return [r for r in rows if split in (None, r["split"]) and kind in (None, r["kind"])]


def locate_evidence(rows: list[dict]) -> dict[str, list[tuple[str, int, int]]]:
    """Find where each supporting quote sits in its document, as (document, start, end).

    Positions work for every splitting method, so the methods can be compared fairly.
    """
    texts = {d.name: d.text for d in load_folder(DATA_DIR)[0]}
    places: dict[str, list[tuple[str, int, int]]] = {}
    for row in rows:
        places[row["id"]] = []
        for item in row["evidence"]:
            pattern = r"\s+".join(re.escape(word) for word in item["quote"].split())
            match = re.search(pattern, texts[item["doc"]])
            if not match:
                raise ValueError(f"{row['id']}: quote not found in {item['doc']}: {item['quote']}")
            places[row["id"]].append((item["doc"], *match.span()))
    return places


def is_right_section(chunk: Chunk, places: list[tuple[str, int, int]]) -> bool:
    """A section is right when it holds at least 60% of one of the supporting quotes."""
    for doc, start, end in places:
        overlap = min(chunk.end, end) - max(chunk.start, start)
        if chunk.doc == doc and overlap >= 0.6 * (end - start):
            return True
    return False


def score(count: int, total: int) -> str:
    return f"{count} of {total} ({count / total:.0%})" if total else "no questions"


def save_report(name: str, title: str, body: str, data: dict) -> None:
    RESULTS.mkdir(parents=True, exist_ok=True)
    text = f"# {title}\n\nMeasured on {date.today():%d %B %Y}.\n\n{body.strip()}\n"
    (RESULTS / f"{name}.md").write_text(text, encoding="utf-8", newline="\n")
    (RESULTS / f"{name}.json").write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding="utf-8", newline="\n")
    print(text)
