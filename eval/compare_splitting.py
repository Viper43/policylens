"""Compare four ways of cutting the documents, and suggest the refusal threshold.

Uses no AI calls.  Run from the project folder:  python eval/compare_splitting.py
"""
from common import SPLITS, is_right_section, load_questions, locate_evidence, save_report, score

from policylens.config import SETTINGS
from policylens.embeddings import embed_questions
from policylens.splitter import METHODS
from policylens.vector_store import open_store


def measure(method: str, rows: list[dict], vectors, places: dict) -> dict:
    store = open_store(method)
    out = {"pieces": len(store.chunks),
           "average_length": round(sum(len(c.text) for c in store.chunks) / len(store.chunks)),
           "rows": []}
    for row, vector in zip(rows, vectors):
        hits = store.search(vector, SETTINGS.top_k)
        rank = next((i for i, (c, _) in enumerate(hits, 1) if is_right_section(c, places[row["id"]])), None)
        out["rows"].append({"id": row["id"], "split": row["split"], "kind": row["kind"],
                            "best_score": round(hits[0][1], 4), "rank": rank, "top": hits[0][0].title})
    return out


def count(result: dict, split: str, limit: int) -> tuple[int, int]:
    rows = [r for r in result["rows"] if r["kind"] == "answerable" and r["split"] == split]
    return sum(1 for r in rows if r["rank"] and r["rank"] <= limit), len(rows)


def main() -> None:
    rows = load_questions()
    places = locate_evidence(rows)
    vectors = embed_questions([r["question"] for r in rows])
    results = {m: measure(m, rows, vectors, places) for m in METHODS}

    lines = ["| Method | Pieces | Average length | Right section first (tuning) | In the closest 4 (tuning) "
             "| Right section first (held back) | In the closest 4 (held back) |",
             "|---|---|---|---|---|---|---|"]
    for method, r in results.items():
        cells = [score(*count(r, split, limit)) for split in SPLITS for limit in (1, SETTINGS.top_k)]
        lines.append(f"| {method} | {r['pieces']} | {r['average_length']} characters | " + " | ".join(cells) + " |")

    # Threshold: look at the tuning half only.
    chosen = [r for r in results[SETTINGS.splitter]["rows"] if r["split"] == "tune"]
    by_kind = {k: sorted(r["best_score"] for r in chosen if r["kind"] == k)
               for k in ("answerable", "uncovered", "off_topic")}
    lines += ["", f"## How close is the best match? ({SETTINGS.splitter}, tuning half)", "",
              "| Kind of question | Lowest | Highest |", "|---|---|---|"]
    lines += [f"| {k} | {v[0]:.3f} | {v[-1]:.3f} |" for k, v in by_kind.items()]
    lines += ["", f"The refusal threshold in use is {SETTINGS.min_score}. With it, search alone refuses:", "",
              "| Kind of question | Tuning | Held back |", "|---|---|---|"]
    for kind in by_kind:
        cells = []
        for split in SPLITS:
            group = [r for r in results[SETTINGS.splitter]["rows"] if r["kind"] == kind and r["split"] == split]
            cells.append(score(sum(r["best_score"] < SETTINGS.min_score for r in group), len(group)))
        lines.append(f"| {kind} | {cells[0]} | {cells[1]} |")

    misses = [r for r in results[SETTINGS.splitter]["rows"] if r["kind"] == "answerable" and r["rank"] != 1]
    questions = {r["id"]: r["question"] for r in rows}
    lines += ["", f"## Questions where {SETTINGS.splitter} did not put the right section first", ""]
    lines += [f"- {m['id']} ({m['split']}), right section at {m['rank'] or 'none of the closest 4'}: "
              f"\"{questions[m['id']]}\" found \"{m['top']}\"" for m in misses] or ["None."]
    save_report("splitting", "Comparing ways to split the documents", "\n".join(lines), results)


if __name__ == "__main__":
    main()
