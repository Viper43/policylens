"""Save real AI answers for demo mode, so a public copy can run without a key.

Run from the project folder:  python scripts/save_demo_answers.py
"""
import json
import sys
from dataclasses import asdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.stdout.reconfigure(encoding="utf-8")

from policylens.config import DEMO_FILE  # noqa: E402
from policylens.llm_helper import LLM  # noqa: E402
from policylens.pipeline import PolicyLens  # noqa: E402

QUESTIONS = [
    # The four examples on the web page
    "How long can the insurer take to approve a cashless request?",
    "What happens to my cover if I pay the premium late?",
    "Can the insurer refuse my claim because I hid an illness?",
    "Who won the cricket world cup in 2011?",
    # More to try in a demo
    "What is the difference between a top-up and a super top-up?",
    "Is it free to complain to the Insurance Ombudsman?",
    "How much does the sample plan pay for cataract surgery?",
    "How much does a 10 lakh health policy cost for a 35 year old?",
]

if __name__ == "__main__":
    llm = LLM(save_to=ROOT / "eval" / "saved_replies.jsonl")
    llm.require_free_plan()
    lens = PolicyLens(llm=llm, demo=False)
    results = [asdict(lens.ask(q)) for q in QUESTIONS]
    DEMO_FILE.parent.mkdir(exist_ok=True)
    DEMO_FILE.write_text(json.dumps(results, indent=1, ensure_ascii=False), encoding="utf-8", newline="\n")
    for r in results:
        print(f"{r['status']:9} {r['question']}\n          {r['answer']}")
