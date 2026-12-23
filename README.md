# PolicyLens

Ask a health insurance question in your own words. PolicyLens answers only from its documents, or from your own policy when you upload it. It shows the page it used, and refuses when the answer isn't there.

> General information, not insurance advice. The "Sample Health Plan" in the documents is fictional.

| You ask | PolicyLens says |
|---|---|
| How long can the insurer take to approve a cashless request? | Not later than one hour after receiving it, with page 1 of the Claims Manual |
| How much does a 10 lakh health policy cost for a 35 year old? | It refuses: the documents have related sections, but none answers this |
| Who won the cricket world cup in 2011? | It refuses: nothing in the documents is close |

## How it works

```
question -> search -> close enough? -> AI answer -> source check -> answer with pages
                          |               |              |
                       refuse          refuse         refuse
```

1. **Split:** 9 PDFs (35 pages) are cut at their headings into 183 sections.
2. **Search:** `bge-small-en-v1.5` turns each section and the question into numbers that stand for their meaning. FAISS finds the closest 4 sections.
3. **First check:** if the best match scores below 0.60, it refuses without calling the AI.
4. **Answer:** `gpt-oss-20b` on Groq may use only those 4 sections. It must name a source for every sentence, or say that the sections don't answer the question.
5. **Last check:** ordinary code confirms that every source was really found, and that every figure in the answer is in its source or in the question. If not, it refuses.

## Ask about your own policy

On the web page, open **Ask about your own policy** and add your PDF. If the schedule (with your sum insured) and the policy wording are separate files, add both. To try it without a real policy, use the fictional [`demo/example_policy.pdf`](demo/example_policy.pdf).

- **Your policy and the general guides are never mixed.** You choose which one answers.
- **Locked PDFs** work with their password.
- **The file stays in memory** while the page is open and is not saved.
- **The AI is off until you tick the box.** Then the parts of your policy that fit the question go to Groq, an online AI service. Phone numbers, email addresses and ID numbers are hidden first. **Names, addresses and health details can remain.** Without the tick you see the closest parts of your policy, which is not an answer.

Measured on the fictional policy, without the AI ([full report](eval/results/own_policy.md)):

| What | Questions used while building | Held-back questions |
|---|---|---|
| Right section among those the AI would read (up to 14) | 20 of 20 | 15 of 16 |
| Right section first | 11 of 20 | 11 of 16 |
| Off-topic questions refused | 4 of 4 | 3 of 3 |

**Not measured yet:** the AI's answers about a policy, because the free limit ran out. `python eval/check_own_policy.py --ai` does that. The feature has also not been tried on a real insurer's policy, so check every answer against the page it shows. Scanned policies don't work.

## Results for the general guides

Measured on 24 December 2026 with 90 questions: 60 that the documents answer, 15 about insurance that they don't, and 15 off-topic. Settings were chosen on one half. The scores below are for the other half, which was held back.

| What | Held-back half |
|---|---|
| Right section found first | 20 of 30 (67%) |
| Right section in the closest 4 | 29 of 30 (97%) |
| Written answer correct, marked by AI | 25 of 30 (83%) |
| Written answer wrong, marked by AI | 1 of 30 (3%) |
| Refused although the documents have the answer | 4 of 30 (13%) |
| Off-topic questions refused | 8 of 8 |
| Insurance questions the documents don't cover, refused | 7 of 7 |

Search alone also refuses all 15 off-topic questions across both halves.

**The goal for "right section found first" was 88%, and this version misses it.** The right section is nearly always among the 4 the AI reads, so more answers are correct than that figure suggests.

Splitting by heading was chosen by measuring four methods:

| Method | Right section first, tuning half | Right section first, held-back half |
|---|---|---|
| **By heading (used)** | **24 of 30 (80%)** | **20 of 30 (67%)** |
| 500 characters | 20 of 30 (67%) | 18 of 30 (60%) |
| 1000 characters | 18 of 30 (60%) | 16 of 30 (53%) |
| Whole page | 14 of 30 (47%) | 9 of 30 (30%) |

Full reports, including every miss: [splitting](eval/results/splitting.md) and [written answers](eval/results/answers.md).

Two optional steps, reranking and rewording, are built but switched off. Each stays off unless it finds more right sections on the tuning half. `python eval/compare_retrieval.py` measures them and writes `eval/results/retrieval.md`, which shows what has been measured so far.

### How far to trust these numbers

- **The AI marks are unchecked.** The same model writes and marks the answers, so it may be too kind to itself. [`eval/hand_check.csv`](eval/hand_check.csv) holds 15 answers for a person to mark, and `python eval/judge_agreement.py` then shows how often the two agree.
- **The test is easier than real use.** The same AI assistant wrote seven of the documents and all the questions.
- **It is small.** With 30 questions, one question moves a score by about 3 points.
- **One known wrong answer:** asked whether you can also collect from the driver who hit your car after your insurer has paid, it said yes. The documents say you can't collect the same loss twice. The answer named a real source and had no wrong figures, so the last check could not catch it.

## Run it

You need Python 3.13. The commands are for Windows PowerShell.

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m streamlit run app.py
```

The first run downloads the search model (about 130 MB) and builds the index.

**Without a key** it runs in demo mode: saved AI answers for eight questions, and the closest section for anything else. No AI is called.

**With a key** it answers any question. Copy `.env.example` to `.env` and fill in `Inkwell_Token` with a Groq key. Groq's free plan allowed 100 requests a day for this model when this was built, and each question that passes the first check uses one.

For other programs there is a web service. Start it, then open http://localhost:8000/docs:

```powershell
.venv\Scripts\python -m uvicorn api:app
```

| Address | What it does |
|---|---|
| `POST /ask` | Answers `{"question": "..."}` with the answer, status and sources |
| `GET /documents` | Lists the documents and how many sections each has |
| `GET /health` | Shows whether it is running with AI or in demo mode |

## Test and measure

```powershell
.venv\Scripts\python -m pip install -r requirements-dev.txt
.venv\Scripts\python -m pytest
.venv\Scripts\python eval/compare_splitting.py
.venv\Scripts\python eval/check_own_policy.py
```

These need no key. `eval/judge_answers.py`, `eval/compare_retrieval.py` and `eval/check_own_policy.py --ai` call the AI. They save every reply, so if the free limit runs out you can run them again later and they carry on.

## Put it online

Host it in demo mode, **without a key**. A public page that holds your key lets anyone use up your free limit.

On a public page, an uploaded policy goes to the server that hosts it. For a real policy, run PolicyLens on your own computer.

On Streamlit Community Cloud: push the project to GitHub, create an app from the repository with `app.py` as the main file and Python 3.13, and add no secrets. `requirements.txt` already picks the small CPU version of PyTorch. These steps have not been tried yet, so check that the app fits in the free plan's memory.

## Documents

- Two of the nine PDFs came with the project. Seven were written for it with an AI assistant, using the IRDAI health insurance circular of 29 May 2024 and other public pages. Each of the seven lists its sources at the end. Some facts come from articles about the rules, not from the rules themselves.
- `05_Policy_Terms_and_Conditions.pdf` describes a **fictional** plan, so that there are exact limits and waiting periods to ask about.
- To change one of the seven, edit it in `data/sources/` and run `python scripts/make_pdfs.py`. The index rebuilds itself the next time the app starts.
- Don't put your own policy in `data/`. That folder is public on GitHub, and its splitter only knows headings like `1. Title`. Use the upload on the web page.

## Where things are

| Path | What is there |
|---|---|
| `policylens/` | The app: loading, splitting, search, answers and checks. `config.py` has the settings, and `own_policy.py` handles uploaded policies |
| `app.py`, `api.py` | The web page and the web service |
| `data/` | The PDFs, with the text of the seven in `data/sources/` |
| `eval/` | Test questions, measuring scripts and results |
| `docs/` | [Study guide](docs/STUDY_GUIDE.md) and [talk outline](docs/PRESENTATION.md) |

This version was built with an AI coding assistant.
