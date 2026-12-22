from test_app import app, register  # noqa: F401
from test_dashboard import add_subject


def test_chat_pages_open(app):
    course = add_subject(app, "CHAT1", 3)
    client = app.test_client()
    register(client)
    assert client.get("/chat").status_code == 200
    assert client.get(f"/chat?subject={course}").status_code == 200
    client.post("/chat", data={"question": "hello there", "subject": course})
    assert "hello there" in client.get("/chat").text
    assert "hello there" not in client.get("/chat?subject=").text


def test_only_semesters_of_the_registered_year(app):
    add_subject(app, "SEM4", 4)
    client = app.test_client()
    register(client)
    assert "Subject SEM4" not in client.get("/student").text
    assert client.post("/semester", data={"semester": "5"}).status_code == 400
    assert client.post("/semester", data={"semester": "4"}).status_code == 302
    page = client.get("/student").text
    assert "Subject SEM4" in page and "Semester 5" not in page
