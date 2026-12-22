import time
import uuid

from flask import Blueprint, abort, flash, redirect, render_template, request, session, url_for
from flask_login import current_user, login_required

from ..extensions import db, limiter
from ..llm.provider import get_ai
from ..models import Chunk, Conversation, Gap, Message, MessageMeta, QueryMetric, Subject, Unit
from .history import history, sync
from ..resources.routes import visible_documents, visible_subject
from ..router.service import route_query
from .service import MODES, answer

bp = Blueprint("chat", __name__)


@bp.route("/chat", methods=["GET", "POST"])
@login_required
@limiter.limit("10 per minute", methods=["POST"])
def chat():
    thread = session.setdefault("thread", uuid.uuid4().hex)
    sync()
    conversation = db.session.scalar(db.select(Conversation).filter_by(thread=thread, user_id=current_user.id))
    history = db.session.scalars(db.select(Message).filter_by(user_id=current_user.id, thread=thread)
                                 .order_by(Message.id)).all()
    documents = visible_documents()
    subject_id = request.values.get("subject", type=int)
    unit_id = request.args.get("unit", type=int)

    def allowed(id):
        item = db.session.get(Subject, id)
        return bool(item) and (current_user.role == "admin" or visible_subject(item))

    # A reload without ?subject= continues the open chat in its own subject.
    if request.method == "GET" and "subject" not in request.args and conversation and conversation.subject_id:
        if allowed(conversation.subject_id):
            subject_id, unit_id = conversation.subject_id, conversation.unit_id
        else:
            conversation, history = None, []  # that course is in another semester
    if subject_id and not allowed(subject_id):
        if request.method == "POST":
            abort(404)
        flash("That course isn't in your selected semester. Change the semester in the sidebar.")
        return redirect(url_for("main.account"))
    if request.method == "POST":
        question = request.form.get("question", "").strip()[:500]
        mode = request.form.get("mode", "normal")
        unit = db.session.get(Unit, request.form.get("unit", 0, type=int))
        unit_id = unit.id if unit and unit.subject_id == subject_id else None
        if question:
            if conversation and conversation.subject_id != subject_id:  # one subject per chat
                thread = session["thread"] = uuid.uuid4().hex
                conversation, history = None, []
            ids = [d.id for d in documents if (not subject_id or d.subject_id == subject_id)
                   and (not unit_id or d.unit_id in (None, unit_id))]
            chunks = db.session.scalars(db.select(Chunk).filter(Chunk.document_id.in_(ids))).all()
            started = time.perf_counter()
            fixed = route_query(question)
            if fixed:
                status, text, found = "predefined", fixed, []
            else:
                status, text, found = answer(question, mode, history, chunks, get_ai())
            sources = [{"n": n, "id": c.document_id, "page": c.page, "title": c.document.title,
                        "subject": c.document.subject.code,
                        "unit": c.document.unit.number if c.document.unit else None,
                        "excerpt": c.text[:220]} for n, c in enumerate(found, 1)]
            message = Message(user_id=current_user.id, thread=thread, question=question,
                              answer=text, status=status, sources=sources)
            db.session.add(message)
            if not conversation:
                conversation = Conversation(thread=thread, user_id=current_user.id,
                                            subject_id=subject_id, title=question[:80])
                db.session.add(conversation)
            conversation.unit_id, conversation.updated_at = unit_id, db.func.now()
            db.session.flush()
            db.session.add(MessageMeta(message_id=message.id, mode=mode if mode in MODES else "normal"))
            db.session.add(QueryMetric(message=message, subject_id=subject_id,
                                       latency_ms=(time.perf_counter() - started) * 1000))
            if status == "not_found":
                db.session.add(Gap(message=message, subject_id=subject_id))
            db.session.commit()
        return redirect(url_for(".chat", subject=subject_id, mode=mode, unit=unit_id))
    if conversation and "subject" in request.args and subject_id != conversation.subject_id:
        history = []  # another subject: show a clean chat
    subjects = sorted({d.subject for d in documents}, key=lambda s: s.code)
    return render_template("chat.html", history=history, subjects=subjects, modes=MODES,
                           subject_id=subject_id, mode=request.args.get("mode"),
                           unit_id=unit_id,
                           study_id=subject_id)


bp.add_url_rule("/history", view_func=history)


@bp.post("/chat/new")
@login_required
def new():
    session.pop("thread", None)
    return redirect(url_for(".chat"))
