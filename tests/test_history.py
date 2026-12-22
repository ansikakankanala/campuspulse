from test_app import app, register  # noqa: F401
from test_dashboard import add_subject


def test_history_search_is_private_and_split_by_subject(app):
    first = add_subject(app, "AAA", 3)
    owner, other = app.test_client(), app.test_client()
    register(owner)
    owner.post("/chat", data={"question": "zebra topic"})
    owner.post("/chat", data={"question": "second subject", "subject": first})
    page = owner.get("/history?q=zebra").text
    assert "zebra topic" in page and "second subject" not in page
    register(other, email="other@college.edu")
    assert "zebra topic" not in other.get("/history").text
    assert owner.get("/study").status_code == 200


def test_diagram_is_rendered_and_escaped():
    from app.formatting import render
    html = render("Text\n```mermaid\nA-->B<script>\n```")
    assert '<pre class="mermaid">' in html and "<script>" not in html
