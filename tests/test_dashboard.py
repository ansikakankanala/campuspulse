from test_app import app, register  # noqa: F401


def add_subject(app, code, semester):
    from app.extensions import db
    from app.models import Subject
    with app.app_context():
        item = Subject(code=code, name=f"Subject {code}", department="CSE", course="BTech", semester=semester)
        db.session.add(item)
        db.session.commit()
        return item.id


def test_registration_has_no_course_field(app):
    client = app.test_client()
    assert 'name="course"' not in client.get("/register").text
    assert "BTech, CSE, semester 3" in register(client, course="").text


def test_only_current_semester_courses(app):
    old, later = add_subject(app, "OLD1", 2), add_subject(app, "NEW5", 5)
    client = app.test_client()
    register(client)
    assert "Subject OLD1" not in client.get("/student").text
    assert "Subject NEW5" not in client.get("/student").text
    assert client.get(f"/subjects/{old}").status_code == 404
    assert client.get(f"/subjects/{later}").status_code == 404


def test_cannot_resume_another_students_chat(app):
    owner, other = app.test_client(), app.test_client()
    register(owner)
    owner.post("/chat", data={"question": "anything at all"})
    register(other, email="other@college.edu")
    assert other.post("/chat/resume/1").status_code == 404
    assert owner.post("/chat/resume/1").status_code == 302


def test_duplicate_roll_number_is_rejected(app):
    register(app.test_client(), roll_number="21A001")
    page = register(app.test_client(), email="b@college.edu", roll_number="21a001").text
    assert "already registered" in page
