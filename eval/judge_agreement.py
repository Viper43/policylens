"""How often does the AI judge agree with you?

First open eval/hand_check.csv and fill in the your_mark column with
correct, partly_correct or wrong. Then run:  python eval/judge_agreement.py
"""
import csv
import json

from common import RESULTS, save_report, score
from judge_answers import HAND_CHECK, VERDICTS


def main() -> None:
    if not HAND_CHECK.exists():
        raise SystemExit("Run eval/judge_answers.py first. It creates eval/hand_check.csv.")
    with HAND_CHECK.open(encoding="utf-8-sig", newline="") as file:
        marks = {r["id"]: r["your_mark"].strip().lower().replace(" ", "_") for r in csv.DictReader(file)}
    marks = {i: m for i, m in marks.items() if m}
    if not marks:
        raise SystemExit("No marks yet. Fill in the your_mark column of eval/hand_check.csv first.")
    unknown = {m for m in marks.values() if m not in VERDICTS}
    if unknown:
        raise SystemExit(f"Please use only {', '.join(VERDICTS)}. Found: {', '.join(sorted(unknown))}")

    saved = json.loads((RESULTS / "answers.json").read_text(encoding="utf-8"))
    ai = {r["id"]: r["verdict"] for r in saved["rows"] if "verdict" in r}
    missing = sorted(set(marks) - set(ai))
    if missing:
        raise SystemExit(f"These answers are not in the latest results: {', '.join(missing)}")

    same = sum(marks[i] == ai[i]["verdict"] for i in marks)
    lines = [f"You and the AI judge agreed on {score(same, len(marks))} answers."]
    lines += [f"- {i}: you said {marks[i]}, the AI said {ai[i]['verdict']} ({ai[i]['reason']})"
              for i in marks if marks[i] != ai[i]["verdict"]]
    save_report("judge_agreement", "Can the AI judge be trusted?", "\n".join(lines),
                {i: {"you": marks[i], "ai": ai[i]["verdict"]} for i in marks})


if __name__ == "__main__":
    main()
