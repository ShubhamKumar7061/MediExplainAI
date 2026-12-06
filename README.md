# 🩺 MediExplain AI

**Intelligent Healthcare Document Understanding System.** Upload a medical report and get medical terms,
laboratory values, plain-language summaries (English / Hindi) and report-grounded answers.

> Educational tool only. It does not diagnose, prescribe or recommend treatment.

## Architecture

```
Upload (PDF/JPG/PNG)
   │  validate type, size, content
   ▼
document_processor ── PyMuPDF text rows ── (scanned page / image) Tesseract OCR
   │
   ├─► medical_ner     spaCy EntityRuler + curated vocabulary ─► terms, category, context, negation
   ├─► lab_extractor   strict regex parser ─► test, value, unit, report range, status
   │
   ▼
privacy (redaction) ─► user preview + consent ─► ai_engine (Gemini) ─► summary / chatbot
                                   └── no key, no consent or API error ─► rule-based fallback
```

## Folder structure

```
MediExplainAI/
├── app.py                  Streamlit UI (6 pages)
├── requirements.txt
├── .env / .env.example     API key (never commit .env)
├── .gitignore
├── pytest.ini
├── generate_samples.py     rebuilds logo and sample PDF/PNG (optional)
├── README.md, DEMO_SCRIPT.md
├── .streamlit/config.toml  theme, upload limit, local-only server
├── modules/
│   ├── document_processor.py  validation, PDF text, OCR
│   ├── medical_ner.py         entity recognition
│   ├── lab_extractor.py       values and range comparison
│   ├── terminology.py         English–Hindi glossary
│   ├── privacy.py             identifier redaction
│   ├── ai_engine.py           Gemini calls, prompts, fallback summary
│   ├── chatbot.py             safety guard and Q&A
│   └── ui.py                  CSS and HTML components
├── sample_reports/         demo_report .txt .png .pdf and _scanned.pdf (all fictional)
├── assets/logo.png
└── tests/test_app.py
```

## Setup on macOS (Apple Silicon or Intel)

Install [Homebrew](https://brew.sh) first if you do not have it. Then, in Terminal:

```bash
brew install python@3.12 tesseract        
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
python -m pytest -q
streamlit run app.py
```

The app opens at http://localhost:8501. Stop it with `Ctrl + C`.

## Gemini API key

1. Create a key at https://aistudio.google.com/apikey.
2. Open the hidden file with `open -e .env` and set `GEMINI_API_KEY=your_key`.
3. Restart Streamlit, then click **Dashboard → Test Gemini connection**.

The app tries `gemini-3.8-flash`, then `gemini-3.6-flash`, then `gemini-3.5-flash-lite`. To force a model,
set `GEMINI_MODEL`. Check current names and free-tier limits at https://ai.google.dev/gemini-api/docs.
It uses the SDK's `generate_content` method, which Google now labels legacy.

Never share or commit your `.env`. Without a key the app runs in fallback mode.

## Using the app

1. **Upload & Analyze:** upload a file or click **Load demo report**.
2. Review lab values, entities and extracted text.
3. **AI Summary:** choose a language, check the redacted preview, tick consent, generate, download.
4. **Ask AI Assistant:** use the suggested questions or type your own.

## NLP techniques

| Technique | Implementation |
|---|---|
| Medical NER | spaCy `EntityRuler` on a blank English pipeline. **Rule-based, not a trained clinical model.** A regex matcher takes over if spaCy cannot load. |
| Information extraction | Regex parser with validation; ambiguous lines are skipped or marked *Not assessed* |
| Summarization | Gemini abstractive summary using redacted text and the verified lab table; template digest as fallback |
| Question answering | Whole report passed as context (no vector database needed for short reports); intent rules as fallback |
| Domain language | Curated bilingual glossary. Gemini is a general-purpose model, not a medical-specific one |

## Safety and privacy

- Values are compared only with a range printed on the same line of the report. No built-in normal ranges.
- Not assessed: missing or multiple ranges, limit results (`<0.01`), H/L flag conflicts, likely unit mismatch,
  threshold-style limits.
- Uploads are processed in memory; nothing is saved to a database or logged by the app.
- Identifiers are redacted by pattern before AI calls. **This can miss things**, so a preview and consent are shown.
  Images are read locally; only text goes to Gemini. Google may use free-tier data to improve its products,
  so demonstrate with fictional reports only.
- Diagnosis, treatment and emergency questions are caught by keyword rules (not exhaustive), backed by the
  system prompt. Numbers in AI answers that are not in the report are flagged.

## Testing

```bash
python -m pytest -q
```

Tests cover lab parsing, range comparison, NER, redaction, invalid files, image OCR, PDF extraction, safety
guard, fallback answers, Hindi digest and simulated Gemini failures. Live Gemini output and the UI need a
manual check:

| Check | Expected |
|---|---|
| Upload `demo_report.pdf` | 17 values: 7 within, 6 above, 3 below; Ferritin *Not assessed* |
| Upload `demo_report.png` | OCR text; any misread row is skipped or *Not assessed* |
| Upload a renamed `.txt` as `.pdf` | Clear error message |
| AI summary in Hindi | Devanagari summary, same numbers |
| Remove the API key and restart | Fallback notices; digest labelled *not AI-generated* |
| Turn off Wi-Fi and ask a question | Warning plus rule-based answer |

## Common errors

| Problem | Fix |
|---|---|
| `command not found: streamlit` |
| `ModuleNotFoundError` | `pip install -r requirements.txt` inside the venv |
| Tesseract not installed | `brew install tesseract`; if still failing set `TESSERACT_CMD=/opt/homebrew/bin/tesseract` in `.env` |
| spaCy fails to install | Make sure the venv was made with `python3.12` |
| API key rejected | Check for spaces or quotes in `.env`, restart the app |
| Model not available | Set `GEMINI_MODEL` to a model listed in AI Studio |
| Quota / rate limit | Wait a minute, or use the rule-based digest |
| Port busy | `streamlit run app.py --server.port 8502` |
| Poor OCR | Use a straight, well-lit, high-resolution image or a text PDF |

## Limitations

Fixed vocabulary; English-only OCR; unusual table layouts, multi-line results and sex- or age-specific range
blocks are not assessed; negation detection is simple; AI output can be wrong.

## Future scope

Trained biomedical NER (e.g. scispaCy or a biomedical transformer) evaluated on annotated data; LOINC / UMLS
mapping; retrieval for long documents; more Indian languages and voice output; trend charts across reports;
on-device language model for privacy; clinician review and usability studies.

## Author
Shubham Kumar
