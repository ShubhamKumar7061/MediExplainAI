#Spacy Model Rule-based medical Named Entity Recognition.

import re
from functools import lru_cache

from modules.terminology import TERMS, BY_NAME

NEGATION = re.compile(
    r"\b(no|not|without|negative for|no evidence of|ruled out|denies|absence of|free of)\b[^.;:,]{0,40}$", re.I)
NEGATION_AFTER = re.compile(r"^[^.;:,]{0,25}\b(ruled out|not detected|absent)\b", re.I)


@lru_cache(maxsize=1)
def _spacy_pipeline():
    try:
        import spacy
    except Exception:  # if agar not installed, or an incompatible build
        return None
    nlp = spacy.blank("en")
    ruler = nlp.add_pipe("entity_ruler")
    patterns = []
    for term in TERMS:
        for alias in term.aliases:
            tokens = [{"LOWER": t.text.lower()} for t in nlp.make_doc(alias)]
            patterns.append({"label": "MEDICAL", "pattern": tokens, "id": term.name})
        for abbr in term.abbreviations:
            tokens = [{"ORTH": t.text} for t in nlp.make_doc(abbr)]
            patterns.append({"label": "MEDICAL", "pattern": tokens, "id": term.name})
    ruler.add_patterns(patterns)
    return nlp


@lru_cache(maxsize=1)
def _regex_patterns():
    entries = []
    for term in TERMS:
        for words, flags in ((term.aliases, re.I), (term.abbreviations, 0)):
            for w in words:
                body = r"\s+".join(re.escape(p) for p in w.split())
                entries.append((re.compile(rf"(?<![A-Za-z0-9]){body}(?![A-Za-z0-9])", flags), term.name))
    return entries


def _regex_spans(text):
    found = [(m.start(), m.end(), name) for rx, name in _regex_patterns() for m in rx.finditer(text)]
    found.sort(key=lambda s: (-(s[1] - s[0]), s[0]))  # longest match first
    kept = []
    for s in found:
        if all(s[1] <= k[0] or s[0] >= k[1] for k in kept):
            kept.append(s)
    return sorted(kept)


def find_spans(text):
    """Return non-overlapping (start, end, canonical_name) tuples."""
    nlp = _spacy_pipeline()
    if nlp is None:
        return _regex_spans(text)
    nlp.max_length = max(nlp.max_length, len(text) + 1)
    return [(e.start_char, e.end_char, e.ent_id_) for e in nlp(text).ents]


def engine_name():
    if _spacy_pipeline() is not None:
        return "spaCy EntityRuler (rule-based dictionary matching)"
    return "Regex dictionary matcher (rule-based; spaCy is not available)"


def extract_entities(text):
    """One row per unique term: category, matched text, mention count, context."""
    rows = {}
    for line in text.splitlines():
        line = " ".join(line.split())
        if not line:
            continue
        for start, end, name in find_spans(line):
            negated = bool(NEGATION.search(line[:start]) or NEGATION_AFTER.search(line[end:]))
            row = rows.get(name)
            if row is None:
                left, right = max(0, start - 80), min(len(line), end + 80)
                context = ("…" if left else "") + line[left:right] + ("…" if right < len(line) else "")
                rows[name] = {"term": name, "category": BY_NAME[name].category,
                              "matched_text": line[start:end], "mentions": 1,
                              "context": context, "negated": negated}
            else:
                row["mentions"] += 1
                row["negated"] = row["negated"] and negated  # negated only if every mention is
    return list(rows.values())
