from flask_login import UserMixin
from werkzeug.security import check_password_hash, generate_password_hash

from .extensions import db, login_manager

ROLES = ("student", "admin")


class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(254), unique=True, nullable=False)
    name = db.Column(db.String(100), nullable=False)
    role = db.Column(db.String(20), nullable=False, default="student")
    password_hash = db.Column(db.String(256), nullable=False)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)


@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))


class StudentProfile(db.Model):
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), primary_key=True)
    department = db.Column(db.String(100), nullable=False)
    course = db.Column(db.String(100), nullable=False)
    semester = db.Column(db.Integer, nullable=False)
    user = db.relationship(User, backref=db.backref("profile", uselist=False))


class Subject(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(20), unique=True, nullable=False)
    name = db.Column(db.String(100), nullable=False)
    department = db.Column(db.String(100), nullable=False)
    course = db.Column(db.String(100), nullable=False)
    semester = db.Column(db.Integer, nullable=False)
    units = db.relationship("Unit", backref="subject", order_by="Unit.number", cascade="all, delete-orphan")
    documents = db.relationship("Document", backref="subject")


class Unit(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    subject_id = db.Column(db.Integer, db.ForeignKey("subject.id"), nullable=False)
    number = db.Column(db.Integer, nullable=False)
    title = db.Column(db.String(100), nullable=False)
    documents = db.relationship("Document", backref="unit")


class Document(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(150), nullable=False)
    subject_id = db.Column(db.Integer, db.ForeignKey("subject.id"), nullable=False)
    unit_id = db.Column(db.Integer, db.ForeignKey("unit.id"))
    doc_type = db.Column(db.String(30), nullable=False)
    academic_year = db.Column(db.String(7), nullable=False)
    stored_name = db.Column(db.String(40), nullable=False)
    version = db.Column(db.Integer, nullable=False, default=1)
    active = db.Column(db.Boolean, nullable=False, default=True)
    uploaded_at = db.Column(db.DateTime, server_default=db.func.now())
    updated_at = db.Column(db.DateTime, server_default=db.func.now(), onupdate=db.func.now())


class Chunk(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    document_id = db.Column(db.Integer, db.ForeignKey("document.id"), nullable=False, index=True)
    page = db.Column(db.Integer, nullable=False)
    text = db.Column(db.Text, nullable=False)
    document = db.relationship(Document, backref=db.backref("chunks", cascade="all, delete-orphan"))


class IndexStatus(db.Model):
    document_id = db.Column(db.Integer, db.ForeignKey("document.id"), primary_key=True)
    message = db.Column(db.String(100), nullable=False)
    document = db.relationship(Document, backref=db.backref("index_status", uselist=False,
                                                             cascade="all, delete-orphan"))


class ChunkEmbedding(db.Model):
    chunk_id = db.Column(db.Integer, db.ForeignKey("chunk.id"), primary_key=True)
    model = db.Column(db.String(100), nullable=False)
    vector = db.Column(db.JSON, nullable=False)
    chunk = db.relationship(Chunk, backref=db.backref("embedding", uselist=False, cascade="all, delete-orphan"))


class Message(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False, index=True)
    thread = db.Column(db.String(32), nullable=False)
    question = db.Column(db.Text, nullable=False)
    answer = db.Column(db.Text, nullable=False)
    status = db.Column(db.String(20), nullable=False)  # answered, not_found, unavailable
    sources = db.Column(db.JSON, nullable=False, default=list)
    created_at = db.Column(db.DateTime, server_default=db.func.now())


class RouterEntry(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    category = db.Column(db.String(50), nullable=False)
    intent = db.Column(db.String(100), nullable=False)
    keywords = db.Column(db.Text, nullable=False)  # "exam date:3, timetable:2"
    answer = db.Column(db.Text, nullable=False)
    priority = db.Column(db.Integer, nullable=False, default=1)
    status = db.Column(db.String(8), nullable=False, default="active")


class QueryLog(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    question = db.Column(db.String(500), nullable=False)  # normalised
    matched = db.Column(db.Boolean, nullable=False)
    intents = db.Column(db.String(300), nullable=False, default="")
    confidence = db.Column(db.Float, nullable=False, default=0)
    latency_ms = db.Column(db.Float, nullable=False)
    created_at = db.Column(db.DateTime, server_default=db.func.now())


class Feedback(db.Model):
    message_id = db.Column(db.Integer, db.ForeignKey("message.id"), primary_key=True)
    helpful = db.Column(db.Boolean, nullable=False)
    message = db.relationship(Message, backref=db.backref("feedback", uselist=False))


class Gap(db.Model):
    """One unanswered question, waiting for faculty review."""
    message_id = db.Column(db.Integer, db.ForeignKey("message.id"), primary_key=True)
    subject_id = db.Column(db.Integer)
    reviewed = db.Column(db.Boolean, nullable=False, default=False)
    message = db.relationship(Message)


class PaperQuestion(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    document_id = db.Column(db.Integer, db.ForeignKey("document.id"), nullable=False, index=True)
    page = db.Column(db.Integer, nullable=False)
    text = db.Column(db.Text, nullable=False)
    document = db.relationship(Document, backref=db.backref("questions", cascade="all, delete-orphan"))


class DocumentExpiry(db.Model):
    document_id = db.Column(db.Integer, db.ForeignKey("document.id"), primary_key=True)
    valid_until = db.Column(db.Date, nullable=False)
    document = db.relationship(Document, backref=db.backref("expiry", uselist=False, cascade="all, delete-orphan"))


class Announcement(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(150), nullable=False)
    body = db.Column(db.Text, nullable=False)
    valid_until = db.Column(db.Date, nullable=False)
    created_at = db.Column(db.DateTime, server_default=db.func.now())


class QueryMetric(db.Model):
    message_id = db.Column(db.Integer, db.ForeignKey("message.id"), primary_key=True)
    subject_id = db.Column(db.Integer)
    latency_ms = db.Column(db.Float, nullable=False)
    message = db.relationship(Message)


class DocumentView(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    document_id = db.Column(db.Integer, db.ForeignKey("document.id"), nullable=False, index=True)
    document = db.relationship(Document, backref=db.backref("views", cascade="all, delete-orphan"))


class Conversation(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    thread = db.Column(db.String(32), unique=True, nullable=False)  # same value as Message.thread
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False, index=True)
    subject_id = db.Column(db.Integer, db.ForeignKey("subject.id"))
    unit_id = db.Column(db.Integer)
    title = db.Column(db.String(80), nullable=False)
    updated_at = db.Column(db.DateTime, server_default=db.func.now())


class MessageMeta(db.Model):
    message_id = db.Column(db.Integer, db.ForeignKey("message.id"), primary_key=True)
    mode = db.Column(db.String(10), nullable=False)


class StudyTime(db.Model):
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), primary_key=True)
    subject_id = db.Column(db.Integer, primary_key=True)
    day = db.Column(db.Date, primary_key=True)
    seconds = db.Column(db.Integer, nullable=False, default=0)


class StudyPulse(db.Model):
    """Last heartbeat per student (not per tab), so two tabs never count twice."""
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), primary_key=True)
    last_seen = db.Column(db.Float, nullable=False)


class Department(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80), unique=True, nullable=False)


class CourseMapping(db.Model):
    """Which courses (Subject rows) a department studies in a semester."""
    id = db.Column(db.Integer, primary_key=True)
    department_id = db.Column(db.Integer, db.ForeignKey("department.id"), nullable=False)
    subject_id = db.Column(db.Integer, db.ForeignKey("subject.id"), nullable=False)
    semester = db.Column(db.Integer, nullable=False)
    active = db.Column(db.Boolean, nullable=False, default=True)
    __table_args__ = (db.UniqueConstraint("department_id", "subject_id", "semester"),)
    department = db.relationship(Department)
    subject = db.relationship("Subject", backref=db.backref("mappings", cascade="all, delete-orphan"))


class StudentRoll(db.Model):
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), primary_key=True)
    department = db.Column(db.String(80), nullable=False)  # normalised key
    roll_number = db.Column(db.String(20), nullable=False)
    __table_args__ = (db.UniqueConstraint("department", "roll_number"),)


class CourseInfo(db.Model):
    subject_id = db.Column(db.Integer, db.ForeignKey("subject.id"), primary_key=True)
    description = db.Column(db.String(600), nullable=False, default="")
    subject = db.relationship(Subject, backref=db.backref("info", uselist=False, cascade="all, delete-orphan"))
