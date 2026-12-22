"""Retrieval behind one function signature, so an embedding retriever can replace it."""
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import linear_kernel


def rank(query, chunks, limit=5, minimum=0.05):
    """Return [(score, chunk)], best first. Pass only chunks the user may see."""
    if not query.strip() or not chunks:
        return []
    vectorizer = TfidfVectorizer(stop_words="english", ngram_range=(1, 2), sublinear_tf=True)
    try:
        matrix = vectorizer.fit_transform(
            f"{c.document.title} {c.document.subject.name} {c.text}" for c in chunks)
    except ValueError:  # nothing but common words
        return []
    scores = linear_kernel(vectorizer.transform([query]), matrix)[0]
    ranked = sorted(zip(scores.tolist(), chunks), key=lambda pair: pair[0], reverse=True)
    return [pair for pair in ranked[:limit] if pair[0] >= minimum]
