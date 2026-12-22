from flask import request
from ..catalog import key, year_of
from ..models import StudentRoll
from datetime import date

from flask_wtf import FlaskForm
from wtforms import DateField, StringField, SubmitField, TextAreaField
from wtforms.validators import DataRequired, Length

from flask import Blueprint, flash, redirect, render_template, url_for
from flask_login import current_user, login_required

from ..auth.access import role_required
from ..auth.forms import ProfileForm
from ..extensions import db
from ..models import Announcement, StudentProfile, User

bp = Blueprint("main", __name__)


@bp.get("/")
def home():
    return render_template("home.html")


@bp.get("/account")
@login_required
def account():
    target = "main.admin" if current_user.role == "admin" else "dashboard.student"
    return redirect(url_for(target))


@bp.route("/student/profile", methods=["GET", "POST"])
@role_required("student")
def profile():
    p, roll = current_user.profile, db.session.get(StudentRoll, current_user.id)
    if request.method == "POST":
        department = request.form.get("department", "").strip()[:80]
        year = request.form.get("year", type=int)
        number = roll.roll_number if roll else request.form.get("roll_number", "").strip().upper()[:20]
        taken = db.session.scalar(db.select(StudentRoll).filter(
            StudentRoll.department == key(department), StudentRoll.roll_number == number,
            StudentRoll.user_id != current_user.id))
        if not department or year not in (1, 2, 3, 4) or (number and taken):
            flash("Check the department and year. The roll number must be free in that department.")
            return redirect(url_for(".profile"))
        if not p:
            p = StudentProfile(user=current_user._get_current_object(), course="BTech", semester=2 * year - 1)
            db.session.add(p)
        elif year_of(p.semester) != year:
            p.semester = 2 * year - 1
        p.department = department
        if roll:
            roll.department = key(department)
        elif number:
            db.session.add(StudentRoll(user_id=current_user.id, department=key(department), roll_number=number))
        db.session.commit()
        flash("Details saved.")
        return redirect(url_for("dashboard.student"))
    return render_template("profile.html", p=p, roll=roll)


@bp.get("/admin")
@role_required("admin")
def admin():
    students = db.select(User).filter_by(role="student")
    total = db.session.scalar(db.select(db.func.count()).select_from(students.subquery()))
    recent = db.session.scalars(students.order_by(User.id.desc()).limit(10)).all()
    return render_template("admin.html", total=total, recent=recent)


class AnnouncementForm(FlaskForm):
    title = StringField("Title", validators=[DataRequired(), Length(max=150)])
    body = TextAreaField("Message", validators=[DataRequired(), Length(max=2000)])
    valid_until = DateField("Show until", validators=[DataRequired()])
    submit = SubmitField("Publish")


@bp.route("/admin/announcements", methods=["GET", "POST"])
@role_required("admin")
def announcements():
    form = AnnouncementForm()
    if form.validate_on_submit():
        item = Announcement()
        form.populate_obj(item)
        db.session.add(item)
        db.session.commit()
        return redirect(url_for(".announcements"))
    rows = db.session.scalars(db.select(Announcement).order_by(Announcement.id.desc())).all()
    return render_template("announcements.html", form=form, rows=rows, today=date.today())


@bp.post("/admin/announcements/<int:id>/delete")
@role_required("admin")
def delete_announcement(id):
    db.session.delete(db.get_or_404(Announcement, id))
    db.session.commit()
    return redirect(url_for(".announcements"))
