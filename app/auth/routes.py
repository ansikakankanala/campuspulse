from ..catalog import key
from ..models import StudentRoll
from flask import Blueprint, flash, redirect, render_template, url_for
from flask_login import current_user, login_required, login_user, logout_user

from ..extensions import db, limiter
from ..models import StudentProfile, User
from .forms import LoginForm, RegisterForm

bp = Blueprint("auth", __name__)


@bp.route("/login", methods=["GET", "POST"])
@limiter.limit("5 per minute", methods=["POST"])
def login():
    form = LoginForm()
    if form.validate_on_submit():
        email = form.email.data.strip().lower()
        user = db.session.scalar(db.select(User).filter_by(email=email))
        if user and user.check_password(form.password.data):
            login_user(user)
            return redirect(url_for("main.account"))
        flash("Email or password is incorrect.")
    return render_template("auth.html", form=form, title="Log in")


@bp.post("/logout")
@login_required
def logout():
    logout_user()
    return redirect(url_for("main.home"))


@bp.route("/register", methods=["GET", "POST"])
@limiter.limit("5 per minute", methods=["POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for("main.account"))
    form = RegisterForm()
    if form.validate_on_submit():
        dept, roll = key(form.department.data), form.roll_number.data.strip().upper()
        if (db.session.scalar(db.select(StudentRoll).filter_by(department=dept, roll_number=roll))
                and not db.session.scalar(db.select(User).filter_by(email=form.email.data.lower()))):
            form.roll_number.errors = ["This roll number is already registered in this department."]
            return render_template("auth.html", form=form, title="Create a student account")
        email = form.email.data.lower()
        if db.session.scalar(db.select(User).filter_by(email=email)):
            form.email.errors.append("This email is already registered.")
        else:
            # The role is fixed here. Admins are created only from the terminal.
            user = User(email=email, name=form.name.data, role="student")
            user.set_password(form.password.data)
            user.profile = StudentProfile(department=form.department.data,
                                          course="BTech", semester=2 * form.year.data - 1)
            db.session.add(user)
            db.session.flush()
            db.session.add(StudentRoll(user_id=user.id, department=dept, roll_number=roll))
            db.session.commit()
            login_user(user)
            return redirect(url_for("main.account"))
    return render_template("auth.html", form=form, title="Create a student account")
