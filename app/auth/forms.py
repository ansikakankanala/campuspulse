from wtforms import SelectField, StringField
from wtforms.validators import DataRequired, Regexp
from flask_wtf import FlaskForm
from wtforms import EmailField, PasswordField, SelectField, StringField, SubmitField
from wtforms.validators import DataRequired, Email, EqualTo, Length


def strip(value):
    return value.strip() if value else value


class LoginForm(FlaskForm):
    email = EmailField("College email", validators=[DataRequired(), Length(max=254)])
    password = PasswordField("Password", validators=[DataRequired(), Length(max=128)])
    submit = SubmitField("Log in")


class ProfileForm(FlaskForm):
    department = StringField("Department", filters=[strip], validators=[DataRequired(), Length(max=100)])
    course = StringField("Course", filters=[strip], validators=[DataRequired(), Length(max=100)])
    semester = SelectField("Semester", coerce=int, choices=[(n, str(n)) for n in range(1, 9)])
    submit = SubmitField("Save details")


class RegisterForm(ProfileForm):
    semester = None
    year = SelectField("Academic year", coerce=int, choices=[(1, "1st Year"), (2, "2nd Year"), (3, "3rd Year"), (4, "4th Year")])
    course = None  # not asked at sign-up; can be changed on the Profile page
    roll_number = StringField("Roll number", validators=[
        DataRequired(), Regexp(r"^\s*[A-Za-z0-9/-]{3,20}\s*$", message="Use 3 to 20 letters, digits, - or /.")])
    name = StringField("Full name", filters=[strip], validators=[DataRequired(), Length(max=100)])
    email = EmailField("College email", filters=[strip], validators=[DataRequired(), Email(), Length(max=254)])
    password = PasswordField("Password (8 or more characters)", validators=[DataRequired(), Length(min=8, max=128)])
    confirm = PasswordField("Confirm password", validators=[DataRequired(), EqualTo("password", "Passwords do not match.")])
    submit = SubmitField("Create account")
