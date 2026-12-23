"""Write answers for the held-back questions, then have the AI judge them against the known answers.

The same model writes and judges, so it may be too kind to itself. To check it, mark
eval/hand_check.csv yourself and run eval/judge_agreement.py.

Run from the project folder:  python eval/judge_answers.py
"""
import csv
from collections import Counter

from common import ROOT, SAVED_REPLIES, load_questions, save_report, score

from policylens.llm_helper import LLM, DailyLimitReached
from policylens.pipeline import PolicyLens

HAND_CHECK = ROOT / "eval" / "hand_check.csv"
VERDICTS = ("correct", "partly_correct", "wrong")

JUDGE_PROMPT = """You mark answers from an insurance assistant against a known correct answer.
- correct: it gives the main point of the known answer and contradicts nothing in it. Extra true detail is fine, and so is leaving out small details.
- partly_correct: the main point is incomplete or unclear, or a condition that changes the meaning is missing.
- wrong: it contradicts the known answer or does not answer the question.
Judge the meaning, not the wording. Be strict about amounts and time limits. Give the reason in one short sentence."""

JUDGE_SCHEMA = {
    "type": "object",
    "properties": {"reason": {"type": "string"}, "verdict": {"type": "string", "enum": list(VERDICTS)}},
    "required": ["reason", "verdict"],
    "additionalProperties": False,
}


def judge(llm: LLM, question: str, known: str, given: str) -> dict:
    return llm.ask_json(
        JUDGE_PROMPT, f"Question: {question}\n\nKnown answer: {known}\n\nAnswer to mark: {given}", JUDGE_SCHEMA)


def write_hand_check(rows: list[dict]) -> None:
    """15 answers for a person to mark. The AI's verdicts are left out so they don't influence you."""
    if HAND_CHECK.exists():
        return  # never overwrite marks someone has already made
    with HAND_CHECK.open("w", newline="", encoding="utf-8-sig") as file:
        writer = csv.writer(file)
        writer.writerow(["id", "question", "known_answer", "given_answer", "your_mark"])
        writer.writerows([r["id"], r["question"], r["expected"], r["answer"], ""] for r in rows[:15])


def main() -> None:
    llm = LLM(save_to=SAVED_REPLIES)
    llm.require_free_plan()
    lens = PolicyLens(llm=llm, demo=False)

    rows = []
    for question in load_questions(split="held_back"):
        result = lens.ask(question["question"])
        rows.append({**question, "status": result.status, "reason": result.reason,
                     "answer": result.answer, "best_score": result.best_score})
    print(f"Answers done, {llm.calls} new AI calls so far", flush=True)

    answered = [r for r in rows if r["kind"] == "answerable" and r["status"] == "answered"]
    for row in answered:
        row["verdict"] = judge(llm, row["question"], row["expected"], row["answer"])
    print(f"Judging done, {llm.calls} new AI calls so far", flush=True)

    answerable = [r for r in rows if r["kind"] == "answerable"]
    marks = Counter(r["verdict"]["verdict"] for r in answered)
    lines = ["## Questions the documents answer", "", "| Result | Count |", "|---|---|"]
    lines += [f"| {v.replace('_', ' ').capitalize()} | {score(marks[v], len(answerable))} |" for v in VERDICTS]
    lines.append(f"| Refused by mistake | {score(len(answerable) - len(answered), len(answerable))} |")
    lines += ["", "## Questions it should refuse", "", "| Kind | Refused |", "|---|---|"]
    for kind, label in (("uncovered", "Insurance, but not in the documents"), ("off_topic", "Off-topic")):
        group = [r for r in rows if r["kind"] == kind]
        lines.append(f"| {label} | {score(sum(r['status'] == 'refused' for r in group), len(group))} |")

    problems = [r for r in rows if (r["kind"] == "answerable") != (r["status"] == "answered")
                or r.get("verdict", {}).get("verdict", "correct") != "correct"]
    lines += ["", "## Every answer that was not right", ""]
    for r in problems:
        why = r["verdict"]["verdict"] + ": " + r["verdict"]["reason"] if "verdict" in r else r["reason"] or "answered, but should have refused"
        lines.append(f"- {r['id']} \"{r['question']}\": {why}")
    if not problems:
        lines.append("None.")
    lines += ["", "The same AI model wrote and judged these answers. "
              "Until a person has marked eval/hand_check.csv, treat the first table as unchecked."]
    save_report("answers", "Are the written answers right?", "\n".join(lines), {"model": llm.model, "rows": rows})
    write_hand_check(answered)


if __name__ == "__main__":
    try:
        main()
    except DailyLimitReached as stop:
        print(f"Stopped: {stop} Finished replies are saved. Run this again later to carry on.")
