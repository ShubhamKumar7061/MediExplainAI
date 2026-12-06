#Strict, line-based laboratory value extraction.
#Design rule: when in doubt, do not assess. Values are compared ONLY with a reference
#range printed on the same line of the same report. No built-in "normal values" exist.
#Accepted shape:  <test name> [qualifier] <value> [flag] [unit] [reference range] [unit] [flag]

import re
from dataclasses import dataclass, asdict

# Regex spans (not spaCy) keep value parsing independent of tokenizer behaviour
from modules.medical_ner import _regex_spans as find_spans
from modules.terminology import BY_NAME

BELOW, WITHIN, ABOVE, UNKNOWN = (
    "Below reference range", "Within reference range", "Above reference range", "Not assessed")

# Handles 7800, 7,800, Indian-style 1,50,000 and 10.5
NUM = r"(?:\d{1,3}(?:,\d{2,3})+|\d+)(?:\.\d+)?"

UNIT = r"""(?:
    (?:x\s*)?10\s*(?:\^|\*\*)?\s*\d{1,2}\s*/\s*(?:[µμu]l|l|cumm|mm3)
  | (?:million|mill|lakhs?|thousand|cells)\s*(?:/|per\s)\s*(?:cumm|cu\.?\s?mm|[µμu]l|mm3)
  | /\s*(?:cumm|cu\.?\s?mm|[µμu]l|mm3|hpf)
  | (?:g|gm|mg|[µμu]g|mcg|ng|pg)\s*/\s*(?:dl|l|ml)
  | (?:g|gm)\s*%
  | (?:mmol|[µμu]mol|nmol|pmol|meq)\s*/\s*(?:l|mol)
  | (?:[µμu]?m?iu|u|miu|[µμu]u)\s*/\s*(?:ml|l)
  | mm\s*/\s*(?:1st\s*)?(?:hr|hour|h)
  | ml\s*/\s*min(?:\s*/\s*1\.73\s*m(?:2|²))?
  | fl | pg | %
)(?![A-Za-z0-9])"""
UNIT_RX = re.compile(UNIT, re.I | re.X)
FLAG_RX = re.compile(r"(?:\[\s*(HIGH|LOW|H|L)\s*\]|\(\s*(HIGH|LOW|H|L)\s*\)|\b(HIGH|LOW|High|Low|H|L)\b)\*?|\*")
REF_LABEL = re.compile(
    r"(?:biological\s+)?(?:ref(?:erence)?\.?|normal)(?:\s*(?:range|interval|value)s?)?\s*[:=\-]?", re.I)
RANGE_RX = re.compile(rf"(?P<lo>{NUM})\s*(?:-|–|—|\bto\b)\s*(?P<hi>{NUM})", re.I)
UPPER_RX = re.compile(rf"(?P<op><=|≤|<|\bup\s*to\b|\bless than\b|\bbelow\b)\s*(?P<hi>{NUM})", re.I)
LOWER_RX = re.compile(rf"(?P<op>>=|≥|>|\bmore than\b|\bgreater than\b|\babove\b)\s*(?P<lo>{NUM})", re.I)

# Words allowed between the test name and its value
QUALIFIER = re.compile(
    r"""^(?:\s|[:=|.\-–]|\((?![\s\d.,<>\-]*\))[^()]{0,30}\)|\b25[\s-]?(?:hydroxy|OH)\b
        |\b(?:level|levels|count|total|serum|plasma|blood|fasting|random|value|result|concentration|test)\b|,)*""",
    re.I | re.X)


@dataclass
class LabResult:
    test: str
    value: float
    value_text: str
    unit: str
    reference_range: str
    ref_low: float
    ref_high: float
    status: str
    note: str
    source_line: str

    def to_dict(self):
        return asdict(self)


PREFIX = re.compile(r"^(?:(?:total|serum|s\.|plasma|fasting)\s+)+", re.I)
CATEGORY = re.compile(r"\b(?:insufficien\w*|sufficien\w*|deficien\w*|desirable|borderline|optimal|pre-?diabet\w*|"
                      r"diabetic|non-?diabetic|toxicity|very high)\b", re.I)
OTHER_SAMPLE = re.compile(r"\b(?:urine|urinary|csf|stool|semen|pleural|ascitic|synovial)\b", re.I)
# One-sided limits pointing this way are usually decision thresholds, not reference ranges
ODD_LOWER = {"Glucose", "HbA1c", "LDL Cholesterol", "Total Cholesterol", "Triglycerides", "TSH"}
ODD_UPPER = {"HDL Cholesterol", "Vitamin D", "Vitamin B12"}


def _num(s):
    return float(s.replace(",", ""))


def _clean(line):
    line = line.replace("|", "  ").replace("\t", "  ")
    return re.sub(r"^\s*(?:[•▪●*\-]|\d{1,2}[.)](?=\s))\s*", "", line).strip()


def _parse_tail(tail):
    """Parse everything after the value. Returns a dict, with 'extra' = unexplained text."""
    work = tail
    out = {"unit": "", "range": "", "lo": None, "hi": None, "inc_lo": True, "inc_hi": True,
           "flag": "", "note": "", "extra": ""}
    ranges = []
    for rx, kind in ((RANGE_RX, "both"), (UPPER_RX, "upper"), (LOWER_RX, "lower")):
        while True:
            m = rx.search(work)
            if not m:
                break
            ranges.append((kind, m))
            work = work[:m.start()] + " § " + work[m.end():]  # § marks a consumed range
    units = []
    while True:
        m = UNIT_RX.search(work)
        if not m:
            break
        units.append(" ".join(m.group(0).split()))
        work = work[:m.start()] + "  " + work[m.end():]
    work = REF_LABEL.sub(" ", work)
    for m in FLAG_RX.finditer(work):
        word = next((g for g in m.groups() if g), "")
        if word:
            out["flag"] = word[0].upper()
   
        work = FLAG_RX.sub(" ", work)

        # Remove recognised report annotations
        work = re.sub(
            r"\b(?:within\s+(?:the\s+)?(?:reference\s+)?range|"
            r"within\s+range|"
            r"above\s+(?:desirable|optimal)|"
            r"below\s+(?:desirable|optimal))\b",
            " ",
            work,
            flags=re.I
        )

        out["extra"] = re.sub(
            r"[\s()\[\]:;,.|=\-–—§]+", " ", work
        ).strip()

    if units:
        out["unit"] = units[0]
        if len({u.lower().replace(" ", "") for u in units}) > 1:
            out["note"] = "Different units appear on this line."
    if len(ranges) > 1:
        out["note"] = "More than one reference range on this line."
    elif ranges:
        kind, m = ranges[0]
        out["range"] = " ".join(m.group(0).split())
        if kind in ("both", "lower"):
            out["lo"] = _num(m.group("lo"))
        if kind in ("both", "upper"):
            out["hi"] = _num(m.group("hi"))
        if kind == "upper":
            out["inc_hi"] = m.group("op").lower().replace(" ", "") in ("<=", "≤", "upto")
        if kind == "lower":
            out["inc_lo"] = m.group("op") in (">=", "≥")
    return out


def compare(value, lo, hi, inc_lo=True, inc_hi=True):
    if lo is None and hi is None:
        return UNKNOWN
    if lo is not None and (value < lo or (value == lo and not inc_lo)):
        return BELOW
    if hi is not None and (value > hi or (value == hi and not inc_hi)):
        return ABOVE
    return WITHIN


def _build(name, op, value_text, tail, source):
    info = _parse_tail(tail)
    
    value = _num(value_text)
    note = info["note"]
    if info["extra"]:
        note = note or "Unrecognised text on this line; please check the original report."
    if op:
        note = note or "Result is reported as a limit (< or >), so it is not compared."
    if info["lo"] is not None and info["hi"] is not None and info["lo"] >= info["hi"]:
        note = note or "Reference range looks invalid."
    if not info["range"]:
        note = note or "No reference range found on this line."
    status = UNKNOWN if note else compare(value, info["lo"], info["hi"], info["inc_lo"], info["inc_hi"])
    one_sided_odd = ((info["hi"] is None and info["lo"] is not None and name in ODD_LOWER)
                     or (info["lo"] is None and info["hi"] is not None and name in ODD_UPPER))
    if status != UNKNOWN and one_sided_odd:
        status, note = UNKNOWN, "This limit looks like a category threshold, not a reference range."
    expected = {"H": ABOVE, "L": BELOW}.get(info["flag"])
    if status != UNKNOWN and expected and expected != status:
        status, note = UNKNOWN, "The report's H/L flag disagrees with the numbers; please verify."
    if status != UNKNOWN and ((info["hi"] and value > info["hi"] * 5) or (info["lo"] and value < info["lo"] / 5)):
        status = UNKNOWN
        note = "Value and range may use different units: verify against the original."
    return LabResult(name, value, op + value_text, info["unit"], info["range"], info["lo"], info["hi"],
                     status, note, source)


def _parse_segment(segment):
    """Return (LabResult | None, skip_reason | None) for one cleaned line."""
    original = segment
    prefix = PREFIX.match(segment)
    if prefix:  # "Total WBC Count" -> "WBC Count", unless the prefix is part of the name
        first = find_spans(segment)
        if not first or first[0][0] > 1:
            segment = segment[prefix.end():]
    spans = find_spans(segment)
    lab_spans = [s for s in spans if BY_NAME[s[2]].is_lab]
    if lab_spans and lab_spans[0][0] <= 1:
        start, end, name = lab_spans[0]
        # "Total Cholesterol / HDL Ratio" and similar are different measurements
        if re.match(r"\s*(?:/|:)?\s*(?:[A-Za-z\-]+\s*){0,3}\bratio\b", segment[end:], re.I):
            return None, "Ratios are not extracted."
        pos = end + QUALIFIER.match(segment[end:]).end()
        # A second name in brackets, e.g. "Hemoglobin (Hb)" or "ALT (SGPT)"
        for s, e, other in lab_spans[1:]:
            if other == name and s <= pos + 1:
                pos = e + QUALIFIER.match(segment[e:].lstrip(")")).end() + (segment[e:e + 1] == ")")
        early = re.match(r"(?:HIGH|LOW|H|L)\b\*?\s*", segment[pos:])  # flag printed before the value
        flag = early.group(0) if early else ""
        pos += len(flag)
        m = re.match(rf"(?P<op><=|>=|<|>)?\s*(?P<val>{NUM})(?![A-Za-z0-9/])", segment[pos:])
        if not m:
            return None, ("Could not locate a clear result value." if any(c.isdigit() for c in segment[end:]) else None)
        tail = segment[pos + m.end():]
        if re.match(r"\s*(?:-|–|—|to\b|,)\s*\d", tail, re.I):
            return None, "The first number looks like part of a range or a differently formatted value."
        if any(BY_NAME[s[2]].is_lab for s in find_spans(tail)):
            return None, "Several tests on one line."
        if re.match(rf"\s*{NUM}(?!\s*(?:-|–|—|to\b|x\s*10|\^|\d))", tail, re.I):
            return None, "Several numbers follow the test name, so the result is ambiguous."
        if any(c.isdigit() for c in _parse_tail(tail)["extra"]):
            return None, "Unexplained numbers on this line, so the result is ambiguous."
        result = _build(name, m.group("op") or "", m.group("val"), f"{tail}  {flag}", original)
        if m.group("op") and not result.reference_range:
            return None, "Only a limit was found, with no result and range."
        if not result.unit and not result.reference_range:
            return None, "A number was found without a unit or reference range."
        if result.note.startswith("Unrecognised") and not result.unit:
            return None, "Line could not be validated."
        return result, None

    # Tests outside the glossary: accept only a fully clean "name value unit range" line
    m = re.match(rf"(?P<name>[A-Za-z][A-Za-z0-9 ()\-,]{{1,40}}?)\s*[:\s]\s+(?P<val>{NUM})(?![A-Za-z0-9/])(?P<tail>.*)$",
                 segment)
    if m and not lab_spans:
        info = _parse_tail(m.group("tail"))
        if info["unit"] and info["range"] and not info["extra"] and not info["note"]:
            return _build(m.group("name").strip(" ,:-"), "", m.group("val"), m.group("tail"), segment), None
    return None, None


def extract_labs(text):
    """Return (list of LabResult dicts, list of skipped lines with reasons)."""
    results, skipped, seen = [], [], set()
    lines = text.splitlines()
    other_sample = False
    for index, raw in enumerate(lines):
        heading = raw.strip()
        if heading and not any(c.isdigit() for c in heading) and len(heading.split()) <= 6:
            if OTHER_SAMPLE.search(heading):
                other_sample = True
            elif heading.isupper() or re.search(r"\b(?:blood|serum|h(?:a)?ematology|lipid|thyroid)\b", heading, re.I):
                other_sample = False
        following = [x for x in lines[index + 1:index + 5] if x.strip()][:3]
        for segment in raw.split(";"):
            segment = _clean(segment)
            if not segment or not any(c.isdigit() for c in segment):
                continue
            result, reason = _parse_segment(segment)
            if result and (other_sample or OTHER_SAMPLE.search(segment)):
                result, reason = None, "Urine and other non-blood sample results are not extracted."
            if result and result.status != UNKNOWN:
                for x in following:  # category bands listed under the result
                    if CATEGORY.search(x) and any(c.isdigit() for c in x) and not _parse_segment(_clean(x))[0]:
                        result.status, result.note = UNKNOWN, "Category bands follow this result; please check them."
            if result:
                key = (result.test.lower(), result.value_text, result.unit.lower(), result.reference_range)
                if key not in seen:
                    seen.add(key)
                    results.append(result.to_dict())
            elif reason:
                skipped.append({"line": segment, "reason": reason})
    return results, skipped
