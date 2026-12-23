"""Reading a customer's own policy: layouts, locked files, privacy and refusals."""
import importlib.util
from pathlib import Path

import numpy as np
import pytest
from conftest import ROOT, FakeLLM
from reportlab.lib.pdfencrypt import StandardEncryption
from test_answers import reply

from policylens.loaders import ScannedPDFError, clean, join_pages
from policylens.own_policy import (
    LockedPDFError, OwnPolicyLens, UnreadablePDFError, UploadedPolicy, WordIndex, drop_repeated_lines, heading,
    hide_personal, needs_password, read_policy, split_policy)

spec = importlib.util.spec_from_file_location("make_example_policy", ROOT / "scripts" / "make_example_policy.py")
example = importlib.util.module_from_spec(spec)
spec.loader.exec_module(example)

PDF = (ROOT / "demo" / "example_policy.pdf").read_bytes()
TEST_PASSWORD = "test-only"


@pytest.fixture(scope="module")
def policy():
    return read_policy("example_policy.pdf", PDF)


@pytest.fixture
def fake_vectors(monkeypatch):
    """Every section matches equally well by meaning, so only the words decide the order."""
    monkeypatch.setattr("policylens.vector_store.embed_sections", lambda texts: np.tile([[1.0, 0.0]], (len(texts), 1)).astype("float32"))
    monkeypatch.setattr("policylens.own_policy.embed_questions", lambda qs: np.array([[0.8, 0.6]], dtype="float32"))


# ---------- reading ----------

def test_locked_pdf_needs_the_right_password(tmp_path):
    lock = StandardEncryption(TEST_PASSWORD, "owner", strength=128)
    data = example.make(tmp_path / "locked.pdf", encrypt=lock).read_bytes()
    assert needs_password(data)
    for wrong in ("", "wrong"):
        with pytest.raises(LockedPDFError):
            read_policy("locked.pdf", data, wrong)
    assert "Rs 7,50,000" in read_policy("locked.pdf", data, TEST_PASSWORD).text


def test_modern_locked_pdf_opens(tmp_path):
    from pypdf import PdfReader, PdfWriter
    writer = PdfWriter(clone_from=PdfReader(ROOT / "demo" / "example_policy.pdf"))
    writer.encrypt(TEST_PASSWORD, algorithm="AES-256")
    writer.write(tmp_path / "aes.pdf")
    data = (tmp_path / "aes.pdf").read_bytes()
    assert needs_password(data)
    assert "Rs 7,50,000" in read_policy("aes.pdf", data, TEST_PASSWORD).text


def test_pdf_locked_only_against_editing_opens_without_a_password(tmp_path):
    data = example.make(tmp_path / "a.pdf", encrypt=StandardEncryption("", "owner", canModify=0)).read_bytes()
    assert not needs_password(data)
    assert "Rs 7,50,000" in read_policy("a.pdf", data).text


@pytest.mark.parametrize("data", [b"", b"this is not a pdf", PDF[:3000]])
def test_damaged_files_give_a_clear_error(data):
    assert not needs_password(data)
    with pytest.raises((UnreadablePDFError, ScannedPDFError)):
        read_policy("bad.pdf", data)


def test_headers_and_footers_are_removed_but_nothing_else():
    pages = [f"Policy No. 12 | UIN X\nClause text number {word}\nPage {n} of 3" for n, word in enumerate(("one", "two", "three"), 1)]
    assert drop_repeated_lines(pages) == ["Clause text number one", "Clause text number two", "Clause text number three"]


# ---------- splitting ----------

@pytest.mark.parametrize("line, title", [
    ("SECTION D. EXCLUSIONS", "SECTION D. EXCLUSIONS"),
    ("4.2 Room rent: We pay up to 1% of the sum insured", "4.2 Room rent"),
    ("C.4 Day Care Treatment", "C.4 Day Care Treatment"),
    ("5.3 30-Day Waiting Period", "5.3 30-Day Waiting Period"),
    ("2.1 Accident means a sudden event", "2.1 Accident"),
    ("Pre-Existing Diseases (Code- Excl01)", "Pre-Existing Diseases (Code- Excl01)"),
    ("GENERAL CONDITIONS", "GENERAL CONDITIONS"),
])
def test_headings_that_real_policies_use(line, title):
    assert heading(line)[1] == title


@pytest.mark.parametrize("line", [
    "Section 45 of the Insurance Act, 1938 and", "2.5 Lakh for each eye", "30 Days", "ASHA VERMA", "NOT COVERED",
    "as defined under waiting period (see Code- Excl01)",
])
def test_ordinary_lines_are_not_headings(line):
    assert heading(line) is None


def test_no_text_is_lost(policy):
    chunks = split_policy(policy)
    for line in policy.text.split("\n"):
        assert any(line in c.text for c in chunks), line
    for c in chunks:
        assert policy.text[c.start:c.end] == c.text


def test_a_document_without_headings_is_still_read():
    document = join_pages("plain.pdf", [clean("we will pay for a hospital stay of more than one day. " * 60)])
    chunks = split_policy(document)
    assert len(chunks) > 1 and all(len(c.text) <= 1200 for c in chunks)


def test_every_part_of_a_long_exclusions_list_says_it_is_an_exclusion(policy):
    pieces = [c for c in split_policy(policy) if "Hair loss" in c.text or "hearing aids" in c.text]
    assert len({c.id for c in pieces}) == 2
    assert all(c.title.startswith("SECTION F. EXCLUSIONS") for c in pieces)


# ---------- searching ----------

def test_word_search_finds_one_item_in_a_long_list():
    index = WordIndex(["We pay for hearing the claim and the cover", "Glasses, wigs, hearing aids, braces", "Room rent"])
    scores = index.scores("Are hearing aids covered?")
    assert scores.index(max(scores)) == 1


def test_the_schedule_is_always_given_to_the_ai(policy, fake_vectors):
    llm = FakeLLM(reply("Your sum insured is Rs 7,50,000.", "A"))
    OwnPolicyLens(UploadedPolicy.build([policy]), True, llm).ask("How large are my benefits?")
    assert "Rs 7,50,000" in llm.asked[0]


# ---------- privacy ----------

def test_ids_are_hidden_but_amounts_and_dates_stay():
    text = ("Policy No: EX/1042/77 Member ID 5551234 Mobile 90000 00000 Email a.b@example.com PAN ABCDE1234F\n"
            "Aadhaar 1234 5678 9012 Date of Birth: 14/08/1984\nName: Asha Verma\nAccount No. 123456789012")
    hidden = hide_personal(text)
    for secret in ("1042", "5551234", "90000", "example.com", "ABCDE", "5678", "1984", "Asha", "123456789012"):
        assert secret not in hidden, secret
    for kept in ("Sum Insured 500000", "Sum Insured: 7,50,000", "Rs 10000000000", "01/04/2026 to 31/03/2027",
                 "Plan Name: Meadow Secure", "24 months", "Customer Information Sheet", "limited to Rs 35,000 per eye"):
        assert hide_personal(kept) == kept


def test_personal_details_never_reach_the_ai(policy, fake_vectors):
    llm = FakeLLM(reply("Your sum insured is Rs 7,50,000.", "A"))
    OwnPolicyLens(UploadedPolicy.build([policy]), True, llm).ask("What is my sum insured? Call me on 9000000000")
    for secret in ("90000", "asha.verma@", "EX/1042", "14/08/1984"):
        assert secret not in llm.asked[0]


def test_without_permission_the_ai_is_never_used(policy, fake_vectors, monkeypatch):
    monkeypatch.setenv("Inkwell_Token", "not-a-real-key")
    monkeypatch.setattr("policylens.pipeline.LLM", lambda: pytest.fail("the AI was contacted"))
    result = OwnPolicyLens(UploadedPolicy.build([policy]), use_ai=False).ask("What is my sum insured?")
    assert result.status == "section_only"


def test_nothing_is_written_to_disk(policy, fake_vectors, monkeypatch):
    before = {p for p in ROOT.rglob("*") if ".venv" not in p.parts and "venv" not in p.parts and ".git" not in p.parts}
    monkeypatch.setattr(Path, "write_text", lambda *a, **k: pytest.fail("wrote a file"))
    own = OwnPolicyLens(UploadedPolicy.build([policy]), True, FakeLLM(reply("It is Rs 7,50,000.", "A")))
    own.ask("What is my sum insured?")
    after = {p for p in ROOT.rglob("*") if ".venv" not in p.parts and "venv" not in p.parts and ".git" not in p.parts}
    assert {p for p in after - before if "__pycache__" not in p.parts} == set()


# ---------- answering ----------

def test_saved_demo_answers_are_never_used_for_a_policy(policy, fake_vectors):
    lens = OwnPolicyLens(UploadedPolicy.build([policy]), use_ai=False)
    result = lens.ask("How long can the insurer take to approve a cashless request?")
    assert result.status == "section_only" and {s.doc for s in result.sources} == {"example_policy.pdf"}


def test_an_invented_amount_is_refused(policy, fake_vectors):
    llm = FakeLLM(reply("Your sum insured is Rs 9,99,999.", "A"))
    result = OwnPolicyLens(UploadedPolicy.build([policy]), True, llm).ask("What is my sum insured?")
    assert (result.status, result.reason) == ("refused", "failed_check")


def test_not_found_does_not_say_not_covered(policy, fake_vectors):
    llm = FakeLLM({"covered": False, "sentences": []})
    result = OwnPolicyLens(UploadedPolicy.build([policy]), True, llm).ask("Is acupuncture covered?")
    assert result.reason == "not_covered" and "does not mean that you are not covered" in result.answer
