from flask_wtf import FlaskForm
from flask_wtf.file import FileAllowed, FileField
from wtforms import DateField, IntegerField, SelectField, StringField, SubmitField
from wtforms.validators import Optional, DataRequired, Length, NumberRange, Regexp, ValidationError

from ..auth.forms import ProfileForm, strip

TYPES = ["Lecture notes", "Question paper", "Syllabus", "Course material", "Reference"]


def text(label, size=100):
    return StringField(label, filters=[strip], validators=[DataRequired(), Length(max=size)])


class SubjectForm(ProfileForm):
    code = text("Subject code", 20)
    name = text("Subject name")
    submit = SubmitField("Add subject")


class UnitForm(FlaskForm):
    number = IntegerField("Unit number", validators=[DataRequired(), NumberRange(1, 20)])
    title = text("Unit title")


class DocumentForm(FlaskForm):
    title = text("Title", 150)
    place = SelectField("Subject and unit")
    doc_type = SelectField("Document type", choices=TYPES)
    academic_year = StringField("Academic year (like 2026-27)",
                                validators=[DataRequired(), Regexp(r"^\d{4}-\d{2}$", message="Use the form 2026-27.")])
    valid_until = DateField("Valid until (optional)", validators=[Optional()])
    file = FileField("PDF file (10 MB maximum)", validators=[FileAllowed(["pdf"], "Only PDF files are allowed.")])
    submit = SubmitField("Save document")

    def validate_file(self, field):
        if field.data:
            header = field.data.stream.read(5)
            field.data.stream.seek(0)
            if header != b"%PDF-":
                raise ValidationError("This file is not a valid PDF.")
