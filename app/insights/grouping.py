"""Group similar questions with character TF-IDF cosine similarity."""
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity


def group(questions, threshold=0.6):
    """Return lists of positions; each list holds similar questions."""
    if not questions:
        return []
    matrix = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5)).fit_transform(questions)
    scores = cosine_similarity(matrix)
    groups = []
    for i in range(len(questions)):
        home = next((g for g in groups if scores[i, g[0]] >= threshold), None)
        if home:
            home.append(i)
        else:
            groups.append([i])
    return sorted(groups, key=len, reverse=True)
