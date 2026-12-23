# A five minute talk about PolicyLens

An outline, not a script. Say it in your own words, with the app open in demo mode so that nothing depends on the internet. Take the latest numbers from the README.

## 0:00 The problem (40 seconds)

- Insurance documents are long and formal. People ask in everyday words.
- A general chatbot may guess. A wrong answer about cover can cost someone money.
- PolicyLens answers only from its documents, shows the page, and says so when the answer isn't there.

## 0:40 Show it (80 seconds)

1. Choose "How long can the insurer take to approve a cashless request?" Read the answer, then switch on **Show the page**.
2. Choose "Who won the cricket world cup in 2011?" It refuses.
3. Type "How much does a 10 lakh health policy cost for a 35 year old?" This one is about insurance, but the documents don't say, so it refuses too. Point out that this is the harder refusal.

## 2:00 How it works (70 seconds)

- PDFs are cut into sections at their headings, and each section becomes a list of numbers that stands for its meaning.
- The question becomes numbers too, and the closest 4 sections are found.
- The AI may use only those 4 sections, and must name a source for every sentence.
- Ordinary code then checks that every source exists and every figure is really in it.

## 3:10 What I measured (70 seconds)

- 90 questions: 60 with known answers, 30 it should refuse. Half to tune with, half held back.
- Splitting by heading beat fixed sizes and whole pages. Give the numbers.
- Give the held-back score, even though it is lower than the tuning score. Say why it is the honest one.
- Say what reranking and rewording did, and that the rule for keeping them was set before measuring.

## 4:20 What went wrong and what is next (40 seconds)

- The AI cited "section 8" when it had 4 sections. It was copying the document's own heading number. Labelling sections with letters fixed it.
- Limits: a small test, and the same AI wrote the documents and the questions. Next: real policy wordings and questions from real customers.

## Questions you may be asked

- **Why not just give the AI all the documents?** Cost, speed, and you could not show which page was used.
- **How do you know it isn't making things up?** Three refusal checks, and a measured score. It can still be wrong, so every answer shows its page.
- **Why FAISS and not an online database?** 183 sections fit in memory. It is free and exact.
- **Why refuse so often?** A wrong amount costs a customer more than no answer.
- **What did you build yourself?** Be exact: this version was built with an AI coding assistant. Say what you decided, what you checked, and what you changed since.
