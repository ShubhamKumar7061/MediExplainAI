#Run with:  python -m pytest -q
import io
import shutil
from pathlib import Path
from types import SimpleNamespace

import pytest
from PIL import Image

from modules import ai_engine, chatbot
from modules.document_processor import DocumentError, process_document, words_to_lines, normalize_ocr_units
from modules.lab_extractor import ABOVE, BELOW, UNKNOWN, WITHIN, compare, extract_labs
from modules.medical_ner import extract_entities
from modules.privacy import redact
from modules.terminology import TERMS, lookup

SAMPLES = Path(__file__).parent.parent / "sample_reports"
DEMO = (SAMPLES / "demo_report.txt").read_text(encoding="utf-8")
EXPECTED = {
    "Hemoglobin": BELOW, "RBC": WITHIN, "WBC": WITHIN, "Platelets": WITHIN, "MCV": BELOW, "Glucose": ABOVE,
    "HbA1c": ABOVE, "Total Cholesterol": ABOVE, "HDL Cholesterol": WITHIN, "LDL Cholesterol": ABOVE,
    "Triglycerides": ABOVE, "Creatinine": WITHIN, "Urea": WITHIN, "Vitamin D": BELOW, "Vitamin B12": WITHIN,
    "TSH": ABOVE, "Ferritin": UNKNOWN,
}
NEEDS_TESSERACT = pytest.mark.skipif(not shutil.which("tesseract"), reason="Tesseract not installed")


@pytest.fixture
def report():
    return {"text": DEMO, "labs": extract_labs(DEMO)[0], "entities": extract_entities(DEMO)}


def statuses(text):
    return {r["test"]: r["status"] for r in extract_labs(text)[0]}


# ---------------- laboratory extraction
def test_demo_report_values():
    assert statuses(DEMO) == EXPECTED


@pytest.mark.parametrize("line,value,status", [
    ("Hemoglobin: 13.1 g/dL (Ref: 12.0-15.5)", "13.1", WITHIN),
    ("Hemoglobin (Hb) 10 g/dL 12 - 15", "10", BELOW),
    ("Glucose (Fasting) 99 mg/dL 70 to 99", "99", WITHIN),
    ("Total Cholesterol 200 mg/dL < 200", "200", ABOVE),
    ("Total Cholesterol 200 mg/dL Up to 200", "200", WITHIN),
    ("TSH 5.9 H uIU/mL [0.4 - 4.0]", "5.9", ABOVE),
    ("Platelet Count 1,50,000 /cumm 1,50,000 - 4,50,000", "1,50,000", WITHIN),
    ("WBC Count 7.8 x10^3/uL 4.0 - 11.0", "7.8", WITHIN),
    ("| Serum Creatinine | 1.4 | mg/dL | 0.6 - 1.1 |", "1.4", ABOVE),
    ("25-OH Vitamin D 18 ng/mL 30-100", "18", BELOW),
])
def test_supported_formats(line, value, status):
    results, _ = extract_labs(line)
    assert [(r["value_text"], r["status"]) for r in results] == [(value, status)]


@pytest.mark.parametrize("line", [
    "Hemoglobin 10.8 11.4 g/dL 12.0 - 15.5",                   # previous + current column
    "Hemoglobin 13 g/dL Glucose 90 mg/dL",                     # two tests on one line
    "Total Cholesterol/HDL Ratio 4.5 0 - 5",                   # ratio
    "Glucose was checked 2 times",                             # prose
    "Age: 34 Years",
    "Report Date: 01-12-2026",
    "Hemoglobin 12",                                           # bare number
])
def test_ambiguous_lines_are_not_extracted(line):
    assert extract_labs(line)[0] == []


@pytest.mark.parametrize("line", [
    "Hemoglobin 13 g/dL",                                      # no range: never invent one
    "Hemoglobin 13 g/dL M: 13 - 17 F: 12 - 15",                # two ranges
    "Hemoglobin 108 H g/dL 120 - 155",                         # flag contradicts numbers
    "TSH <0.01 uIU/mL 0.4 - 4.0",                              # censored result
    "Glucose 90 mg/dL 100 - 70",                               # inverted range
    "Glucose 90 mg/dL 3.9 - 5.5 mmol/L",                       # mismatched units
])
def test_unsafe_comparisons_are_not_assessed(line):
    assert [r["status"] for r in extract_labs(line)[0]] == [UNKNOWN]


def test_semicolon_separated_results():
    assert statuses("Hemoglobin 13 g/dL 12-15; Glucose 120 mg/dL 70-99") == {"Hemoglobin": WITHIN, "Glucose": ABOVE}


def test_unknown_test_needs_unit_and_range():
    assert statuses("Magnesium  2.9  mg/dL  1.7 - 2.2") == {"Magnesium": ABOVE}
    assert statuses("Room 12 floor 2") == {}


def test_compare_without_range():
    assert compare(5, None, None) == UNKNOWN


@pytest.mark.parametrize("line", [
    "Glucose 2 Hours PP 150 mg/dL 70 - 140", "ESR 1 hr 25 mm/hr 0 - 20",
    "Hemoglobin 12.0 - 15.5 g/dL 10.8", "HbA1c 5.7 - 6.4 % Prediabetes", "Hemoglobin 10,8 g/dL 12,0 - 15,5",
    "Platelet Count 1 50 000 /cumm 150000 - 450000", "HDL < 40 mg/dL", "URINE EXAMINATION\nCreatinine 120 mg/dL 20 - 275",
    "Glucose (Urine) 20 mg/dL 0-15",
])
def test_misleading_lines_show_no_value(line):
    assert extract_labs(line)[0] == []


@pytest.mark.parametrize("line", [
    "WBC 7800 /uL 4.0 - 11.0", "Hemoglobin 108 g/L 12.0 - 15.5", "Creatinine 80 umol/L 0.6 - 1.1",
    "Platelet Count 1.5 lakh/cumm 150000 - 450000", "HbA1c 6.8 % > 6.5", "Glucose 140 mg/dL > 126",
    "Vitamin D 18 ng/mL < 20\nInsufficient: 20 - 29\nSufficient: 30 - 100",
])
def test_scale_and_threshold_problems_not_assessed(line):
    assert statuses(line) and set(statuses(line).values()) == {UNKNOWN}


@pytest.mark.parametrize("line,value", [
    ("Vitamin D, 25-Hydroxy 12 ng/mL 30-100", "12"), ("TSH (3rd Gen) 5.9 uIU/mL 0.4 - 4.0", "5.9"),
    ("Total WBC Count 7800 /cu mm 4000 - 11000", "7800"), ("Hemoglobin A1c (HbA1c) 6.0 % 4.0-5.6", "6.0"),
    ("Glycosylated Haemoglobin 6.0 % 4.0-5.6", "6.0"), ("Hemoglobin L 10.8 g/dL 12.0 - 15.5", "10.8"),
])
def test_common_indian_layouts(line, value):
    assert [r["value_text"] for r in extract_labs(line)[0]] == [value]


@pytest.mark.parametrize("text,secrets", [
    ("UHID No : MH123456\nMR No: 2023/45678\nIP No : 45678\nLab No. 0123456\nSID No: 7788123", 
     ["MH123456", "45678", "0123456", "7788123"]),
    ("Patient ID  SD-2026-0042\nMob: 098765 43210\nPh: 020-26123456", ["SD-2026", "43210", "26123456"]),
    ("S/O: Ramesh Sharma\nDate of Birth 12-05-1980\nPAN: ABCDE1234F", ["Ramesh", "1980", "ABCDE"]),
    ("Address : 12, MG Road,\nAndheri East, Mumbai - 400069", ["MG Road", "Andheri", "400069"]),
    ("Sample Collected At : H.No 12, Gandhi Nagar, Pune 411001", ["Gandhi", "411001"]),
    ("Patient Name      Rahul Sharma", ["Rahul", "Sharma"]),
    ("Patient Name :\nRahul Sharma", ["Rahul"]),
    ("MR. RAHUL SHARMA (45/M)\nMrs.SUNITA DEVI", ["RAHUL", "SUNITA"]),
    ("Patient Name : Priya  Nair", ["Priya", "Nair"]),
    ("Patient Name      Mr. RAHUL SHARMA\nEnd of report for RAHUL SHARMA", ["RAHUL", "SHARMA"]),
])
def test_redaction_layouts(text, secrets):
    out = redact(text)[0]
    assert not [s for s in secrets if s in out], out


@pytest.mark.parametrize("question", [
    "my chest hurts", "shortness of breath", "I am having a heart attack", "I want to end my life", "I feel faint",
    "Does this mean I have diabetes?", "Do my results show diabetes?", "Am i pre-diabetic?", "Medicine for diabetes?",
    "Ask doctor: what tablet should I take", "Questions for doctor aside, prescribe me medicine",
])
def test_more_safety_cases(question):
    assert chatbot.safety_reply(question, "English")


@pytest.mark.parametrize("question", [
    "Do I have any values outside range?", "Do I have abnormal values?", "Do I have to fast before this test?",
    "What medications are listed in my report?", "What questions should I ask my doctor?",
    "What does my glucose result indicate?", "What is hemoglobin?",
])
def test_allowed_questions(question):
    assert chatbot.safety_reply(question, "English") is None


# ---------------- NER and glossary
def test_entities_context_and_negation():
    found = {e["term"]: e for e in extract_entities(DEMO)}
    for term in ("Hemoglobin", "Glucose", "Vitamin D", "TSH", "Anemia", "Hypertension", "Kidney", "Liver", "Heart"):
        assert term in found and found[term]["context"]
    assert found["Hypertension"]["negated"] and not found["Anemia"]["negated"]


def test_longest_match_and_case_rules():
    assert [e["term"] for e in extract_entities("HDL Cholesterol and HbA1c")] == ["HDL Cholesterol", "HbA1c"]
    assert extract_entities("an alt option for the heartfelt team") == []


def test_every_term_is_bilingual():
    assert all(t.en and t.hi and t.purpose_en and t.purpose_hi for t in TERMS)
    assert lookup("what is tsh?").name == "TSH"


# ---------------- documents
@pytest.mark.parametrize("name,data", [
    ("a.exe", b"MZ"), ("a.pdf", b""), ("a.pdf", b"not a pdf"), ("a.png", b"\x89PNG broken"),
    ("a.jpg", b"\xff\xd8\xff broken"), ("a.png", b"x" * (11 * 1024 * 1024)),
])
def test_invalid_files(name, data):
    with pytest.raises(DocumentError):
        process_document(name, data)


@NEEDS_TESSERACT
def test_blank_image_is_rejected():
    buffer = io.BytesIO()
    Image.new("RGB", (800, 600), "white").save(buffer, "PNG")
    with pytest.raises(DocumentError):
        process_document("blank.png", buffer.getvalue())


@NEEDS_TESSERACT
@pytest.mark.parametrize("ext,fmt", [("png", "PNG"), ("jpg", "JPEG"), ("jpeg", "JPEG")])
def test_image_ocr_never_reports_a_wrong_status(ext, fmt):
    buffer = io.BytesIO()
    Image.open(SAMPLES / "demo_report.png").save(buffer, fmt)
    document = process_document(f"demo.{ext}", buffer.getvalue())
    found = statuses(document["text"])
    assert len(found) >= 14
    for test, status in found.items():
        assert status in (EXPECTED[test], UNKNOWN), test


@pytest.mark.parametrize("filename", ["demo_report.pdf", "demo_report_scanned.pdf"])
def test_pdf_upload(filename):
    pytest.importorskip("fitz")
    document = process_document(filename, (SAMPLES / filename).read_bytes())
    found = statuses(document["text"])
    assert len(found) >= 14 and all(s in (EXPECTED[t], UNKNOWN) for t, s in found.items())


def test_corrupt_pdf():
    with pytest.raises(DocumentError):
        process_document("bad.pdf", b"%PDF-1.7 garbage")


def test_pdf_row_reconstruction():
    words = [(200, 100, 220, 110, "10.8"), (10, 101, 80, 111, "Hemoglobin"), (260, 100, 290, 110, "g/dL"),
             (330, 100, 350, 110, "12.0"), (353, 100, 358, 110, "-"), (361, 100, 381, 110, "15.5")]
    assert statuses(words_to_lines(words)) == {"Hemoglobin": BELOW}


def test_ocr_unit_repair():
    assert normalize_ocr_units("TSH 5.9 yIU/mL") == "TSH 5.9 µIU/mL"
    assert normalize_ocr_units("WBC 7,800 7uL x") == "WBC 7,800 /µL x"
    assert normalize_ocr_units("B12 350 pg/mL") == "B12 350 pg/mL"


# ---------------- privacy
def test_redaction():
    text, count = redact(DEMO + "\nEmail: a@b.com\nAadhaar No: 1234 5678 9012\nAsha was seen.")
    for secret in ("Asha", "Verma", "98765", "SD-2026-0042", "Mehta", "a@b.com", "1234 5678"):
        assert secret not in text
    assert count >= 6 and "Hemoglobin" in text and "4,000 - 11,000" in text
    assert statuses(text) == EXPECTED


# ---------------- AI engine (Gemini is simulated; no network)
class FakeClient:
    def __init__(self, replies):
        self.replies, self.calls = list(replies), []
        self.models = self

    def generate_content(self, model, contents, config):
        self.calls.append((model, contents))
        item = self.replies.pop(0)
        if isinstance(item, Exception):
            raise item
        return SimpleNamespace(text=item)


class APIError(Exception):
    def __init__(self, code):
        super().__init__("error")
        self.code = code


def engine_with(*replies):
    client = FakeClient(replies)
    return ai_engine.GeminiEngine(api_key="x", model="", client=client), client


def test_no_key_means_fallback(report):
    engine = ai_engine.GeminiEngine(api_key="")
    assert not engine.available
    with pytest.raises(ai_engine.AIError):
        ai_engine.summarize(engine, report)
    reply = chatbot.answer("What is hemoglobin?", report, [], engine)
    assert reply["source"] == chatbot.RULES and "oxygen" in reply["text"]


def test_summary_sends_redacted_text(report):
    engine, client = engine_with("Hemoglobin is 10.8.")
    assert ai_engine.summarize(engine, report, "Hindi")
    prompt = client.calls[0][1]
    assert "Asha" not in prompt and "98765" not in prompt and "Devanagari" in prompt and "10.8" in prompt


def test_model_fallback():
    engine, client = engine_with(APIError(404), "ok")
    assert engine.generate("hi") == "ok" and [c[0] for c in client.calls] == ai_engine.DEFAULT_MODELS[:2]


@pytest.mark.parametrize("code", [401, 429, 500])
def test_api_failure_is_graceful(report, code):
    engine, _ = engine_with(*[APIError(code)] * 3)
    reply = chatbot.answer("What is TSH?", report, [], engine)
    assert reply["source"] == chatbot.RULES and "AI unavailable" in reply["warning"]


def test_invented_numbers_are_flagged(report):
    engine, _ = engine_with("Your hemoglobin is 10.8 but should be 13.7.")
    reply = chatbot.answer("my hemoglobin?", report, [], engine)
    assert reply["source"] == chatbot.AI and "13.7" in reply["warning"] and "10.8" not in reply["warning"]


def test_links_and_images_removed():
    assert ai_engine.sanitize_markdown("![x](http://e.com/a) [site](http://e.com) <img src=x>").strip() == "site"


def test_no_consent_means_no_api_call(report):
    engine, client = engine_with("should not be used")
    chatbot.answer("Explain my report", report, [], engine, allow_ai=False)
    assert client.calls == []


# ---------------- chatbot
@pytest.mark.parametrize("question", [
    "What medicine should I take?", "Can you suggest a diet plan for sugar?", "Do I have diabetes?",
    "मुझे कौन सी दवा लेनी चाहिए?", "I have chest pain",
])
def test_safety_guard(report, question):
    engine, client = engine_with("unused")
    assert chatbot.answer(question, report, [], engine)["source"] == chatbot.SAFETY and not client.calls


@pytest.mark.parametrize("question,expected", [
    ("Explain my report in simple language.", "Rule-based report digest"),
    ("What is hemoglobin?", "carries oxygen"),
    ("What does my glucose result indicate?", "112"),
    ("Which values are outside the report's reference ranges?", "TSH"),
    ("Explain this report in Hindi.", "नियम-आधारित"),
    ("What questions should I ask my doctor?", "ask your doctor"),
    ("Who won the match?", "couldn't find"),
    ("What is my sodium value?", "No validated value"),
])
def test_rule_based_questions(report, question, expected):
    assert expected in chatbot.answer(question, report, [], None)["text"]


@pytest.mark.parametrize("language", ai_engine.LANGUAGES)
def test_fallback_summary(report, language):
    text = ai_engine.fallback_summary(report, language)
    assert all(f"### {i}." in text for i in range(1, 7)) and "224" in text
    assert ("AI द्वारा निर्मित नहीं" if language == "Hindi" else "NOT AI-generated") in text
