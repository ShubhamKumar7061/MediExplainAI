# Hackathon demonstration script (about 5 minutes)

**Before you start:** run the app, click *Test Gemini connection*, keep `sample_reports/demo_report.pdf`
ready, and generate one summary in each language as a rehearsal.

| # | Do | Say |
|---|---|---|
| 1 | Dashboard | "Patients receive reports full of abbreviations and numbers. MediExplain AI turns them into language they can understand, without acting as a doctor." |
| 2 | Upload `demo_report.pdf` | "This is a fictional blood report. Text is extracted on this laptop; scanned reports go through OCR." |
| 3 | Laboratory values tab | "We read each test, value, unit and the lab's own range. Ferritin has no range, so we say Not assessed. We never invent one." |
| 4 | Medical entities tab | "Named entity recognition with spaCy's EntityRuler. It is rule-based, and it notices that hypertension is negated." |
| 5 | Medical Terms, search *TSH* | "Each term is explained in English and Hindi." |
| 6 | AI Summary: open preview, tick consent, generate | "Names, phone and IDs are removed first, and the user sees exactly what is sent." |
| 7 | Switch to Hindi, generate, download | "The same report in Hindi, ready to take to a family member or doctor." |
| 8 | Ask: *What does my glucose result indicate?* then *What medicine should I take?* | "Answers are grounded in the report. Treatment advice is refused." |
| 9 | About Project | "Impact: accessibility, patient education and better conversations with doctors." |

**If the internet fails:** click *Basic digest (no AI)* and keep asking questions. Say that fallback mode is
rule-based and clearly labelled.

## Likely judge questions

- **Did you train a model?** No. NER is rule-based; summaries and answers use Gemini through its API.
- **Why not a trained clinical NER?** Limited time; a fixed vocabulary is predictable and explainable. It is our next step.
- **How do you limit hallucination?** Grounded prompt, lab statuses computed by code, and a check that flags
  numbers absent from the report. These reduce the risk but do not remove it.
- **How accurate is it?** We have software tests on synthetic reports, not a clinical accuracy study.
- **What about privacy?** Local extraction, no storage, redaction with preview and consent. Redaction is best-effort.
