"""The PolicyLens web page.

Run from the project folder:  python -m streamlit run app.py
"""
import re

import pypdfium2 as pdfium
import streamlit as st

from policylens.config import DATA_DIR
from policylens.embeddings import embed_questions
from policylens.llm_helper import DailyLimitReached
from policylens.pipeline import PolicyLens, Result, Source

EXAMPLES = [
    "How long can the insurer take to approve a cashless request?",
    "What happens to my cover if I pay the premium late?",
    "Can the insurer refuse my claim because I hid an illness?",
    "Who won the cricket world cup in 2011?",
]

st.set_page_config(page_title="PolicyLens", page_icon=":material/policy:", layout="centered")


@st.cache_resource(show_spinner="Loading the documents...")
def load_lens() -> PolicyLens:
    embed_questions(["ready"])  # load the model now, so the first question isn't slow
    return PolicyLens()


@st.cache_data(show_spinner=False)
def page_image(doc: str, page: int):
    pdf = pdfium.PdfDocument(DATA_DIR / doc)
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


def show_source(source: Source, opened: bool) -> None:
    with st.expander(f"[{source.number}] {source.title} ({source.doc}, {pages(source)})", expanded=opened):
        st.text(readable(source))
        st.caption(f"Match with your question: {source.score:.2f} out of 1")
        if st.toggle("Show the page", key=f"page-{source.number}-{source.doc}-{source.page}-{source.title}"):
            for page in range(source.page, source.page_end + 1):
                st.image(page_image(source.doc, page), caption=f"{source.doc}, page {page}")


def show_result(result: Result) -> None:
    used = [s for s in result.sources if s.used]
    if result.status == "answered":
        st.success(result.answer, icon=":material/check_circle:")
        st.subheader("Where this comes from")
        for source in used:
            show_source(source, opened=len(used) == 1)
        others = [s for s in result.sources if not s.used]
    elif result.status == "section_only":
        st.info("Demo mode has no saved answer for this question, so here is the closest section of the "
                "documents. It may not answer your question.", icon=":material/find_in_page:")
        show_source(result.sources[0], opened=True)
        others = result.sources[1:]
    else:
        st.warning(result.answer, icon=":material/block:")
        others = [] if result.reason == "weak_match" else result.sources
    if others:
        st.caption("Other sections that were searched")
        for source in others:
            show_source(source, opened=False)


lens = load_lens()

st.title("PolicyLens")
st.write("Ask a health insurance question in your own words. PolicyLens answers only from its documents, "
         "shows the page it used, and tells you when the answer isn't there.")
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
    for number, example in enumerate(EXAMPLES):
        st.button(example, key=f"example-{number}", type="tertiary", icon=":material/arrow_forward:",
                  on_click=use_example, args=(example,))

if len(typed.strip()) >= 3:
    try:
        with st.spinner("Reading the documents..."):
            result = lens.ask(typed)
        show_result(result)
    except DailyLimitReached:
        st.error("The free AI limit is used up for now. Please try again later.")
    except RuntimeError:
        st.error("The AI service is not available right now. Please try again in a minute.")

st.divider()
st.caption("General information, not insurance advice. The Sample Health Plan in the documents is fictional. "
           "Check your own policy, and don't enter personal or medical details.")
