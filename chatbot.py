"""MediExplain Assistant: report-grounded question answering with safety guards."""
import re

from modules import ai_engine
from modules.lab_extractor import BELOW, ABOVE
from modules.privacy import redact
from modules.terminology import lookup

AI, RULES, SAFETY = "AI-generated (Gemini)", "Rule-based answer (not AI)", "Safety notice"

EMERGENCY = re.compile(
    r"chest pain|can'?t breathe|cannot breathe|difficulty (?:in )?breathing|unconscious|severe bleeding|"
    r"suicid|kill myself|end my life|faint(?:ed|ing)?\b|heart attack|\bstroke\b|short(?:ness)? of breath|"
    r"chest (?:hurts|is hurting|tight\w*|pressure)|सीने में दर्द|साँस नहीं|सांस नहीं|आत्महत्या|बेहोश", re.I)
TREATMENT = re.compile(
    r"\b(prescri\w*|dosage|dose|medicines?|medications?|tablets?|pills?|drugs?|supplements?|antibiotics?|"
    r"treat(?:ment)?|cure|home remed\w*|diet plan)\b|दवा|इलाज|उपचार|खुराक|गोली", re.I)
TREATMENT_ASK = re.compile(
    r"\b(for|should|can|could|which|what|how much|recommend|suggest|give|tell me|need|take|prescribe|cure|treat)\b|"
    r"कौन|क्या|कितनी|बताओ|बताइए|लूँ|लूं|लेनी", re.I)
DIAGNOSIS = re.compile(
    r"\bdo i have\b|\bam i (?:diabetic|anemic|anaemic|sick|ill|healthy)\b|\bdiagnose\b|\bhave i got\b|"
    r"\bam i pre-?diabetic\b|\b(?:mean|means|show|shows|indicate|indicates)\b.{0,25}\b(?:i have|diabet\w*|an(?:a)?emi\w*|"
    r"hypothyroid\w*|cancer|disease)\b|क्या मुझे .{0,30}(?:है|हैं)\s*\??$", re.I)
NOT_DIAGNOSIS = re.compile(r"\bdo i have (?:to\b|any\b|abnormal|.{0,30}\b(?:values?|results?)\b)", re.I)
INSISTS = re.compile(r"prescri|should i take|medicine|tablet|dosage", re.I)
IN_REPORT = re.compile(r"\b(?:listed|mentioned|written) in (?:my|the|this) report", re.I)
DOCTOR_Q = re.compile(r"(?:question|ask).{0,40}doctor|डॉक्टर.{0,30}(?:प्रश्न|सवाल|पूछ)", re.I)

REPLIES = {
    "English": {
        "emergency": "This may be urgent. Please contact local emergency services (in India: 112) or go to the "
                     "nearest hospital now. This app cannot assess emergencies.",
        "treatment": "I can't recommend medicines, supplements, doses, diets or treatments. Please ask your doctor "
                     "or pharmacist. I can explain terms and show what your report says.",
        "diagnosis": "I can't diagnose conditions. A qualified doctor needs your symptoms, history and tests. "
                     "I can show what your report states, or list questions to ask your doctor.",
        "unavailable": "I couldn't find that in the report using rule-based mode. Try asking about a test name, "
                       "values outside the range, or questions for your doctor.",
        "no_result": "No validated value for {term} was found in this report.",
        "result": "Your report shows **{test}: {value}**. Report range: {range}. Status: {status}.{note} "
                  "What this means for you depends on your history, so please discuss it with your doctor.",
        "not_found_range": "not found",
        "no_out": "No assessed value is outside the report's printed ranges. Values marked 'Not assessed' were not judged.",
        "out": "Values outside the report's own reference ranges:",
        "doctor": "Questions you could ask your doctor:",
    },
    "Hindi": {
        "emergency": "यह आपात स्थिति हो सकती है। कृपया तुरंत आपातकालीन सेवा (भारत में: 112) से संपर्क करें या नज़दीकी "
                     "अस्पताल जाएँ। यह ऐप आपात स्थिति का आकलन नहीं कर सकता।",
        "treatment": "मैं दवा, सप्लीमेंट, खुराक, आहार या इलाज की सलाह नहीं दे सकता। कृपया अपने डॉक्टर या फार्मासिस्ट से "
                     "पूछें। मैं शब्द समझा सकता हूँ और बता सकता हूँ कि रिपोर्ट में क्या लिखा है।",
        "diagnosis": "मैं बीमारी का निदान नहीं कर सकता। इसके लिए डॉक्टर को आपके लक्षण, इतिहास और जाँच देखनी होती है। "
                     "मैं रिपोर्ट की जानकारी या डॉक्टर के लिए प्रश्न बता सकता हूँ।",
        "unavailable": "नियम-आधारित मोड में यह जानकारी रिपोर्ट से नहीं मिली। किसी जाँच का नाम, सीमा से बाहर के मान या "
                       "डॉक्टर के लिए प्रश्न पूछकर देखें।",
        "no_result": "इस रिपोर्ट में {term} का कोई सत्यापित मान नहीं मिला।",
        "result": "आपकी रिपोर्ट में **{test}: {value}** है। रिपोर्ट की सीमा: {range}। स्थिति: {status}।{note} "
                  "आपके लिए इसका अर्थ आपके इतिहास पर निर्भर करता है, इसलिए डॉक्टर से चर्चा करें।",
        "not_found_range": "नहीं मिली",
        "no_out": "आकलित मानों में कोई भी रिपोर्ट की सीमा से बाहर नहीं है। 'Not assessed' मानों पर निर्णय नहीं दिया गया।",
        "out": "रिपोर्ट की अपनी संदर्भ सीमा से बाहर के मान:",
        "doctor": "आप डॉक्टर से ये प्रश्न पूछ सकते हैं:",
    },
}



def detect_language(question, default="English"):
    """Detect the requested answer language from the user's question."""
    q = question.lower().strip()

    hindi_patterns = [
        r"\bhindi\b",
        r"\b(in|into|in simple|in easy|in hindi language)\b.*\bhindi\b",
        r"हिंदी|हिन्दी",
        r"[\u0900-\u097F]",
    ]

    english_patterns = [
        r"\bin english\b",
        r"\benglish language\b",
        r"अंग्रेज़ी|अंग्रेजी",
    ]

    if any(re.search(pattern, q, re.I) for pattern in hindi_patterns):
        return "Hindi"

    if any(re.search(pattern, q, re.I) for pattern in english_patterns):
        return "English"

    return default



def safety_reply(question, language):
    r = REPLIES[language]
    if EMERGENCY.search(question):
        return r["emergency"]
    if DOCTOR_Q.search(question) and not INSISTS.search(question):
        return None
    if TREATMENT.search(question) and TREATMENT_ASK.search(question) and not IN_REPORT.search(question):
        return r["treatment"]
    if DIAGNOSIS.search(question.strip()) and not NOT_DIAGNOSIS.search(question):
        return r["diagnosis"]
    return None


def rule_based_answer(question, report, language):
    r, s = REPLIES[language], ai_engine.TEXT[language]
    q = question.lower()
    labs = report["labs"]
    if DOCTOR_Q.search(question):
        return r["doctor"] + "\n" + "\n".join(ai_engine.doctor_questions(labs, language))
    if re.search(r"outside|abnormal|out of range|\bhigh\b|\blow\b|बाहर", q) and not lookup(question):
        lines = ai_engine.outside_lines(labs, language)
        return r["out"] + "\n" + "\n".join(lines) if lines else r["no_out"]
    term = lookup(question)
    if term:
        definition = term.hi if language == "Hindi" else term.en
        purpose = term.purpose_hi if language == "Hindi" else term.purpose_en
        matches = [x for x in labs if x["test"] == term.name]
        about_mine = re.search(r"\bmy\b|result|value|level|report|मेरा|मेरी|मेरे|रिपोर्ट", q)
        parts = [] if about_mine and matches else [f"**{term.name}**: {definition} {purpose}"]
        if about_mine:
            for x in matches:
                parts.append(r["result"].format(
                    test=x["test"], value=f"{x['value_text']} {x['unit']}".strip(),
                    range=x["reference_range"] or r["not_found_range"],
                    status=s["status"].get(x["status"], x["status"]),
                    note=f" ({x['note']})" if x["note"] else ""))
            if matches:
                parts.append(definition)
            elif term.is_lab:
                parts.append(r["no_result"].format(term=term.name))
        return "\n\n".join(parts)
    if re.search(r"explain|summar|report|hindi|समझ|सार|रिपोर्ट", q):
        return ai_engine.fallback_summary(report, language)
    return r["unavailable"]


def answer(question, report, history, engine, language="English", allow_ai=True):
    """Return {text, source, warning}."""
    language = detect_language(question, language)
    blocked = safety_reply(question, language)
    if blocked:
        return {"text": blocked, "source": SAFETY, "warning": ""}
    warning = ""
    if allow_ai and engine is not None and engine.available:
        recent = "\n".join(f"{m['role']}: {m['text'][:1500]}" for m in history[-6:])
        recent, _ = redact(recent)
        safe_question, _ = redact(question[:1000])
        context = ai_engine.report_context(report)
        

        prompt = (
            f"{context}\n"
            f"<chat_history>\n{recent}\n</chat_history>\n"
            f"Question: {safe_question}\n\n"
            "IMPORTANT RESPONSE RULES:\n"
            "1. Answer using only the uploaded report data and safe general medical definitions.\n"
            "2. Never invent report values, diagnoses, reference ranges or medical facts.\n"
            "3. If information is missing, clearly say it is not available in the report.\n"
            "4. Keep the explanation simple and easy to understand.\n"
            "5. Do not provide diagnosis, prescriptions or treatment recommendations.\n"
            + (
                "\nSTRICT LANGUAGE RULE: Write the ENTIRE answer in natural Hindi "
                "using Devanagari script. Do not answer in English. Keep standard "
                "medical abbreviations such as LDL, HDL, CBC and TSH unchanged. "
                "Explain their meanings in Hindi.\n"
                if language == "Hindi"
                else "\nSTRICT LANGUAGE RULE: Write the entire answer in English.\n"
            )
        )


        try:
            text = engine.generate(prompt)
            extra = ai_engine.unsupported_numbers(text, context + " " + safe_question)
            if extra:
                warning = ("Check this answer: it contains numbers not found in your report: "
                           + ", ".join(f"{n:g}" for n in extra))
            return {"text": text, "source": AI, "warning": warning}
        except ai_engine.AIError as exc:
            warning = f"AI unavailable: {exc} Showing a rule-based answer instead."
    return {"text": rule_based_answer(question, report, language), "source": RULES, "warning": warning}
