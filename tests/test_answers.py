"""Refusals, the source check, reranking, rewording, demo mode and Groq's waiting times."""
from dataclasses import replace

import pytest
from conftest import FakeLLM, FakeStore, make_chunk

from policylens.config import SETTINGS
from policylens.llm_helper import seconds
from policylens.pipeline import PolicyLens, Sentence, answer_schema, check_answer, numbers_in
from policylens.retriever import Hit, Retriever

HIGH, LOW = 0.9, 0.1
RULE = "The insurer must decide within one hour. The penalty is Rs 5,000 a day."


def lens(texts_and_scores, *replies, **settings):
    llm = FakeLLM(*replies)
    built = PolicyLens(replace(SETTINGS, **settings), llm=llm, store=FakeStore(texts_and_scores), demo=False)
    return built, llm


def reply(text, *sources):
    return {"covered": True, "sentences": [{"text": text, "sources": list(sources)}]}


def problem(text, sources, *sections, question=""):
    return check_answer([Sentence(text, sources)], hits(*sections), question)


def hits(*texts):
    return [Hit(make_chunk(i, t), HIGH) for i, t in enumerate(texts)]


# ---------- the three ways to refuse ----------

def test_weak_match_refuses_without_asking_the_ai(fake_vectors):
    built, llm = lens([(RULE, LOW)])
    result = built.ask("Who won the match?")
    assert (result.status, result.reason) == ("refused", "weak_match")
    assert llm.asked == []


def test_refuses_when_the_ai_says_not_covered(fake_vectors):
    built, _ = lens([(RULE, HIGH)], {"covered": False, "sentences": []})
    assert built.ask("What is the premium?").reason == "not_covered"


def test_refuses_an_invented_number(fake_vectors):
    built, _ = lens([(RULE, HIGH)], reply("Within 3 hours.", "A"))
    result = built.ask("How long?")
    assert result.reason == "failed_check"
    assert "3 hours" not in result.answer


def test_the_ai_can_only_name_sections_it_was_given():
    items = answer_schema(2)["properties"]["sentences"]["items"]
    assert items["properties"]["sources"]["items"]["enum"] == ["A", "B"]


def test_good_answer_is_shown_with_its_page(fake_vectors):
    built, _ = lens([(RULE, HIGH), ("Other", HIGH)], reply("Within 1\u202fhour.", "A"))
    result = built.ask("How long?")
    assert (result.status, result.answer) == ("answered", "Within 1 hour. [1]")
    assert [(s.number, s.page, s.used) for s in result.sources] == [(1, 3, True), (2, 3, False)]


# ---------- source check ----------

@pytest.mark.parametrize("text, sources, ok", [
    ("Within one hour.", (1,), True),
    ("The penalty is Rs 5000 a day.", (1,), True),
    ("Within one hour.", (), False),               # no source
    ("Within one hour.", (2,), False),             # source does not exist
    ("The penalty is Rs 6,000 a day.", (1,), False),
])
def test_check_answer(text, sources, ok):
    assert (problem(text, sources, RULE) == "") is ok


def test_number_must_be_in_the_cited_section_not_just_any():
    sections = ("Rs 500 applies.", "Rs 700 applies.")
    assert problem("Rs 700.", (1,), *sections)
    assert problem("Rs 700.", (2,), *sections) == ""


def test_an_unsourced_sentence_may_not_carry_a_figure():
    good = Sentence("Within one hour.", (1,))
    assert check_answer([good, Sentence("It depends on your policy.", ())], hits(RULE)) == ""
    assert check_answer([good, Sentence("You may get Rs 9,000.", ())], hits(RULE))


def test_numbers_from_the_question_are_allowed():
    assert problem("With 2 lakh cover the rule applies.", (1,), RULE, question="I have 2 lakh cover") == ""


def test_same_number_written_differently():
    assert numbers_in("2 lakh") == numbers_in("Rs 2,00,000") == numbers_in("two lakh") == {200000}
    assert numbers_in("nothing here") == set()


# ---------- optional search steps ----------

def test_reranker_changes_the_order_and_survives_bad_letters(fake_vectors):
    llm = FakeLLM({"order": ["C", "J", "C", "A"]})
    retriever = Retriever(FakeStore([("a", 0.9), ("b", 0.8), ("c", 0.7)]), llm,
                          replace(SETTINGS, use_reranker=True))
    assert [h.chunk.text for h in retriever.search("q").hits] == ["c", "a", "b"]


def test_rewording_searches_with_both_questions(fake_vectors, monkeypatch):
    seen = []
    monkeypatch.setattr("policylens.retriever.embed_questions", lambda qs: seen.extend(qs) or [None] * len(qs))
    llm = FakeLLM({"question": "formal question"})
    Retriever(FakeStore([("a", 0.9)]), llm, replace(SETTINGS, use_rewording=True)).search("casual question")
    assert seen == ["casual question", "formal question"]


# ---------- demo mode ----------

def test_demo_mode_makes_no_ai_calls(fake_vectors):
    built = PolicyLens(store=FakeStore([(RULE, HIGH)]))  # no key is set, so demo mode is chosen
    assert built.demo and built.llm is None
    result = built.ask("Something with no saved answer")
    assert (result.status, result.answer) == ("section_only", RULE)


def test_demo_mode_still_refuses_weak_matches(fake_vectors):
    assert PolicyLens(store=FakeStore([(RULE, LOW)])).ask("Unrelated").status == "refused"


# ---------- Groq waiting times ----------

@pytest.mark.parametrize("text, expected", [
    ("7.66s", 7.66), ("2m59.5s", 179.5), ("1h2m", 3720), ("120ms", 0.12), ("15", 15), (None, 0)])
def test_waiting_times(text, expected):
    assert seconds(text) == pytest.approx(expected)
