from app.insights.analytics import summary
from test_app import app  # noqa: F401
from test_chat import ask, setup


def test_counts_come_from_real_activity(app, tmp_path):
    with app.app_context():
        assert summary()["totals"]["Student questions"] == 0
    student, _ = setup(app, tmp_path)
    ask(student, "What is normalization?")
    ask(student, "thermodynamics entropy laws")
    student.get("/documents/1/file")
    student.post("/messages/1/feedback", data={"helpful": "yes"})
    with app.app_context():
        data = summary(today=None)
    totals = data["totals"]
    assert (totals["Student questions"], totals["Document answers"], totals["Unanswered"]) == (2, 1, 1)
    assert totals["Helpful votes"] == 1 and data["views"] == [("Notes", 1)]
    assert sum(data["subjects"]["values"]) == 2
    assert student.get("/admin/analytics").status_code == 403
    admin = app.test_client()
    admin.post("/login", data={"email": "a@college.edu", "password": "correct-horse"})
    assert "Most opened documents" in admin.get("/admin/analytics").text
