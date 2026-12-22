from io import BytesIO

from app.extensions import db
from app.models import Document, User
from test_app import app, login, register  # noqa: F401  (app is a fixture)


def admin_client(app, tmp_path):
    app.config["UPLOAD_FOLDER"] = str(tmp_path)
    with app.app_context():
        db.session.get(User, 1).role = "admin"
        db.session.commit()
    client = app.test_client()
    login(client, "correct-horse")
    client.post("/admin/structure", data={"name": "CSE"})
    client.post("/admin/structure", data={"create": "1", "department": "1", "year": "2", "semester": "3",
                                          "code": "cs301", "title": "DBMS"})
    return client


def upload(client, content=b"%PDF-1.4 test", filename="a.pdf", url="/admin/documents/new"):
    return client.post(url, follow_redirects=True, data={
        "title": "Notes", "place": "1:0", "doc_type": "Lecture notes",
        "academic_year": "2026-27", "file": (BytesIO(content), filename)})


def test_upload_and_validation(app, tmp_path):
    client = admin_client(app, tmp_path)
    assert "Only PDF" in upload(client, filename="a.exe").text
    assert "not a valid PDF" in upload(client, content=b"hello").text
    assert not list(tmp_path.iterdir())
    assert "Document saved" in upload(client).text
    assert len(list(tmp_path.iterdir())) == 1
    app.config["MAX_CONTENT_LENGTH"] = 100
    assert upload(client, content=b"%PDF-" + b"x" * 500).status_code == 413


def test_replace_deactivate_and_access(app, tmp_path):
    admin = admin_client(app, tmp_path)
    upload(admin)
    upload(admin, url="/admin/documents/1")
    with app.app_context():
        assert db.session.get(Document, 1).version == 2
    assert len(list(tmp_path.iterdir())) == 1

    student = app.test_client()
    register(student)
    assert student.get("/documents/1/file").status_code == 200
    assert upload(student).status_code == 403
    admin.post("/admin/documents/1/toggle")
    assert student.get("/documents/1/file").status_code == 404
    admin.post("/admin/documents/1/delete")
    assert not list(tmp_path.iterdir())


def test_subject_page_and_protected_delete(app, tmp_path):
    client = admin_client(app, tmp_path)
    app.config["WTF_CSRF_ENABLED"] = False
    client.post("/admin/subjects/1/units", data={"number": "1", "title": "ER model"})
    assert "ER model" in client.get("/admin/subjects").text
    upload(client)
    page = client.post("/admin/subject/1/delete", follow_redirects=True).text
    assert "Delete or move" in page


def test_matching_ignores_punctuation_and_explains_mismatch(app, tmp_path):
    upload(admin_client(app, tmp_path))
    student = app.test_client()
    register(student, course="B.Tech", department="ECE")
    assert "Notes" not in student.get("/documents").text
    assert "No documents are available" in student.get("/chat").text
    student.post("/student/profile", data={"course": "B.Tech", "department": "cse", "year": "2"})
    assert "Notes" in student.get("/documents").text
