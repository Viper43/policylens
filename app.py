"""The PolicyLens web page.

Run from the project folder:  python -m streamlit run app.py
"""
import re

import pypdfium2 as pdfium
import streamlit as st

from policylens.config import DATA_DIR
from policylens.embeddings import embed_questions
from policylens.llm_helper import DailyLimitReached
from policylens.loaders import ScannedPDFError
from policylens.own_policy import (
    LockedPDFError, OwnPolicyLens, UnreadablePDFError, UploadedPolicy, needs_password, read_policy)
from policylens.pipeline import PolicyLens, Result, Source

EXAMPLES = [
    "How long can the insurer take to approve a cashless request?",
    "What happens to my cover if I pay the premium late?",
    "Can the insurer refuse my claim because I hid an illness?",
    "Who won the cricket world cup in 2011?",
]

OWN_EXAMPLES = [
    "What is my sum insured?",
    "How much of each claim do I have to pay myself?",
    "How long must I wait before an old illness is covered?",
    "How soon must I tell the insurer about an emergency?",
]
OWN, GUIDES = "Your policy", "General guides"
MAX_FILES = 3

st.set_page_config(page_title="PolicyLens", page_icon=":material/policy:", layout="centered")


@st.cache_resource(show_spinner="Loading the documents...")
def load_lens() -> PolicyLens:
    embed_questions(["ready"])  # load the model now, so the first question isn't slow
    return PolicyLens()


@st.cache_data(show_spinner=False)
def guide_page(doc: str, page: int):
    return draw(DATA_DIR / doc, page)


def own_page(doc: str, page: int):
    # Not cached, because Streamlit's cache is shared by everyone who opens the page.
    data, password = st.session_state.own["files"][doc]
    return draw(data, page, password)


def draw(pdf_file, page: int, password: str | None = None):
    pdf = pdfium.PdfDocument(pdf_file, password=password or None)
    try:
        return pdf[page - 1].render(scale=1.6).to_pil()
    finally:
        pdf.close()


def pages(source: Source) -> str:
    if source.page == source.page_end:
        return f"page {source.page}"
    return f"pages {source.page}-{source.page_end}"


def readable(source: Source) -> str:
    """Undo the PDF's line breaks. Bullets keep their own lines, and the heading is already shown."""
    lines = source.text.split("\n")
    if lines[0].endswith(source.title):
        lines = lines[1:]
    return re.sub(r"\n(?!- )", " ", "\n".join(lines))


def show_source(source: Source, opened: bool, picture) -> None:
    with st.expander(f"[{source.number}] {source.title} ({source.doc}, {pages(source)})", expanded=opened):
        st.text(readable(source))
        st.caption(f"Match with your question: {source.score:.2f} out of 1")
        if st.toggle("Show the page", key=f"page-{source.number}-{source.doc}-{source.page}-{source.title}"):
            for page in range(source.page, source.page_end + 1):
                st.image(picture(source.doc, page), caption=f"{source.doc}, page {page}")


def show_result(result: Result, own: bool) -> None:
    picture = own_page if own else guide_page
    used = [s for s in result.sources if s.used]
    if result.status == "answered":
        st.success(result.answer, icon=":material/check_circle:")
        st.subheader("Where this comes from")
        for source in used:
            show_source(source, len(used) == 1, picture)
        others = [s for s in result.sources if not s.used]
    elif result.status == "section_only":
        st.info("This is not an answer, because no AI was used. These are the parts of your policy closest to your "
                "question. The right one may not be first, so check them all." if own else
                "Demo mode has no saved answer for this question, so here is the closest section of the "
                "documents. It may not answer your question.", icon=":material/find_in_page:")
        show_source(result.sources[0], True, picture)
        others = result.sources[1:]
    else:
        st.warning(result.answer, icon=":material/block:")
        others = [] if result.reason == "weak_match" else result.sources
    if own:  # a policy search uses many sections, so show only the closest and the schedule
        others = others[:4] + [s for s in others[4:] if re.search(r"schedule|certificate", s.title, re.I)][:1]
    if others:
        st.caption("Other parts of your policy" if own else "Other sections that were searched")
        for source in others:
            show_source(source, False, picture)


def read_uploads(files, password: str) -> dict | None:
    """Read the uploaded PDFs once and keep them in this visitor's session only."""
    key = (tuple(f.file_id for f in files), password)
    if st.session_state.get("own", {}).get("key") == key:
        return st.session_state.own
    st.session_state.pop("own", None)
    documents, kept = [], {}
    for number, file in enumerate(files, 1):
        name = file.name if file.name not in kept else f"{number} {file.name}"
        try:
            documents.append(read_policy(name, file.getvalue(), password))
            kept[name] = (file.getvalue(), password)
        except LockedPDFError:
            if password:
                st.error(f"That password does not open {name}.")
            return None
        except ScannedPDFError:
            st.error(f"{name} looks scanned. It holds pictures of pages, and PolicyLens can only read text. "
                     "Your insurer's website or app usually has the original PDF.")
        except UnreadablePDFError as problem:
            st.error(str(problem))
    if not documents:
        return None
    with st.spinner("Reading your policy. A long one can take half a minute..."):
        policy = UploadedPolicy.build(documents)
    st.session_state.own = {"key": key, "policy": policy, "files": kept, "lenses": {}}
    return st.session_state.own


def own_policy_box() -> dict | None:
    """The upload box. Returns the policy that is ready to use, or None."""
    ready = st.session_state.get("own")
    label = "Your policy: " + ", ".join(ready["files"]) if ready else "Ask about your own policy"
    # A new key once the policy is read, so the box folds away and shows the file name.
    with st.expander(label, expanded=False, icon=":material/upload_file:", key=f"policy-box-{bool(ready)}"):
        files = st.file_uploader(
            f"Your policy as a PDF (up to {MAX_FILES} files)", type="pdf", accept_multiple_files=True, key="policy-files",
            help="Add both the schedule, which has your sum insured, and the policy wording, if they are separate files.")
        st.caption("The file is kept in memory while this page is open. It is not saved. "
                   "Nothing from it goes to the AI unless you allow that.")
        if not files:
            st.session_state.pop("own", None)
            return None
        if len(files) > MAX_FILES:
            st.error(f"Please use {MAX_FILES} files or fewer.")
            return None
        password = ""
        if any(needs_password(f.getvalue()) for f in files):
            password = st.text_input(
                "PDF password", type="password", key="policy-password",
                help="Insurers often send the password rule in the same email as the policy. "
                     "It is used only to open the file, and is not saved or sent.")
        own = read_uploads(files, password)
        if bool(own) != bool(ready):
            st.rerun()
        return own


def own_lens(own: dict, use_ai: bool) -> OwnPolicyLens:
    if use_ai not in own["lenses"]:
        own["lenses"][use_ai] = OwnPolicyLens(own["policy"], use_ai)
    return own["lenses"][use_ai]


lens = load_lens()

st.title("PolicyLens")
st.write("Ask a health insurance question in your own words. PolicyLens answers only from its documents or your own "
         "policy, shows the page it used, and tells you when the answer isn't there.")

own = own_policy_box()
asking_own = bool(own) and st.radio("Answer from", [OWN, GUIDES], horizontal=True, key="answer-from") == OWN
if asking_own and not lens.demo:
    use_ai = st.checkbox("Let the AI answer from my policy", key="allow-ai")
    st.caption("This sends the parts of your policy that fit your question to Groq, an online AI service. Phone numbers, "
               "email addresses and ID numbers are hidden first, but names and health details can remain. "
               "Without this, you see the closest sections and nothing is sent.")
    active = own_lens(own, use_ai)
elif asking_own:
    st.info("No AI is set up here, so you will see the parts of your policy that fit your question best.",
            icon=":material/info:")
    active = own_lens(own, False)
else:
    active = lens
    if lens.demo:
        st.info("Demo mode: no AI is used. The example questions show saved AI answers. "
                "Other questions show the closest section.", icon=":material/info:")


def use_example(example: str) -> None:
    st.session_state.question = example


with st.form("ask", border=False):
    typed = st.text_input("Your question", key="question", max_chars=500)
    st.form_submit_button("Ask", type="primary")

# A new key for each question, so the list folds away again after an example is chosen.
with st.expander("Example questions", expanded=not typed.strip(), key=f"examples-{typed}"):
    for number, example in enumerate(OWN_EXAMPLES if asking_own else EXAMPLES):
        st.button(example, key=f"example-{number}", type="tertiary", icon=":material/arrow_forward:",
                  on_click=use_example, args=(example,))

if len(typed.strip()) >= 3:
    try:
        with st.spinner("Looking for the answer..."):
            result = active.ask(typed)
        show_result(result, asking_own)
    except DailyLimitReached:
        st.error("The free AI limit is used up for now. Please try again later.")
        if asking_own:
            show_result(own_lens(own, False).ask(typed), asking_own)
    except RuntimeError:
        st.error("The AI service is not available right now. Please try again in a minute.")

st.divider()
st.caption("General information, not insurance advice. Read the page an answer points to before you rely on it. "
           "The Sample Health Plan in the general guides is fictional. Don't type personal details into a question.")
