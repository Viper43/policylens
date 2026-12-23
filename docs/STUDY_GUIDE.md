# Study guide

Read this with the code open. Each step says what happens, why it was done that way, and what to try. You understand a step when you can answer its question without looking.

The whole path is in [`policylens/pipeline.py`](../policylens/pipeline.py), in the method `ask`. Start there.

```
question -> search -> close enough? -> AI answer -> source check -> answer with pages
                          |               |              |
                       refuse          refuse         refuse
```

## 1. Reading the PDFs

**Code:** [`loaders.py`](../policylens/loaders.py), `load_pdf`

`pypdf` gives the text of each page. The pages are joined into one long text, and `page_starts` remembers where each page begins. Later, `page_at(position)` turns any place in the text back into a page number.

**Why not store each page separately?** A section can start on one page and end on the next. Joining the pages keeps it whole.

**Scanned PDFs:** these hold pictures of text, so `pypdf` finds almost nothing. The loader reports them and doesn't index them.

**Try:** run `python -c "from policylens.loaders import *; from policylens.config import *; d = load_pdf(DATA_DIR/'04_Claims_Manual.pdf'); print(d.page_starts)"`

**Question:** how does the app know that an answer came from page 3?

## 2. Splitting into sections

**Code:** [`splitter.py`](../policylens/splitter.py), `find_sections` and `split_documents`

Whole documents are too long to search well, so they are cut at their headings, giving 183 sections of about 400 characters. A heading is a line such as `3. How long cashless approval may take`. The numbers must count up, so a sentence that happens to start with "10. " isn't mistaken for a heading.

Some sections are skipped, such as "RAG test questions". They were written for an AI and would match users' questions without answering them. The list is `SKIPPED_SECTIONS` in [`config.py`](../policylens/config.py).

**Why by heading?** It was measured against three other methods and won. See [`eval/results/splitting.md`](../eval/results/splitting.md). Fixed-size pieces often cut a rule in half or mix two subjects. Whole pages mix five or six subjects, so no page is a close match for any one question.

**Question:** why did whole pages do worst?

## 3. Embeddings

**Code:** [`embeddings.py`](../policylens/embeddings.py)

An embedding is a list of 384 numbers that stands for the meaning of a text. Texts with similar meanings get similar numbers, even with different words. That is how "I paid the hospital myself" can find "reimbursement claim".

- The model is `bge-small-en-v1.5`. It is free and runs on your computer.
- bge expects a short instruction in front of questions, but not in front of documents. That is `QUERY_PREFIX`.
- Every vector is scaled to length 1. Multiplying two of them then gives the **cosine similarity**, where 1 means the same direction.

**Question:** what is the difference between this and searching for matching words?

## 4. Vector search with FAISS

**Code:** [`vector_store.py`](../policylens/vector_store.py)

FAISS stores the section vectors and returns the closest ones. `IndexFlatIP` compares the question with every section. That is exact, and instant for 183 sections. Approximate indexes only pay off with far more data.

The index is saved in `vector_db/` with a fingerprint of the PDFs, the splitting code and the model. If any of them changes, the index is rebuilt.

**Question:** what goes wrong if a PDF changes but the index doesn't?

## 5. Close enough?

**Code:** `ask` in [`pipeline.py`](../policylens/pipeline.py), and `min_score` in [`config.py`](../policylens/config.py)

If even the best section scores below 0.60, the app refuses and never calls the AI. This is fast, free and stops off-topic questions.

**Where does 0.60 come from?** On the tuning half of the questions, no off-topic question scored above 0.587 and no answerable one scored below 0.627. 0.60 sits between them. The held-back half was used only to check it.

**What it can't do:** "How much does a policy cost for a 35 year old?" is about insurance, so it scores high, but the answer isn't in the documents. That needs the next check.

**Question:** why isn't one threshold enough?

## 6. The AI answer

**Code:** `ANSWER_PROMPT` and `answer_schema` in [`pipeline.py`](../policylens/pipeline.py), and [`llm_helper.py`](../policylens/llm_helper.py)

The AI gets the question and the 4 closest sections, and may use nothing else. It replies in a fixed format:

- `covered`: do these sections really answer the question? If not, the app refuses.
- `sentences`: each with its text and the sections it came from.

**Two problems found while building this**, both good to talk about:

1. At first the AI wrote sources as `[1]` in its text and often forgot them. Making the source a required field for every sentence fixed that.
2. Then it cited "section 8" when only 4 were given. It was copying the *document's* heading number. Labelling sections A to D, and allowing only those letters in the reply format, fixed that.

`temperature` is 0, which makes replies as repeatable as possible.

**Question:** why is a fixed reply format safer than asking nicely in the prompt?

## 7. The source check

**Code:** `check_answer` and `numbers_in` in [`pipeline.py`](../policylens/pipeline.py)

Ordinary code, not AI, checks every answer:

- It must name at least one source, and only sources that were found.
- Every figure in a sentence must appear in that sentence's own sources, or in the question. "2 lakh", "2,00,000" and "two lakh" count as the same.

If a check fails, the app refuses. A wrong amount or time limit is the most costly mistake in insurance, so refusing is the safer error.

**What it can't do:** it can't tell whether a sentence with correct numbers has the meaning wrong. That is what the judge measures.

**Question:** give an example of a wrong answer that would pass this check.

## 8. Reranking and rewording

**Code:** [`retriever.py`](../policylens/retriever.py)

Two optional steps, each costing one AI request per question:

- **Reranking:** search finds the closest 10 sections, then the AI puts them in order and the first 4 are used.
- **Rewording:** the AI rewrites a casual question in formal words, and both versions are searched.

The rule was set before measuring: a step stays on only if it finds more right sections on the tuning half. The result is in `eval/results/retrieval.md` once `eval/compare_retrieval.py` has finished.

**Question:** why might a clever extra step make search worse?

## 9. Measuring

**Code:** [`eval/`](../eval)

There are 90 questions: 60 the documents answer, 15 about insurance that they don't, and 15 off-topic. Each answerable question stores the exact sentence that supports its answer. A section counts as right when it contains at least 60% of that sentence, so all four splitting methods are judged by the same rule.

**Why two halves?** Settings are chosen on the tuning half. The held-back half shows how the app does on questions that did not influence any setting. If you tune on the questions you report, the score is flattering and means little.

**The AI judge** compares each written answer with the known answer. The same model writes and judges, so it may be kind to itself. That is why you mark 15 answers by hand in `eval/hand_check.csv` and run `eval/judge_agreement.py`.

**Limits to say out loud:** 30 questions per half is small, so one question moves the score by about 3 points. The same AI wrote the documents and the questions, which makes the test easier than real use.

**Question:** what would you do first to make this test more trustworthy?

## 10. Reading a customer's own policy

**Code:** [`own_policy.py`](../policylens/own_policy.py)

It follows the same path as before, but real policies needed five changes:

- **More heading styles.** Policies use `SECTION D`, `C.4`, `4.2.1` and `Code- Excl01`. Text under a heading that isn't recognised is kept, never dropped.
- **Headings travel with the text.** In a long list of exclusions, the second half no longer says "exclusions". Each piece therefore keeps the headings above it, and the AI sees them.
- **Two kinds of search.** Searching by meaning missed "hearing aids" inside a list of 15 items. BM25 searches by exact words, and rare words count more. The two orders are combined by giving points for a high place in each.
- **The schedule is always included.** A table of amounts doesn't read like a sentence, so search often missed the sum insured.
- **Privacy.** The file stays in memory, the AI needs permission, and ID numbers are hidden before anything is sent.

**What the measuring showed:** adding BM25 at first made search worse, because words like "cover" and "claim" are everywhere in a policy. Ignoring those words fixed it. The comparison was made on one set of questions and checked on another.

**Try:** upload `demo/example_policy.pdf` and ask "Are hearing aids paid for?"

**Question:** why must a refusal say "I can't find it", and not "you are not covered"?

## 11. API, web page and demo mode

**Code:** [`api.py`](../api.py) and [`app.py`](../app.py)

Both use the same `PolicyLens` class, so they give the same answers. FastAPI serves other programs. Streamlit serves people, and shows a picture of the PDF page.

Demo mode turns on when there is no key. It makes no AI calls: it shows saved answers for eight questions and the closest section for anything else. That makes it safe to put online.

**Question:** what could go wrong if the public version held your key?
