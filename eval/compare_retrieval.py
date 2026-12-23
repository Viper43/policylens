"""Does letting the AI rerank sections or reword questions help the search?

Each switch is tried alone. It is kept only if it finds more right sections on the tuning half.
The tuning half runs first, because it decides. Replies are saved, so if the free limit runs out
you can run this again later and it carries on.

Run from the project folder:  python eval/compare_retrieval.py
"""
from dataclasses import replace

from common import SAVED_REPLIES, SPLITS, is_right_section, load_questions, locate_evidence, save_report, score

from policylens.config import SETTINGS
from policylens.llm_helper import LLM, DailyLimitReached
from policylens.retriever import Retriever
from policylens.vector_store import open_store

BASE = replace(SETTINGS, use_reranker=False, use_rewording=False)
SETUPS = {
    "Search only": BASE,
    "With reranker": replace(BASE, use_reranker=True),
    "With rewording": replace(BASE, use_rewording=True),
}
# The tuning half of both switches comes first: that is all the decision needs.
STEPS = [("Search only", "tune"), ("Search only", "held_back"),
         ("With reranker", "tune"), ("With rewording", "tune"),
         ("With reranker", "held_back"), ("With rewording", "held_back")]


def main() -> None:
    rows = load_questions(kind="answerable")
    places = locate_evidence(rows)
    store = open_store(BASE.splitter)
    llm = LLM(save_to=SAVED_REPLIES)
    llm.require_free_plan()

    ranks: dict[str, dict[str, int | None]] = {name: {} for name in SETUPS}
    stopped = ""
    for name, split in STEPS:
        retriever = Retriever(store, llm, SETUPS[name])
        found: dict[str, int | None] = {}
        try:
            for row in rows:
                if row["split"] == split:
                    hits = retriever.search(row["question"]).hits
                    found[row["id"]] = next(
                        (i for i, h in enumerate(hits, 1) if is_right_section(h.chunk, places[row["id"]])), None)
        except DailyLimitReached as stop:
            stopped = str(stop)
            print(f"{name}, {split}: stopped after {len(found)} questions. {stop}", flush=True)
            break
        ranks[name] |= found  # only a finished half counts
        print(f"{name}, {split}: done, {llm.calls} new AI calls so far", flush=True)

    def count(name: str, split: str, limit: int) -> tuple[int, int]:
        ids = [r["id"] for r in rows if r["split"] == split]
        return sum(1 for i in ids if ranks[name][i] and ranks[name][i] <= limit), len(ids)

    def measured(name: str, split: str) -> bool:
        return all(r["id"] in ranks[name] for r in rows if r["split"] == split)

    lines = ["| Setup | Right section first (tuning) | In the closest 4 (tuning) "
             "| Right section first (held back) | In the closest 4 (held back) |", "|---|---|---|---|---|"]
    for name in SETUPS:
        cells = [score(*count(name, split, limit)) if measured(name, split) else "not measured yet"
                 for split in SPLITS for limit in (1, BASE.top_k)]
        lines.append(f"| {name} | " + " | ".join(cells) + " |")

    lines += ["", "## Decision, from the tuning half only", ""]
    before = count("Search only", "tune", 1)[0]
    for name in list(SETUPS)[1:]:
        if not measured(name, "tune"):
            lines.append(f"- {name}: not measured yet, so it stays off.")
            continue
        after = count(name, "tune", 1)[0]
        verdict = "keep it on" if after > before else "leave it off"
        lines.append(f"- {name}: {before} before, {after} after, so {verdict}.")
        changed = [r for r in rows if r["id"] in ranks[name] and (ranks["Search only"][r["id"]] == 1) != (ranks[name][r["id"]] == 1)]
        lines += [f"  - {'better' if ranks[name][r['id']] == 1 else 'worse'}: {r['id']} ({r['split']}) "
                  f"\"{r['question']}\"" for r in changed]
    if stopped:
        lines += ["", "The free limit ran out before this was finished. Run it again later to fill the gaps."]
    save_report("retrieval", "Do reranking and rewording help?", "\n".join(lines), ranks)


if __name__ == "__main__":
    try:
        main()
    except DailyLimitReached as stop:
        print(f"Stopped: {stop} Finished replies are saved. Run this again later to carry on.")
