from test_app import app, login, register  # noqa: F401


def test_login_page_has_accessible_controls(app):
    page = app.test_client().get("/login").text
    assert 'data-toggle="password"' in page and "theme-student" in page
    assert "Create an account" in page and "/register" in page


def test_field_errors_are_linked_to_inputs(app):
    page = register(app.test_client(), confirm="different-one").text
    assert 'aria-describedby="confirm-error"' in page and 'id="confirm-error"' in page


def test_admin_gets_admin_theme(app):
    from app.extensions import db
    from app.models import User
    with app.app_context():
        db.session.get(User, 1).role = "admin"
        db.session.commit()
    assert "theme-admin" in login(app.test_client(), "correct-horse").text
