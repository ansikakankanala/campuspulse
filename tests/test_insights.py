from app.formatting import render
from app.insights.grouping import group
from test_app import app, register  # noqa: F401
from test_chat import ask, setup


def test_render_is_structured_and_safe():
    html = render("## Points\n- **one** <script>\n- two")
    assert "<ul><li><strong>one</strong> &lt;script&gt;</li><li>two</li></ul>" in html


def test_similar_questions_group():
    assert group(["what is a deadlock", "what is deadlock?", "hostel fee"])[0] == [0, 1]


def test_gap_and_feedback_flow(app, tmp_path):
    student, _ = setup(app, tmp_path)
    ask(student, "thermodynamics entropy laws")
    ask(student, "thermodynamics entropy law?")
    assert student.post("/messages/1/feedback", data={"helpful": "no"}).status_code == 302
    assert student.get("/admin/gaps").status_code == 403
    other = app.test_client()
    register(other, email="other@college.edu")
    assert other.post("/messages/1/feedback", data={"helpful": "yes"}).status_code == 404
    admin = app.test_client()
    admin.post("/login", data={"email": "a@college.edu", "password": "correct-horse"})
    page = admin.get("/admin/gaps").text
    assert "asked 2 times" in page and "Not helpful: 1" in page
    admin.post("/admin/gaps/reviewed", data={"ids": "1,2"})
    assert "No open gaps" in admin.get("/admin/gaps").text
