from datetime import date

from flask import Blueprint, abort, current_app, flash, redirect, render_template, request, send_file, url_for
from flask_login import current_user, login_required

from ..auth.access import role_required
from ..chat.service import embed_missing
from ..llm.provider import LLMError, get_ai
from ..catalog import sync_catalog
from ..extensions import db
from ..models import Chunk, Document, DocumentExpiry, DocumentView, Subject, Unit
from ..retrieval.ingest import process
from ..retrieval.search import rank
from ..storage import LocalStorage
from .forms import DocumentForm, UnitForm

bp = Blueprint("resources", __name__)


def storage():
    return LocalStorage(current_app.config["UPLOAD_FOLDER"])


def same(a, b):
    """'B.Tech', 'btech' and 'B Tech' count as the same."""
    return [c for c in a.lower() if c.isalnum()] == [c for c in b.lower() if c.isalnum()]


def expired(document):
    return bool(document.expiry and document.expiry.valid_until < date.today())


def visible_subject(s):
    """Visible only if mapped to the student's department and current semester."""
    p = current_user.profile
    if not p:
        return False
    sync_catalog()
    return any(m.active and m.semester == p.semester and same(m.department.name, p.department)
               for m in s.mappings)


def visible_to_student(document):
    return bool(document.active and not expired(document) and visible_subject(document.subject))


def index(document):
    """Extract, chunk and embed one document. Upload still succeeds if Ollama is off."""
    process(document, storage().path(document.stored_name))
    db.session.commit()
    ai = get_ai()
    if ai:
        try:
            embed_missing(document.chunks, ai)
        except LLMError as error:
            current_app.logger.warning("Embedding failed: %s", error)
            flash("Saved, but embeddings are pending. Start Ollama, then click Reprocess.")


def visible_documents():
    return [d for d in db.session.scalars(db.select(Document).filter_by(active=True))
            if (current_user.role == "admin" and not expired(d)) or visible_to_student(d)]


@bp.get("/admin/subjects")
@role_required("admin")
def subjects():
    sync_catalog()
    rows = db.session.scalars(db.select(Subject).order_by(Subject.code)).all()
    return render_template("subjects.html", unit_form=UnitForm(), subjects=rows)


@bp.post("/admin/subjects/<int:id>/units")
@role_required("admin")
def add_unit(id):
    subject, form = db.get_or_404(Subject, id), UnitForm()
    if form.validate_on_submit() and form.number.data not in [u.number for u in subject.units]:
        subject.units.append(Unit(number=form.number.data, title=form.title.data))
        db.session.commit()
    else:
        flash("Unit not added. Use a new number from 1 to 20 and a title.")
    return redirect(url_for(".subjects"))


@bp.post("/admin/<any(subject, unit):kind>/<int:id>/delete")
@role_required("admin")
def remove(kind, id):
    item = db.get_or_404(Subject if kind == "subject" else Unit, id)
    if item.documents:
        flash("Delete or move its documents first.")
    else:
        db.session.delete(item)
        db.session.commit()
    return redirect(url_for(".subjects"))


@bp.get("/documents")
@login_required
def documents():
    rows = db.session.scalars(db.select(Document).order_by(Document.id.desc())).all()
    if current_user.role != "admin":
        rows = [d for d in rows if visible_to_student(d)]
    return render_template("documents.html", documents=rows)


@bp.route("/admin/documents/new", methods=["GET", "POST"])
@bp.route("/admin/documents/<int:id>", methods=["GET", "POST"])
@role_required("admin")
def edit(id=None):
    document = db.get_or_404(Document, id) if id else None
    form = DocumentForm(obj=document)
    choices = []
    for s in db.session.scalars(db.select(Subject).order_by(Subject.code)):
        choices.append((f"{s.id}:0", f"{s.code} {s.name} (whole subject)"))
        choices += [(f"{s.id}:{u.id}", f"{s.code} unit {u.number}: {u.title}") for u in s.units]
    if not choices:
        flash("Add a subject before uploading.")
        return redirect(url_for(".subjects"))
    form.place.choices = choices
    if document and not form.is_submitted():
        form.place.data = f"{document.subject_id}:{document.unit_id or 0}"
        form.valid_until.data = document.expiry.valid_until if document.expiry else None
    if form.validate_on_submit():
        if not document and not form.file.data:
            form.file.errors = ["Choose a PDF file."]
        else:
            old = None
            if form.file.data:
                new_name = storage().save(form.file.data)
                if document:
                    old, document.version = document.stored_name, document.version + 1
                else:
                    document = Document()
                    db.session.add(document)
                document.stored_name = new_name
            subject_id, unit_id = map(int, form.place.data.split(":"))
            document.subject_id, document.unit_id = subject_id, unit_id or None
            for field in ("title", "doc_type", "academic_year"):
                setattr(document, field, getattr(form, field).data.strip())
            if not form.valid_until.data:
                document.expiry = None
            else:
                document.expiry = document.expiry or DocumentExpiry()
                document.expiry.valid_until = form.valid_until.data
            db.session.flush()
            index(document)
            if old:
                storage().delete(old)
            flash("Document saved.")
            return redirect(url_for(".documents"))
    return render_template("form.html", form=form, title="Edit document" if id else "Upload document")


@bp.post("/admin/documents/<int:id>/<any(toggle, delete, reprocess):action>")
@role_required("admin")
def change(id, action):
    document = db.get_or_404(Document, id)
    name = document.stored_name
    if action == "toggle":
        document.active = not document.active
    elif action == "reprocess":
        index(document)
    else:
        db.session.delete(document)
    db.session.commit()
    if action == "delete":
        storage().delete(name)
    return redirect(url_for(".documents"))


@bp.get("/documents/<int:id>/file")
@login_required
def download(id):
    document = db.get_or_404(Document, id)
    if current_user.role != "admin" and not visible_to_student(document):
        abort(404)
    if current_user.role == "student":
        db.session.add(DocumentView(document=document))
        db.session.commit()
    return send_file(storage().path(document.stored_name), mimetype="application/pdf",
                     download_name=f"document-{id}.pdf")


@bp.get("/search")
@login_required
def search():
    query = request.args.get("q", "").strip()[:300]
    subject_id = request.args.get("subject", type=int)
    documents = visible_documents()
    subjects = sorted({d.subject for d in documents}, key=lambda s: s.code)
    ids = [d.id for d in documents if not subject_id or d.subject_id == subject_id]
    chunks = db.session.scalars(db.select(Chunk).filter(Chunk.document_id.in_(ids))).all()
    return render_template("search.html", query=query, subject_id=subject_id,
                           subjects=subjects, results=rank(query, chunks))
