"""Measure the "your policy" feature on the fictional policy in demo/example_policy.pdf.

An answer counts as right when it holds the figure or word it must have and cites the right section.
No AI marks these answers.

Run from the project folder:
  python eval/check_own_policy.py         search only, no key needed
  python eval/check_own_policy.py --ai    also write the answers (about 46 requests)
"""
import json
import re
import sys

from common import ROOT, SAVED_REPLIES, save_report, score

from policylens.llm_helper import LLM, DailyLimitReached
from policylens.own_policy import SCHEDULE_PIECES, SETTINGS_OWN, OwnPolicyLens, UploadedPolicy, read_policy

POLICY = ROOT / "demo" / "example_policy.pdf"
KINDS = {"answerable": "In the policy", "not_in_policy": "About insurance, but not in the policy",
         "off_topic": "Off-topic"}


def holds(text: str, quote: str) -> bool:
    return " ".join(quote.lower().split()) in " ".join(text.lower().split())


def main(with_ai: bool) -> None:
    lines = (ROOT / "eval" / "own_policy_questions.jsonl").read_text(encoding="utf-8").splitlines()
    rows = [json.loads(line) for line in lines]
    policy = UploadedPolicy.build([read_policy(POLICY.name, POLICY.read_bytes())])
    for row in rows:
        if row["quote"] and not any(holds(c.text, row["quote"]) for c in policy.store.chunks):
            raise ValueError(f"{row['id']}: quote is not in the policy")
    llm = LLM(save_to=SAVED_REPLIES) if with_ai else None
    if llm:
        llm.require_free_plan()
    lens = OwnPolicyLens(policy, use_ai=with_ai, llm=llm)

    for row in rows:
        result = lens.ask(row["question"])
        row |= {"status": result.status, "reason": result.reason, "answer": result.answer, "score": result.best_score,
                "found": result.sources[0].title if result.sources else ""}
        row["rank"] = next((s.number for s in result.sources if row["quote"] and holds(s.text, row["quote"])), None)
        cited = any(s.used and holds(s.text, row["quote"]) for s in result.sources)
        words = all(re.search(rf"(?<!\w)(?:{'|'.join(map(re.escape, m.split('|')))})(?!\w)", result.answer, re.I)
                    for m in row["must"])
        row["right"] = row["kind"] == "answerable" and result.status == "answered" and words and cited

    def table(first: str, cells) -> list[str]:
        """One column for the questions used while building this, one for those written afterwards."""
        halves = [[r for r in rows if r["split"] == split] for split in ("tune", "held_back")]
        lines = ["", f"| {first} | Used while building | Held back |", "|---|---|---|"]
        for name, kind, passed in cells:
            groups = [[r for r in half if r["kind"] == kind] for half in halves]
            lines.append(f"| {name} | " + " | ".join(score(sum(map(passed, g)), len(g)) for g in groups) + " |")
        return lines

    out = ["Measured on one fictional policy, so real policies may do worse.", "", "## Search"]
    out += table("What", [
        ("Right section first", "answerable", lambda r: r["rank"] == 1),
        (f"Right section among those used (up to {SETTINGS_OWN.top_k + SCHEDULE_PIECES})", "answerable",
         lambda r: bool(r["rank"]))])
    out += table("Refused by search alone", [
        (label, kind, lambda r: r["score"] < SETTINGS_OWN.min_score) for kind, label in KINDS.items()])
    out += ["", "| Kind of question | Lowest best match | Highest |", "|---|---|---|"]
    out += [f"| {label} | {min(r['score'] for r in rows if r['kind'] == kind)} | "
            f"{max(r['score'] for r in rows if r['kind'] == kind)} |" for kind, label in KINDS.items()]
    if with_ai:
        out += ["", "## Answers written by the AI"]
        out += table("What", [("Right answer, citing the right section", "answerable", lambda r: r["right"])] + [
            (f"Refused: {KINDS[k].lower()}", k, lambda r: r["status"] == "refused") for k in ("not_in_policy", "off_topic")])
        out += ["", "| Question | Result | Answer |", "|---|---|---|"]
        out += [f"| {r['id']} {r['question']} | {'right' if r['right'] else r['reason'] or 'check'} | {r['answer']} |"
                for r in rows]
    out += ["", "## Questions where the right section was not first", ""]
    out += [f"- {r['id']} at {r['rank'] or 'none of the closest'} ({r['score']}): \"{r['question']}\" found \"{r['found']}\""
            for r in rows if r["kind"] == "answerable" and r["rank"] != 1] or ["None."]
    save_report("own_policy", "Reading a customer's own policy", "\n".join(out), {"with_ai": with_ai, "rows": rows})


if __name__ == "__main__":
    try:
        main("--ai" in sys.argv)
    except DailyLimitReached as stop:
        print(f"Stopped: {stop} Finished replies are saved. Run this again later to carry on.")
