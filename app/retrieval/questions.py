"""Pull numbered questions out of a question paper's page text."""
import re

START = re.compile(r"^\s*(?:Q\.?\s*)?(?:\d{1,2}\s*[.):]|\(?[a-h]\))\s*(?:\(?[a-h]\)\s*)?", re.I)
MARKS = re.compile(r"\s*[\[(]\s*\d+\s*(?:m|marks?)?\s*[\])]\s*$", re.I)


def extract_questions(page_text):
    found, current = [], None
    for line in page_text.splitlines():
        marker = START.match(line)
        if marker:
            found.append(current)
            current = line[marker.end():].strip()
        elif current is not None and line.strip():
            current += " " + line.strip()
    found.append(current)
    cleaned = (MARKS.sub("", q).strip() for q in found if q)
    return [q[:600] for q in cleaned if len(q.split()) >= 3]
