"""Student dashboard, subject pages and reopening an earlier chat."""
import time
from datetime import date, timedelta

from flask import Blueprint, abort, redirect, render_template, request, session, url_for
from flask_login import current_user

from ..auth.access import role_required
from ..catalog import sync_catalog
from ..extensions import db
from ..models import Announcement, Message, QueryMetric, StudentRoll, StudyPulse, StudyTime, Subject
from ..resources.routes import visible_documents, visible_subject

bp = Blueprint("dashboard", __name__)
TIPS = ["One unit at a time is enough.", "Explain it in your own words to check you know it.",
        "Try a past question before reading the answer.", "Short daily revision beats one long night."]


def conversations():
    """Latest message of each of this student's chats, newest first, with its subject."""
    rows = db.session.execute(
        db.select(Message, QueryMetric.subject_id)
        .outerjoin(QueryMetric, QueryMetric.message_id == Message.id)
        .filter(Message.user_id == current_user.id).order_by(Message.id.desc()))
    latest = {}
    for message, subject_id in rows:
        latest.setdefault(message.thread, (message, db.session.get(Subject, subject_id) if subject_id else None))
    return list(latest.values())


@bp.get("/student")
@role_required("student")
def student():
    subjects = [s for s in db.session.scalars(db.select(Subject).order_by(Subject.code)) if visible_subject(s)]
    documents = sorted(visible_documents(), key=lambda d: d.id, reverse=True)
    chats = conversations()
    asked = db.session.scalar(db.select(db.func.count(Message.id)).filter(Message.user_id == current_user.id))
    notices = db.session.scalars(db.select(Announcement).filter(Announcement.valid_until >= date.today())
                                 .order_by(Announcement.id.desc())).all()
    return render_template(
        "student.html", tip=TIPS[date.today().toordinal() % len(TIPS)], subjects=subjects, documents=documents,
        papers=[d for d in documents if d.doc_type == "Question paper"][:3],
        recent=[d for d in documents if d.doc_type != "Question paper"][:3],
        chats=chats[:5], chat_count=len(chats), asked=asked, announcements=notices)


@bp.get("/subjects/<int:id>")
@role_required("student")
def subject(id):
    item = db.get_or_404(Subject, id)
    if not visible_subject(item):
        abort(404)
    seconds = db.session.scalar(db.select(db.func.sum(StudyTime.seconds)).filter(
        StudyTime.user_id == current_user.id, StudyTime.subject_id == id)) or 0
    asked = db.session.scalar(db.select(db.func.count(QueryMetric.message_id)).join(Message).filter(
        Message.user_id == current_user.id, QueryMetric.subject_id == id))
    return render_template("subject.html", subject=item, minutes=seconds // 60, asked=asked,
                           documents=[d for d in visible_documents() if d.subject_id == id],
                           chats=[c for c in conversations() if c[1] and c[1].id == id])


@bp.post("/chat/resume/<int:id>")
@role_required("student")
def resume(id):
    message = db.get_or_404(Message, id)
    if message.user_id != current_user.id:
        abort(404)
    session["thread"] = message.thread
    metric = db.session.get(QueryMetric, id)
    return redirect(url_for("chat.chat", subject=metric.subject_id if metric else None))


@bp.post("/study/pulse/<int:id>")
@role_required("student")
def pulse(id):
    """The page calls this every 30 seconds while visible and in use."""
    if not visible_subject(db.get_or_404(Subject, id)):
        abort(404)
    now = time.time()
    last = db.session.get(StudyPulse, current_user.id)
    gap = now - last.last_seen if last else 0
    if not last:
        last = StudyPulse(user_id=current_user.id)
        db.session.add(last)
    last.last_seen = now
    if 0 < gap <= 45:  # a longer gap means the student was away
        key = (current_user.id, id, date.today())
        row = db.session.get(StudyTime, key)
        if not row:
            row = StudyTime(user_id=key[0], subject_id=id, day=key[2], seconds=0)
            db.session.add(row)
        row.seconds += round(gap)
    db.session.commit()
    return "", 204


@bp.get("/study")
@role_required("student")
def study():
    rows = db.session.scalars(db.select(StudyTime).filter_by(user_id=current_user.id)).all()
    by_subject, by_day = {}, {date.today() - timedelta(days=n): 0 for n in range(6, -1, -1)}
    for r in rows:
        item = db.session.get(Subject, r.subject_id)
        name = item.name if item else "Removed subject"
        by_subject[name] = by_subject.get(name, 0) + r.seconds
        if r.day in by_day:
            by_day[r.day] += r.seconds
    asked = {}
    for subject_id, count in db.session.execute(db.select(QueryMetric.subject_id, db.func.count())
            .join(Message, Message.id == QueryMetric.message_id)
            .filter(Message.user_id == current_user.id).group_by(QueryMetric.subject_id)):
        item = db.session.get(Subject, subject_id) if subject_id else None
        asked[item.name if item else "General"] = count
    return render_template("study.html", asked=list(asked.items()), total=sum(r.seconds for r in rows), chats=conversations()[:10],
                           subjects=sorted(by_subject.items(), key=lambda p: p[1], reverse=True),
                           days=[(d.strftime("%a %d %b"), s) for d, s in by_day.items()])


@bp.get("/courses")
@role_required("student")
def courses():
    sync_catalog()
    mine = [s for s in db.session.scalars(db.select(Subject).order_by(Subject.code)) if visible_subject(s)]
    return render_template("courses.html", courses=mine, documents=visible_documents(),
                           roll=db.session.get(StudentRoll, current_user.id))
