from flask import Blueprint, current_app, flash, redirect, render_template, request, url_for
from flask_wtf import FlaskForm
from wtforms import IntegerField, SelectField, StringField, SubmitField, TextAreaField
from wtforms.validators import DataRequired, Length, NumberRange

from ..auth.access import role_required
from ..extensions import db
from ..models import QueryLog, RouterEntry
from ..resources.forms import text
from . import dynamo

bp = Blueprint("router", __name__)


def publish():
    if not dynamo.enabled():
        return
    try:
        dynamo.DynamoKeywordRepository().mirror(db.session.scalars(db.select(RouterEntry)).all())
    except Exception:
        current_app.logger.exception("DynamoDB sync failed")
        flash("Saved locally, but DynamoDB was not updated. Check the service log.")


@bp.cli.command("sync")
def sync():
    """Copy all predefined answers to DynamoDB."""
    rows = db.session.scalars(db.select(RouterEntry)).all()
    dynamo.DynamoKeywordRepository().mirror(rows)
    print(f"Synced {len(rows)} answers to DynamoDB")


class EntryForm(FlaskForm):
    category = text("Category", 50)
    intent = text("Intent name")
    keywords = StringField("Keywords with weights, like: exam date:3, timetable:2",
                           validators=[DataRequired(), Length(max=1000)])
    answer = TextAreaField("Predefined answer", validators=[DataRequired(), Length(max=3000)])
    priority = IntegerField("Priority (higher wins ties)", default=1, validators=[NumberRange(1, 10)])
    status = SelectField("Status", choices=["active", "inactive"])
    submit = SubmitField("Save answer")


@bp.route("/admin/router", methods=["GET", "POST"])
@bp.route("/admin/router/<int:id>", methods=["GET", "POST"])
@role_required("admin")
def manage(id=None):
    entry = db.get_or_404(RouterEntry, id) if id else None
    form = EntryForm(obj=entry)
    question = request.args.get("q", "")[:100]
    if question and not form.is_submitted():  # prefill from a knowledge gap
        form.intent.data = question
        form.keywords.data = question.replace(",", " ").replace(":", " ") + ":3"
    if form.validate_on_submit():
        entry = entry or RouterEntry()
        form.populate_obj(entry)
        db.session.add(entry)
        db.session.commit()
        publish()
        return redirect(url_for(".manage"))
    if id:
        return render_template("form.html", form=form, title="Edit answer")
    count = db.func.count()
    unmatched = db.session.execute(db.select(QueryLog.question, count).filter_by(matched=False)
                                   .group_by(QueryLog.question).order_by(count.desc()).limit(20)).all()
    entries = db.session.scalars(db.select(RouterEntry).order_by(RouterEntry.category)).all()
    return render_template("router.html", form=form, entries=entries, unmatched=unmatched)


@bp.post("/admin/router/<int:id>/delete")
@role_required("admin")
def delete(id):
    db.session.delete(db.get_or_404(RouterEntry, id))
    db.session.commit()
    publish()
    return redirect(url_for(".manage"))
