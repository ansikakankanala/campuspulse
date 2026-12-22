"""Numbers for the faculty dashboard. Only student activity is counted."""
from collections import Counter
from datetime import date, timedelta

from ..extensions import db
from ..models import Document, DocumentView, Feedback, Message, QueryMetric, Subject, User
from .grouping import group


def summary(today=None):
    today = today or date.today()
    messages = db.session.scalars(db.select(Message).join(User, User.id == Message.user_id)
                                  .filter(User.role == "student").order_by(Message.id)).all()
    ids = {m.id for m in messages}
    metrics = {q.message_id: q for q in db.session.scalars(db.select(QueryMetric)) if q.message_id in ids}
    status = Counter(m.status for m in messages)
    codes = {s.id: s.code for s in db.session.scalars(db.select(Subject))}
    subjects = Counter()
    for m in messages:
        metric = metrics.get(m.id)
        chosen = codes.get(metric.subject_id) if metric else None
        subjects[chosen or (m.sources[0]["subject"] if m.sources else "Not specified")] += 1
    days = [today - timedelta(days=n) for n in range(13, -1, -1)]
    per_day = Counter(m.created_at.date() for m in messages)
    recent = [m.question for m in messages[-200:]]
    views = db.session.execute(
        db.select(Document.title, db.func.count(DocumentView.id)).join(DocumentView)
        .group_by(Document.id).order_by(db.func.count(DocumentView.id).desc()).limit(5)).all()
    cited = Counter(s["title"] for m in messages for s in m.sources)
    votes = [f.helpful for f in db.session.scalars(db.select(Feedback)) if f.message_id in ids]
    times = [q.latency_ms for q in metrics.values()]
    return {
        "totals": {"Student questions": len(messages), "Keyword router matches": status["predefined"],
                   "Document answers": status["answered"], "Unanswered": status["not_found"],
                   "AI unavailable": status["unavailable"], "No sourced answer": status["unverified"], "Helpful votes": sum(votes),
                   "Not helpful votes": len(votes) - sum(votes),
                   "Average response (seconds)": round(sum(times) / len(times) / 1000, 2) if times else "No data"},
        "trend": {"labels": [d.strftime("%d %b") for d in days], "values": [per_day[d] for d in days]},
        "subjects": {"labels": list(subjects), "values": list(subjects.values())},
        "topics": [(recent[g[0]], len(g)) for g in group(recent)[:8]],
        "views": [tuple(row) for row in views],
        "cited": cited.most_common(5),
    }
