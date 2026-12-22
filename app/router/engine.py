"""Pure Python, no Flask or AWS, so Lambda can reuse it unchanged."""
import re


def normalize(text):
    return " ".join(re.sub(r"[^\w\s]", " ", text.lower()).split())


def parse_keywords(text):
    """'exam date:3, timetable' -> [('exam date', 3), ('timetable', 2)]"""
    pairs = []
    for item in text.split(","):
        word, _, weight = item.partition(":")
        if normalize(word):
            pairs.append((normalize(word), int(weight) if weight.strip().isdigit() else 2))
    return pairs


def match(question, entries, minimum=0.5):
    """Return [(confidence, entry)], best first. Multi-word phrases earn 1 bonus point."""
    text = f" {normalize(question)} "
    scored = []
    for entry in entries:
        score = sum(w + (" " in k) for k, w in parse_keywords(entry["keywords"]) if f" {k} " in text)
        if score and score / (score + 2) >= minimum:
            scored.append((score, entry["priority"], entry))
    scored.sort(key=lambda s: s[:2], reverse=True)
    # Ambiguity rule: drop matches far weaker than the best; keep at most three.
    return [(s / (s + 2), e) for s, _, e in scored[:3] if s >= 0.6 * scored[0][0]]


def route(question, entries, minimum=0.5):
    """Every sentence must match, otherwise return [] so nothing is silently ignored."""
    found = []
    for part in filter(normalize, re.split(r"[?;.!]", question)):
        results = match(part, entries, minimum)
        if not results:
            return []
        found += [r for r in results if r[1]["id"] not in [f[1]["id"] for f in found]]
    return found
