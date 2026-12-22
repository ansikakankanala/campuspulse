from flask import Blueprint, abort, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from ..auth.access import role_required
from ..extensions import db
from ..models import Feedback, Gap, Message, PaperQuestion, Subject, Unit
from ..resources.routes import visible_documents
from .analytics import summary
from .grouping import group

bp = Blueprint("insights", __name__)


@bp.post("/messages/<int:id>/feedback")
@login_required
def feedback(id):
    message = db.get_or_404(Message, id)
    value = request.form.get("helpful")
    if message.user_id != current_user.id or value not in ("yes", "no"):
        abort(404)
    record = message.feedback or Feedback(message=message)
    record.helpful = value == "yes"
    db.session.add(record)
    db.session.commit()
    return redirect(url_for("chat.chat") + f"#m{id}")


@bp.get("/admin/gaps")
@role_required("admin")
def gaps():
    rows = db.session.scalars(db.select(Gap).filter_by(reviewed=False).order_by(Gap.message_id)).all()
    groups = []
    for subject_id in {r.subject_id for r in rows}:  # never merge different subjects
        same = [r for r in rows if r.subject_id == subject_id]
        subject = db.session.get(Subject, subject_id) if subject_id else None
        for positions in group([r.message.question for r in same]):
            members = [same[i] for i in positions]
            groups.append({"question": members[0].message.question, "count": len(members),
                           "subject": subject.code if subject else "All subjects",
                           "ids": ",".join(str(m.message_id) for m in members)})
    groups.sort(key=lambda g: g["count"], reverse=True)
    votes = db.session.scalars(db.select(Feedback)).all()
    return render_template("gaps.html", groups=groups, helpful=sum(v.helpful for v in votes),
                           unhelpful=[v.message.question for v in votes if not v.helpful])


@bp.post("/admin/gaps/reviewed")
@role_required("admin")
def reviewed():
    ids = [int(i) for i in request.form.get("ids", "").split(",") if i.isdigit()]
    for gap in db.session.scalars(db.select(Gap).filter(Gap.message_id.in_(ids))):
        gap.reviewed = True
    db.session.commit()
    return redirect(url_for(".gaps"))


@bp.get("/questions")
@login_required
def questions():
    subject_id = request.args.get("subject", type=int)
    unit = db.session.get(Unit, request.args.get("unit", 0, type=int))
    topic = request.args.get("topic", "").strip()[:100]
    documents = visible_documents()
    ids = [d.id for d in documents if not subject_id or d.subject_id == subject_id]
    rows = db.session.scalars(db.select(PaperQuestion).filter(PaperQuestion.document_id.in_(ids))).all()
    if unit:  # papers rarely label units, so match words from the unit title
        words = [w for w in unit.title.lower().split() if len(w) > 3] or [unit.title.lower()]
        rows = [q for q in rows if q.document.subject_id == unit.subject_id
                and any(w in q.text.lower() for w in words)]
    rows = [q for q in rows if topic.lower() in q.text.lower()]
    rows.sort(key=lambda q: q.document.academic_year, reverse=True)
    years = [q.document.academic_year for q in rows]
    repeated = []
    for subject in {q.document.subject_id for q in rows}:
        same = [q for q in rows if q.document.subject_id == subject]
        for positions in group([q.text for q in same], 0.7):
            members = [same[i] for i in positions]
            papers = len({q.document_id for q in members})
            if papers > 1:
                repeated.append({"text": members[0].text, "papers": papers,
                                 "years": sorted({q.document.academic_year for q in members})})
    repeated.sort(key=lambda r: len(r["years"]), reverse=True)
    subjects = sorted({d.subject for d in documents}, key=lambda s: s.code)
    return render_template("questions.html", rows=rows, repeated=repeated, subjects=subjects,
                           counts=sorted((y, years.count(y)) for y in set(years)),
                           subject_id=subject_id, unit_id=unit.id if unit else None, topic=topic)


@bp.get("/admin/analytics")
@role_required("admin")
def analytics():
    return render_template("analytics.html", data=summary())
