"""Department + semester -> courses, plus the admin page that manages it."""
import re

from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user

from .auth.access import role_required
from .extensions import db
from .models import CourseInfo, CourseMapping, Department, Subject

bp = Blueprint("catalog", __name__)


def key(name):
    return re.sub(r"[^a-z0-9]", "", (name or "").lower())


def department_for(name):
    found = next((d for d in db.session.scalars(db.select(Department)) if key(d.name) == key(name)), None)
    if not found:
        found = Department(name=name.strip())
        db.session.add(found)
        db.session.flush()
    return found


def sync_catalog():
    """Map any course with no mapping yet, using its own department and semester.
    Deactivated mappings still count, so admin choices are never undone."""
    new = db.session.scalars(db.select(Subject).filter(~Subject.mappings.any())).all()
    for s in new:
        db.session.add(CourseMapping(department=department_for(s.department), subject=s, semester=s.semester))
    if new:
        db.session.commit()


@bp.route("/admin/structure", methods=["GET", "POST"])
@role_required("admin")
def structure():
    sync_catalog()
    if request.method == "POST":
        form = request.form
        if form.get("create"):
            create_course(form)
        elif form.get("edit"):
            edit_course(form)
        elif form.get("toggle"):
            row = db.get_or_404(CourseMapping, form.get("toggle", type=int))
            row.active = not row.active
        elif form.get("name", "").strip():
            department_for(form["name"][:80])
        else:
            dept = db.session.get(Department, form.get("department", 0, type=int))
            item = db.session.get(Subject, form.get("subject", 0, type=int))
            year, semester = form.get("year", 0, type=int), form.get("semester", 0, type=int)
            if dept and item and 1 <= year <= 4 and semester in semesters_of(year):
                values = dict(department_id=dept.id, subject_id=item.id, semester=semester)
                row = db.session.scalar(db.select(CourseMapping).filter_by(**values))
                if row:
                    row.active = True
                else:
                    db.session.add(CourseMapping(**values))
            else:
                flash("Choose a department, a course and a semester.")
        db.session.commit()
        return redirect(url_for(".structure"))
    wanted = select_mappings(request.args.get("department", type=int), request.args.get("semester", type=int))
    return render_template(
        "structure.html", shown=wanted,
        departments=db.session.scalars(db.select(Department).order_by(Department.name)).all(),
        courses=db.session.scalars(db.select(Subject).order_by(Subject.code)).all(),
        mappings=db.session.scalars(db.select(CourseMapping).order_by(
            CourseMapping.department_id, CourseMapping.semester)).all())


def describe(item, text):
    item.info = item.info or CourseInfo()
    item.info.description = text.strip()[:600]


def edit_course(form):
    row = db.get_or_404(CourseMapping, form.get("edit", type=int))
    item, semester = row.subject, form.get("semester", row.semester, type=int)
    code = form.get("code", item.code).strip().upper()[:20] or item.code
    if not 1 <= semester <= 8:
        return flash("Choose a semester from 1 to 8.")
    if db.session.scalar(db.select(Subject).filter(Subject.code == code, Subject.id != item.id)):
        return flash("Another course already uses that code.")
    if db.session.scalar(db.select(CourseMapping).filter(
            CourseMapping.id != row.id, CourseMapping.department_id == row.department_id,
            CourseMapping.subject_id == item.id, CourseMapping.semester == semester)):
        return flash("This course is already assigned to that semester.")
    item.name = form.get("title", "").strip()[:100] or item.name
    item.code, row.semester = code, semester
    describe(item, form.get("description", item.info.description if item.info else ""))


def select_mappings(department, semester):
    query = db.select(CourseMapping).order_by(CourseMapping.department_id, CourseMapping.semester)
    if department:
        query = query.filter_by(department_id=department)
    if semester:
        query = query.filter_by(semester=semester)
    return db.session.scalars(query).all()


@bp.get("/admin/account")
@role_required("admin")
def account():
    return render_template("account.html")


def year_of(semester):
    return (semester + 1) // 2


def semesters_of(year):
    return (2 * year - 1, 2 * year)


@bp.post("/semester")
@role_required("student")
def choose_semester():
    profile = current_user.profile
    semester = request.form.get("semester", type=int)
    if not profile or semester not in semesters_of(year_of(profile.semester)):
        abort(400)
    profile.semester = semester
    db.session.commit()
    return redirect(url_for("dashboard.student"))


def academic():
    """Data for the student sidebar."""
    p = current_user.profile
    if not p:
        return None
    sync_catalog()
    rows = db.session.scalars(db.select(CourseMapping).filter_by(semester=p.semester, active=True))
    courses = [m.subject for m in rows if key(m.department.name) == key(p.department)]
    return {"year": year_of(p.semester), "semester": p.semester, "semesters": semesters_of(year_of(p.semester)),
            "courses": sorted(courses, key=lambda s: s.name)}


def create_course(form):
    dept = db.session.get(Department, form.get("department", 0, type=int))
    year, semester = form.get("year", 0, type=int), form.get("semester", 0, type=int)
    code, name = form.get("code", "").strip().upper()[:20], form.get("title", "").strip()[:120]
    if not (dept and 1 <= year <= 4 and semester in semesters_of(year) and code and name):
        return flash("Fill every field. The semester must belong to the chosen year.")
    if db.session.scalar(db.select(Subject).filter_by(code=code)):
        return flash("That course code exists. Assign it under 'Assign existing course'.")
    item = Subject(code=code, name=name, department=dept.name, course="BTech", semester=semester)
    describe(item, form.get("description", ""))
    db.session.add(CourseMapping(department=dept, subject=item, semester=semester))
