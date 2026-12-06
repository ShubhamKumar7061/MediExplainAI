#  Run:  streamlit run app.py
import hashlib
from pathlib import Path

import pandas as pd
import streamlit as st
from dotenv import load_dotenv

from modules import ai_engine, chatbot, ui
from modules.document_processor import DocumentError, process_document
from modules.lab_extractor import ABOVE, BELOW, WITHIN, UNKNOWN, extract_labs
from modules.medical_ner import engine_name, extract_entities
from modules.privacy import redact
from modules.terminology import BY_NAME, TERMS

BASE = Path(__file__).parent
load_dotenv(BASE / ".env")

PAGES = ["🏠 Dashboard", "📤 Upload & Analyze", "📖 Medical Terms", "📝 AI Summary",
         "💬 Ask AI Assistant", "ℹ️ About Project"]
DASH, UPLOAD, TERMS_PAGE, SUMMARY, ASK, ABOUT = PAGES

st.set_page_config(page_title="MediExplain AI", page_icon="🩺", layout="wide")
st.markdown(ui.CSS, unsafe_allow_html=True)

for key, value in {"page": DASH, "report": None, "summaries": {}, "chat": [], "uploader_id": 0,
                   "consent": False}.items():
    st.session_state.setdefault(key, value)
# Per user session, so no client or state is shared between browser sessions
if "engine" not in st.session_state:
    st.session_state.engine = ai_engine.GeminiEngine()
engine = st.session_state.engine


def go(page):
    st.session_state.page = page


def set_report(document, digest):
    with st.spinner("Identifying medical terms and laboratory values…"):
        labs, skipped = extract_labs(document["text"])
        document.update(entities=extract_entities(document["text"]), labs=labs, skipped=skipped, digest=digest)
    st.session_state.update(report=document, summaries={}, chat=[], consent=False)


def load_demo():
    st.session_state.uploader_id += 1  # so a previously chosen file cannot replace the demo
    text = (BASE / "sample_reports" / "demo_report.txt").read_text(encoding="utf-8")
    set_report({"filename": "demo_report.txt (fictional sample)", "text": text,
                "method": "Bundled sample text", "pages": 1}, "demo")


def clear_report():
    st.session_state.update(report=None, summaries={}, chat=[], consent=False)
    st.session_state.uploader_id += 1  # also empties the file uploader


def html(markup):
    st.markdown(markup, unsafe_allow_html=True)


def need_report():
    if st.session_state.report:
        return st.session_state.report
    st.info("Upload a medical report first, or load the fictional demo report.")
    left, right = st.columns(2)
    left.button("📤 Go to upload", on_click=go, args=(UPLOAD,))
    right.button("🧪 Load demo report", on_click=load_demo, key="demo_gate")
    return None


def consent_box(report):
    """Return True if redacted report text may be sent to Gemini."""
    if not engine.available:
        st.warning(f"**AI service unavailable.** {engine.reason} Fallback features still work.")
        return False
    redacted, count = redact(report["text"])
    with st.expander(f"🔒 Preview the text that would be sent to Gemini ({count} identifiers removed)"):
        st.text(redacted[:ai_engine.MAX_REPORT_CHARS])
        st.caption("Redaction is automatic and may miss identifiers. Free-tier API data may be used by Google "
                   "to improve its products, so use fictional reports for demos.")
    # Not a keyed widget on purpose: Streamlit drops widget state on page changes
    st.session_state.consent = st.checkbox(
        "I checked the preview and agree to send this redacted text to Google Gemini.",
        value=st.session_state.consent)
    return st.session_state.consent


# ---------------------------------------------------------------- pages

def dashboard():
    html(
        '<div class="hero">'
        '<h1>🩺 MediExplain AI</h1>'
        '<p>Understand your medical report in simple English or Hindi. '
        'Upload a report to explore medical terms, laboratory values, '
        'plain-language summaries and answers to your questions.</p>'
        '</div>'
    )

    left, middle, _ = st.columns([1, 1, 1])
    left.button("📤 Upload a report", type="primary", on_click=go, args=(UPLOAD,))
    middle.button("🧪 Try the demo report", on_click=load_demo)

    report = st.session_state.report

    if report:
        st.divider()
        st.subheader("📊 Report Overview")
        st.caption(f"Current report: {report['filename']}")

        labs = report["labs"]
        entities = report["entities"]

        above = sum(r["status"] == ABOVE for r in labs)
        below = sum(r["status"] == BELOW for r in labs)
        within = sum(r["status"] == WITHIN for r in labs)
        unknown = sum(r["status"] == UNKNOWN for r in labs)

        html(ui.stats([
            (len(entities), "Medical terms found"),
            (len(labs), "Lab values extracted"),
            (above + below, "Outside report range"),
            (unknown, "Not assessed")
        ]))

        # Lab status distribution
        st.subheader("🧪 Laboratory Results Overview")

        if labs:
            status_data = pd.DataFrame({
                "Status": [
                    "Within report range",
                    "Above report range",
                    "Below report range",
                    "Not assessed"
                ],
                "Count": [within, above, below, unknown]
            })

            status_data = status_data.set_index("Status")
            st.bar_chart(status_data, y="Count")
            st.caption(
                "Status is based only on the reference ranges or thresholds "
                "printed in the uploaded report. It is not a diagnosis."
            )
        else:
            st.info("No laboratory values were extracted from this report.")

        # Medical entity categories
        st.subheader("🧬 Medical Terms by Category")

        if entities:
            category_data = (
                pd.DataFrame(entities)["category"]
                .value_counts()
                .rename_axis("Category")
                .reset_index(name="Count")
                .set_index("Category")
            )

            st.bar_chart(category_data, y="Count")
        else:
            st.info("No medical terms were detected in this report.")

        with st.expander("📄 View report details"):
            st.write(f"**File:** {report['filename']}")
            st.write(f"**Extraction method:** {report['method']}")
            st.write(f"**Pages:** {report['pages']}")

    else:
        st.info(
            "No report uploaded yet. Upload your medical report "
            "or try the fictional demo report to explore the dashboard."
        )

    st.divider()
    st.subheader("✨ What MediExplain AI Can Do")

    html(ui.cards([
        ("📄", "Read documents",
         "PDF, scanned PDF and photo reports using PyMuPDF and Tesseract OCR."),
        ("🧬", "Find medical terms",
         "Rule-based medical entity recognition with the line it came from."),
        ("🧪", "Check lab values",
         "Compares values only with reference ranges printed in your report."),
        ("📝", "Summarize",
         "Patient-friendly summaries in English or Hindi, with download."),
        ("💬", "Answer questions",
         "Report-grounded assistant with medical safety guards."),
        ("🔒", "Protect privacy",
         "Local processing; identifiers are redacted before any AI request.")
    ]))

    st.subheader("🤖 AI Service Status")

    if not engine.available:
        st.warning(f"Fallback mode — {engine.reason}")
    else:
        if engine.last_error:
            st.error(f"Last AI request failed: {engine.last_error}")
        elif engine.active_model:
            st.success(f"Gemini is working (model: {engine.active_model}).")
        else:
            st.info("API key found. The connection has not been tested yet.")

        if st.button("Test Gemini connection"):
            with st.spinner("Contacting Gemini…"):
                try:
                    engine.generate("Reply with the single word: ready")
                    st.success(f"Connected (model: {engine.active_model}).")
                except ai_engine.AIError as exc:
                    st.error(str(exc))



def upload():
    st.title("Upload & Analyze")
    file = st.file_uploader("Medical report (PDF, JPG, JPEG or PNG, up to 10 MB)",
                            type=["pdf", "jpg", "jpeg", "png"],
                            key=f"uploader_{st.session_state.uploader_id}")
    if file is not None:
        data = file.getvalue()
        digest = hashlib.sha256(data).hexdigest()
        current = st.session_state.report
        if not current or current.get("digest") != digest:
            try:
                with st.spinner("Reading document…"):
                    document = process_document(file.name, data)
                set_report(document, digest)
            except DocumentError as exc:
                clear_stale = st.session_state.report is not None
                if clear_stale:  # never show an older report as if it were this file
                    st.session_state.update(report=None, summaries={}, chat=[], consent=False)
                st.error(str(exc))
                return
    left, right = st.columns(2)
    left.button("🧪 Load demo report", on_click=load_demo)
    right.button("🗑️ Clear report", on_click=clear_report,
                 disabled=st.session_state.report is None)
    report = st.session_state.report
    if not report:
        return
    st.success(f"Analyzed **{report['filename']}** · {report['method']} · {report['pages']} page(s)")
    if "OCR" in report["method"]:
        st.warning("OCR can misread digits and decimal points. Compare values with the original report.")
    labs_tab, ner_tab, text_tab = st.tabs(["🧪 Laboratory values", "🧬 Medical entities", "📄 Extracted text"])
    with labs_tab:
        if report["labs"]:
            outside = sum(r["status"] in (BELOW, ABOVE) for r in report["labs"])
            html(ui.stats([(len(report["labs"]), "Values extracted"), (outside, "Outside report range"),
                           (sum(r["status"] == UNKNOWN for r in report["labs"]), "Not assessed")]))
            html(ui.table(
                ["Test", "Value", "Unit", "Reference range (from report)", "Status", "Note"],
                [[r["test"], r["value_text"], r["unit"] or "—", r["reference_range"] or "—",
                  ui.badge(r["status"]), r["note"]] for r in report["labs"]], raw_columns=(4,)))
            frame = pd.DataFrame(report["labs"])[["test", "value_text", "unit", "reference_range", "status", "note"]]
            st.download_button("⬇️ Download values (CSV)", frame.to_csv(index=False).encode("utf-8-sig"),
                               "lab_values.csv", "text/csv")
        else:
            st.info("No laboratory values could be validated in this document.")
        if report["skipped"]:
            with st.expander(f"Lines skipped for safety ({len(report['skipped'])})"):
                for item in report["skipped"]:
                    st.text(f"{item['line']}\n   → {item['reason']}")
    with ner_tab:
        st.caption(f"Engine: {engine_name()}. This is not a trained clinical NER model; "
                   "it finds only terms in the project vocabulary.")
        if report["entities"]:
            categories = sorted({e["category"] for e in report["entities"]})
            chosen = st.multiselect("Filter by category", categories, default=categories)
            html(ui.table(
                ["Medical term", "Category", "Found as", "Mentions", "Context", "Negated?"],
                [[e["term"], e["category"], e["matched_text"], e["mentions"], e["context"],
                  "Yes" if e["negated"] else ""] for e in report["entities"] if e["category"] in chosen]))
        else:
            st.info("No vocabulary terms were found.")
    with text_tab:
        st.text_area("Text extracted from your document", report["text"], height=380, disabled=True)
    st.button("Next: create summary →", type="primary", on_click=go, args=(SUMMARY,))


def terms_page():
    st.title("Medical Terms")
    st.caption("General educational definitions from a curated glossary (not AI-generated). "
               "They do not interpret your results.")
    report = st.session_state.report
    options = ["Terms in my report", "Full glossary"] if report else ["Full glossary"]
    scope = st.radio("Show", options, horizontal=True)
    terms = [BY_NAME[e["term"]] for e in report["entities"]] if scope == "Terms in my report" else TERMS
    query = st.text_input("Search a term", placeholder="e.g. hemoglobin, TSH, kidney").strip().lower()
    if query:
        terms = [t for t in terms if query in " ".join((t.name, *t.aliases, *t.abbreviations)).lower()]
    if not terms:
        st.info("No matching terms.")
    for term in terms:
        with st.expander(f"**{term.name}** · {term.category}", expanded=len(terms) <= 3):
            english, hindi = st.columns(2)
            english.markdown(f"**Simple English**\n\n{term.en}\n\n**General purpose**\n\n{term.purpose_en}")
            hindi.markdown(f"**हिंदी**\n\n{term.hi}\n\n**सामान्य उद्देश्य**\n\n{term.purpose_hi}")


def summary_page():
    st.title("AI Summary")
    report = need_report()
    if not report:
        return
    st.caption(report["filename"])
    language = st.radio("Summary language", ai_engine.LANGUAGES, horizontal=True)
    allowed = consent_box(report)
    left, right = st.columns(2)
    if left.button("✨ Generate AI summary", type="primary", disabled=not allowed):
        with st.spinner("Gemini is writing your summary…"):
            try:
                text = ai_engine.summarize(engine, report, language)
                source = ai_engine.report_context(report)
                st.session_state.summaries[language] = {
                    "text": text, "label": f"AI-generated by Gemini ({engine.active_model})",
                    "extra": ai_engine.unsupported_numbers(text, source)}
            except ai_engine.AIError as exc:
                st.error(f"{exc} You can create the basic rule-based digest instead.")
    if right.button("📋 Basic digest (no AI)"):
        st.session_state.summaries[language] = {
            "text": ai_engine.fallback_summary(report, language),
            "label": "Rule-based digest — not AI-generated", "extra": []}
    summary = st.session_state.summaries.get(language)
    if not summary:
        st.info(f"No {language} summary yet. Choose one of the buttons above.")
        return
    st.markdown(f"**Source:** {summary['label']}")
    if summary["extra"]:
        st.warning("Please verify: this summary contains numbers not found in your report: "
                   + ", ".join(f"{n:g}" for n in summary["extra"]))
    with st.container(border=True):
        st.markdown(summary["text"])
    download = (f"MediExplain AI\nSource: {summary['label']}\nReport: {report['filename']}\n\n"
                f"{summary['text']}\n\nEducational information only. Not a diagnosis or treatment advice.\n")
    st.download_button("⬇️ Download summary", download.encode("utf-8-sig"),
                       f"mediexplain_summary_{language.lower()}.txt", "text/plain")


def ask_page():
    st.title("MediExplain Assistant")
    report = need_report()
    if not report:
        return
    language = st.radio("Answer language", ai_engine.LANGUAGES, horizontal=True)
    allowed = consent_box(report)
    if not allowed:
        st.caption("Rule-based mode: answers come from extracted values and the glossary, not from AI.")
    suggestions = ["Explain my report in simple language.", "What is hemoglobin?",
                   "What does my glucose result indicate?",
                   "Which values are outside the report's reference ranges?",
                   "Explain this report in Hindi.", "What questions should I ask my doctor?"]
    picked = None
    columns = st.columns(3)
    for i, text in enumerate(suggestions):
        if columns[i % 3].button(text, key=f"suggest_{i}"):
            picked = text
    typed = st.chat_input("Ask about your report…")
    question = typed or picked
    if question:
        with st.spinner("Thinking…"):
            reply = chatbot.answer(question, report, st.session_state.chat, engine, language, allowed)
        st.session_state.chat += [{"role": "user", "text": question},
                                  {"role": "assistant", "text": reply["text"], "source": reply["source"],
                                   "warning": reply["warning"]}]
    for message in st.session_state.chat:
        with st.chat_message(message["role"], avatar="🩺" if message["role"] == "assistant" else "🧑"):
            st.markdown(message["text"])
            if message.get("source"):
                st.caption(message["source"])
            if message.get("warning"):
                st.warning(message["warning"])
    if st.session_state.chat:
        st.button("Clear chat", on_click=lambda: st.session_state.update(chat=[]))


def about():
    st.title("About Project")
    st.markdown("**Problem:** patients often struggle to understand medical reports because of technical terms, "
                "abbreviations and laboratory values. **MediExplain AI** turns them into accessible explanations.")
    st.subheader("NLP techniques used")
    html(ui.table(["Technique", "How it is implemented"], [
        ["Medical Named Entity Recognition", engine_name()],
        ["Information extraction", "Strict regex parser for test, value, unit and reference range"],
        ["Text summarization", "Gemini abstractive summary grounded in the report; rule-based digest as fallback"],
        ["Question answering", "Report text passed as context to Gemini; intent rules as fallback"],
        ["Domain language support", "Curated English–Hindi medical glossary; Gemini is a general-purpose model, "
                                    "not a medical-only model"],
    ]))
    st.subheader("Workflow")
    st.markdown("Upload → Text extraction / OCR → Medical NER → Lab extraction → Redaction and consent → "
                "Gemini summary and Q&A → Download")
    st.subheader("Social impact")
    html(ui.cards([("🌍", "Accessibility", "Hindi and plain English lower the language barrier."),
                   ("🎓", "Patient education", "People can learn what common tests measure."),
                   ("🤝", "Better conversations", "Prepared questions help patients talk to their doctors.")]))
    st.subheader("Limitations")
    st.markdown("- Vocabulary-based NER misses unlisted terms.\n- Unusual table layouts or poor scans may not parse.\n"
                "- OCR is configured for English reports.\n- AI answers can be wrong; verify against the report.")


with st.sidebar:
    logo = BASE / "assets" / "logo.png"
    if logo.exists():
        st.image(str(logo), width=72)
    st.markdown("## MediExplain AI")
    st.radio("Navigation", PAGES, key="page", label_visibility="collapsed")
    state = "⚪ Fallback mode" if not engine.available else (
        "🔴 AI error (see Dashboard)" if engine.last_error else
        "🟢 Gemini connected" if engine.active_model else "🟡 Gemini key set, untested")
    html(f'<div class="pill">{state}</div>')
    if st.session_state.report:
        html(f'<div class="pill">📄 {ui.escape(st.session_state.report["filename"])}</div>')

{DASH: dashboard, UPLOAD: upload, TERMS_PAGE: terms_page, SUMMARY: summary_page,
 ASK: ask_page, ABOUT: about}[st.session_state.page]()

html('<div class="disclaimer">⚕️ <b>Educational tool only.</b> MediExplain AI does not diagnose, prescribe or '
     'recommend treatment. Medical reports must be interpreted by a qualified healthcare professional.</div>')
