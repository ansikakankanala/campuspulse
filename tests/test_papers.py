from app.retrieval.questions import extract_questions
from test_app import app, register  # noqa: F401
from test_resources import admin_client
from test_retrieval import make_pdf


def post_paper(admin, year, **extra):
    from io import BytesIO
    admin.post("/admin/documents/new", data={
        "title": f"Paper {year}", "place": "1:0", "doc_type": "Question paper", "academic_year": year,
        "file": (BytesIO(make_pdf("1. Explain third normal form [10]")), "p.pdf"), **extra})


def test_extracts_numbered_questions():
    text = "Answer all questions\n1. a) What is a deadlock?\n(5 marks)\nQ2. Explain paging in detail [10]"
    assert extract_questions(text) == ["What is a deadlock?", "Explain paging in detail"]


def test_repeats_show_years_and_expired_papers_hidden(app, tmp_path):
    admin = admin_client(app, tmp_path)
    post_paper(admin, "2024-25")
    post_paper(admin, "2025-26")
    student = app.test_client()
    register(student)
    page = student.get("/questions?topic=normal").text
    assert "2 papers, years: 2024-25, 2025-26" in page
    post_paper(admin, "2023-24", valid_until="2020-01-01")
    assert "Paper 2023-24" not in student.get("/questions").text
    assert student.get("/documents/3/file").status_code == 404


def test_only_current_announcements_show(app):
    student = app.test_client()
    register(student)
    from datetime import date
    from app.extensions import db
    from app.models import Announcement
    with app.app_context():
        db.session.add_all([Announcement(title="Old notice", body="x", valid_until=date(2020, 1, 1)),
                            Announcement(title="New notice", body="x", valid_until=date(2999, 1, 1))])
        db.session.commit()
    page = student.get("/student").text
    assert "New notice" in page and "Old notice" not in page
