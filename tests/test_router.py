from app.extensions import db
from app.models import QueryLog, User
from app.router.engine import match, route
from test_app import app, login  # noqa: F401

ENTRIES = [{"id": 1, "keywords": "exam date:3, timetable", "priority": 1},
           {"id": 2, "keywords": "library:3", "priority": 1}]


def test_matching_rules():
    assert match("When is the EXAM,   date?", ENTRIES)[0][1]["id"] == 1
    assert not match("examination dated", ENTRIES)
    assert len(route("Exam date? Library hours?", ENTRIES)) == 2
    assert route("Exam date? What is a heap?", ENTRIES) == []


def test_admin_entry_answers_chat_and_logs(app):
    app.config["AI"] = None
    with app.app_context():
        db.session.get(User, 1).role = "admin"
        db.session.commit()
    client = app.test_client()
    login(client, "correct-horse")
    client.post("/admin/router", data={"category": "Exams", "intent": "Dates", "keywords": "exam date:3",
                                       "answer": "See the noticeboard.", "priority": "1", "status": "active"})
    assert "See the noticeboard" in client.post("/chat", data={"question": "exam date"}, follow_redirects=True).text
    client.post("/chat", data={"question": "hostel fees"})
    assert "hostel fees" in client.get("/admin/router").text
    with app.app_context():
        assert db.session.query(QueryLog).filter_by(matched=True).count() == 1


def test_seed_demo(app):
    assert app.test_cli_runner().invoke(args=["seed-demo"]).exit_code == 0
    client = app.test_client()
    page = client.post("/login", data={"email": "admin@admin.com", "password": "Admin@123"}, follow_redirects=True)
    assert "Faculty dashboard" in page.text
