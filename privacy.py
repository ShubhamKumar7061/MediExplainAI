import re

# Labels that are unambiguous enough to be followed by a colon OR a column gap
STRONG = (
    r"patient\s*name|patient\s*id|uhid(?:\s*(?:no|id))?\.?|date\s*of\s*birth|d\.o\.b\.?|dob|"
    r"(?:mr|mrn|ip|op|sid|visit|lab|sample|bill|accession|reg(?:istration)?)\.?\s*(?:no|id|number)\.?"
)
LABELS = (
    STRONG + r"|patient|name|father'?s?\s*name|mother'?s?\s*name|guardian|[swdc]/o|"
    r"referred\s*by|ref\.?\s*by|referring\s*(?:doctor|physician)|consultant|doctor|pathologist|"
    r"verified\s*by|signed\s*by|reported\s*by|(?:sample\s*)?collected\s*at|"
    r"address|phone|ph\.?(?=\s*:\s*\+?[\d ()-]{6})|tel\.?|mob\.?|mobile|contact(?:\s*no\.?)?|e-?mail|"
    r"mrn|barcode|pan|aadh?aa?r(?:\s*(?:no|number))?\.?|abha(?:\s*(?:id|no|number))?\.?|passport|"
    r"insurance\s*(?:id|no)\.?"
)
# A value ends at a pipe, the line end, or a column gap followed by another header field
END = r"(?=[ \t]{2,}(?:age|sex|gender|date|report|patient|ref|uhid|lab|sample|mob|phone)\b|\||$)"
FIELD = re.compile(
    rf"(?im)(?<![A-Za-z])(?P<label>(?:{LABELS}))[ \t]*(?:[:#]|[ \t]-[ \t])[ \t]*(?P<value>.*?){END}")
GAP_FIELD = re.compile(rf"(?im)(?<![A-Za-z])(?P<label>(?:{STRONG}))[ \t]{{2,}}(?P<value>[^ \t:].*?){END}")
# "Lab No. 0123456" / "DOB 12-05-1980": strong label, one space, then a code containing digits
CODE_FIELD = re.compile(
    rf"(?im)(?<![A-Za-z])(?P<label>(?:{STRONG}))[ \t]+(?P<value>(?=[A-Z/.-]{{0,6}}\d)[A-Z0-9/.-]+)")
NEXT_LINE = re.compile(rf"(?im)(?P<label>(?<![A-Za-z])(?:patient\s*name|address)[ \t]*:?)[ \t]*\n(?P<value>[^\n:]+)$")
ADDRESS = re.compile(r"(?im)^(?P<head>[ \t]*address[ \t]*:.*)(?P<more>(?:\n(?![^\n]*:)[^\n]*,[^\n]*)+)")
TITLED = re.compile(
    r"(?<![A-Za-z])(?i:dr|mr|mrs|ms|miss|shri|smt)(?:\.[ \t]*|[ \t]+)"
    r"(?!(?:No|NO|Id|ID|Number)\b)(?P<name>[A-Z][A-Za-z.'-]*(?:[ \t][A-Z][A-Za-z.'-]*){0,3})")
PATTERNS = [
    (re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+"), "[EMAIL]"),
    (re.compile(r"(?<!\d)\d{4}[ -]\d{4}[ -]\d{4}(?:[ -]\d{2,4})?(?!\d)"), "[ID]"),
    (re.compile(r"\b[A-Z]{5}\d{4}[A-Z]\b"), "[ID]"),
    (re.compile(r"(?<![\d.,])(?:\+?91[ -]?|0)?[6-9]\d{4}[ -]?\d{5}(?![\d.,])"), "[PHONE]"),
    (re.compile(r"(?<![\d.,])0\d{2,4}[ -]\d{6,8}(?![\d.,])"), "[PHONE]"),
    (re.compile(r"(?<![\d.,])\+\d[\d ()-]{8,16}\d(?!\d)"), "[PHONE]"),
    (re.compile(r"(?<![\d.])\(?\d{3}\)?[ -]\d{3}[ -]\d{4}(?![\d.])"), "[PHONE]"),
    (re.compile(r"(?<!\d)\d{10,}(?!\d)"), "[ID]"),
    (re.compile(r"(?m)^.*[A-Za-z][ \t]*[-–,][ \t]*[1-9]\d{2}[ ]?\d{3}[ \t.]*$"), "[ADDRESS]"),
]
NOT_NAMES = {"mrs", "miss", "shri", "smt", "male", "female", "age", "sex", "years", "redacted"}


def redact(text):
    """Return (redacted_text, number_of_replacements)."""
    names, count = [], 0

    def remember(value):
        names.extend(p for p in re.findall(r"[A-Za-z]{3,}", value) if p.lower() not in NOT_NAMES)

    def field(m):
        value = m.group("value").strip()
        if not value:
            return m.group(0)
        if re.fullmatch(r"(?i)patient\s*name|patient|name", m.group("label").strip(" :")):
            remember(value)
        return f"{m.group('label').rstrip(' :')}: [REDACTED]"

    def titled(m):
        if not m.group(0).lower().startswith("dr"):
            remember(m.group("name"))
        return "[NAME]"

    for m in TITLED.finditer(text):  # learn patient names before fields are blanked
        if not m.group(0).lower().startswith("dr"):
            remember(m.group("name"))
    out, n = ADDRESS.subn(lambda m: m.group("head"), text)
    count += n
    for rx in (NEXT_LINE, FIELD, GAP_FIELD, CODE_FIELD):
        out, n = rx.subn(field, out)
        count += n
    out, n = TITLED.subn(titled, out)
    count += n
    for rx, tag in PATTERNS:
        out, n = rx.subn(tag, out)
        count += n
    for part in set(names):  # remove the patient's name where it appears elsewhere
        out, n = re.subn(rf"(?i)(?<![A-Za-z]){re.escape(part)}(?![A-Za-z])", "[NAME]", out)
        count += n
    return out, count
