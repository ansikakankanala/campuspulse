"""Saved conversations: backfill and search."""
from datetime import datetime

from flask import render_template, request
from flask_login import current_user, login_required

from ..extensions import db
from ..models import Conversation, Message, QueryMetric, Subject


def sync():
    """Give chats saved before this upgrade a Conversation row. Safe to repeat."""
    known = db.select(Conversation.thread)
    rows = db.session.scalars(db.select(Message).filter(
        Message.user_id == current_user.id, Message.thread.not_in(known)).order_by(Message.id)).all()
    threads = {}
    for m in rows:
        threads.setdefault(m.thread, []).append(m)
    for thread, messages in threads.items():
        metric = db.session.get(QueryMetric, messages[-1].id)
        db.session.add(Conversation(thread=thread, user_id=current_user.id, title=messages[0].question[:80],
                                    subject_id=metric.subject_id if metric else None,
                                    updated_at=messages[-1].created_at))
    db.session.commit()


@login_required
def history():
    sync()
    q = request.args.get("q", "").strip()[:100]
    subject_id = request.args.get("subject", type=int)
    unit_id = request.args.get("unit", type=int)
    since = request.args.get("since", type=lambda v: datetime.strptime(v, "%Y-%m-%d"))
    query = db.select(Conversation).filter(Conversation.user_id == current_user.id)
    if subject_id:
        query = query.filter(Conversation.subject_id == subject_id)
    if unit_id:
        query = query.filter(Conversation.unit_id == unit_id)
    if since:
        query = query.filter(Conversation.updated_at >= since)
    match = db.or_(Message.question.contains(q, autoescape=True), Message.answer.contains(q, autoescape=True))
    if q:
        query = query.filter(Conversation.thread.in_(
            db.select(Message.thread).filter(Message.user_id == current_user.id, match)))
    page = db.paginate(query.order_by(Conversation.updated_at.desc()), per_page=20, error_out=False)
    rows = []
    for c in page.items:
        mine = db.select(Message).filter_by(user_id=current_user.id, thread=c.thread).order_by(Message.id.desc())
        last = db.session.scalar(mine.limit(1))
        hit = db.session.scalar(mine.filter(match).limit(1)) if q else last
        text = hit.question if not q or q.lower() in hit.question.lower() else hit.answer
        start = max(text.lower().find(q.lower()) - 40, 0)
        rows.append((c, last, db.session.get(Subject, c.subject_id) if c.subject_id else None,
                     text[start:start + 160]))
    return render_template("history.html", rows=rows, page=page, q=q, subject_id=subject_id,
                           subjects=db.session.scalars(db.select(Subject).join(
                               Conversation, Conversation.subject_id == Subject.id)
                               .filter(Conversation.user_id == current_user.id).distinct()).all(),
                           unit_id=unit_id)
