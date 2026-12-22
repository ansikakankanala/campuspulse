import pytest

from app import create_app
from app.extensions import db
from app.models import User


@pytest.fixture
def app():
    app = create_app({"TESTING": True, "SECRET_KEY": "test", "WTF_CSRF_ENABLED": False,
                      "RATELIMIT_ENABLED": False, "AI": None, "SQLALCHEMY_DATABASE_URI": "sqlite://"})
    with app.app_context():
        user = User(email="a@college.edu", name="Asha", role="student")
        user.set_password("correct-horse")
        db.session.add(user)
        db.session.commit()
    return app


def login(client, password):
    return client.post("/login", data={"email": "A@college.edu", "password": password},
                       follow_redirects=True)


def test_home_loads(app):
    assert app.test_client().get("/").status_code == 200


def test_account_requires_login(app):
    response = app.test_client().get("/account")
    assert response.status_code == 302 and "/login" in response.location


def test_login_and_logout(app):
    client = app.test_client()
    assert "Welcome, Asha" in login(client, "correct-horse").text
    client.post("/logout")
    assert client.get("/account").status_code == 302


def test_wrong_password(app):
    assert "incorrect" in login(app.test_client(), "wrong").text


def test_password_is_hashed(app):
    with app.app_context():
        assert db.session.get(User, 1).password_hash != "correct-horse"


def test_csrf_blocks_post(app):
    app.config["WTF_CSRF_ENABLED"] = True
    assert app.test_client().post("/login", data={}).status_code == 400


def test_create_user_command(app):
    result = app.test_cli_runner().invoke(args=[
        "create-user", "--email", "f@college.edu", "--name", "Faculty",
        "--role", "admin", "--password", "long-password"])
    assert "Created admin" in result.output


def register(client, **changes):
    data = {"name": "Ravi", "email": "Ravi@college.edu", "password": "long-password",
            "confirm": "long-password", "department": "CSE", "course": "BTech",
            "semester": "3", "year": "2", **changes}
    data.setdefault("roll_number", f"R{sum(map(ord, data['email'].lower()))}")
    return client.post("/register", data=data, follow_redirects=True)


def test_registration_always_creates_student(app):
    client = app.test_client()
    assert "semester 3" in register(client, role="admin").text
    assert client.get("/admin").status_code == 403


def test_duplicate_and_mismatch_rejected(app):
    assert "already registered" in register(app.test_client(), email="a@college.edu").text
    assert "do not match" in register(app.test_client(), confirm="different-one").text


def test_admin_dashboard_and_separation(app):
    register(app.test_client())
    with app.app_context():
        user = User(email="f@college.edu", name="Faculty", role="admin")
        user.set_password("long-password")
        db.session.add(user)
        db.session.commit()
    client = app.test_client()
    page = client.post("/login", data={"email": "f@college.edu", "password": "long-password"},
                       follow_redirects=True).text
    assert "Registered students: 2" in page and "Ravi" in page
    assert client.get("/student").status_code == 403


def test_profile_update(app):
    client = app.test_client()
    login(client, "correct-horse")
    page = client.post("/student/profile", data={"department": "ECE", "course": "BTech", "year": "3"},
                       follow_redirects=True).text
    assert "ECE, semester 5" in page
