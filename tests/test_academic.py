from app.extensions import db
from app.models import CourseMapping, Subject
from test_app import app, register  # noqa: F401
from test_resources import admin_client


def test_admin_moves_course_and_student_follows(app, tmp_path):
    admin = admin_client(app, tmp_path)
    student = app.test_client()
    register(student)
    assert "DBMS" in student.get("/student").text
    student.post("/chat", data={"question": "first question", "subject": "1"})
    page = student.get("/chat").text
    assert "first question" in page and 'data-study="1"' in page
    assert student.get("/subjects/1").status_code == 200
    admin.post("/admin/structure", data={"edit": "1", "semester": "4", "code": "cs301",
                                         "title": "DBMS", "description": "Databases"})
    assert student.get("/chat?subject=1").status_code == 302
    assert student.get("/chat").status_code == 200
    assert student.post("/chat", data={"question": "x", "subject": "1"}).status_code == 404
    student.post("/semester", data={"semester": "4"})
    assert "Databases" in student.get("/subjects/1").text
    with app.app_context():
        assert db.session.get(CourseMapping, 1).semester == 4


def test_units_page_cannot_create_courses(app, tmp_path):
    admin = admin_client(app, tmp_path)
    assert admin.post("/admin/subjects", data={"code": "BAD"}).status_code == 405
    for url in ("/admin/structure?semester=3", "/admin/account", "/admin/subjects"):
        assert admin.get(url).status_code == 200
    with app.app_context():
        assert db.session.query(Subject).count() == 1
