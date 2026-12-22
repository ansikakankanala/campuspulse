from io import BytesIO

from reportlab.pdfgen.canvas import Canvas

from app.extensions import db
from app.models import Chunk
from app.retrieval.ingest import split_words
from test_app import app, register  # noqa: F401
from test_resources import admin_client, upload


def make_pdf(*pages):
    buffer = BytesIO()
    canvas = Canvas(buffer)
    for line in pages:
        canvas.drawString(50, 750, line)
        canvas.showPage()
    canvas.save()
    return buffer.getvalue()


def test_chunk_overlap():
    parts = list(split_words(" ".join(map(str, range(200)))))
    assert len(parts) == 2 and parts[1].split()[0] == "90"


def test_search_page_numbers_access_and_cleanup(app, tmp_path):
    admin = admin_client(app, tmp_path)
    upload(admin, content=make_pdf("Entity relationship diagrams", "Normalization removes redundancy"))
    student = app.test_client()
    register(student)
    page = student.get("/search?q=normalization").text
    assert "Notes, page 2" in page and "page 1" not in page
    assert "No passage matched" in student.get("/search?q=thermodynamics").text
    admin.post("/admin/documents/1/toggle")
    assert "page 2" not in student.get("/search?q=normalization").text
    admin.post("/admin/documents/1/delete")
    with app.app_context():
        assert db.session.query(Chunk).count() == 0


def test_unreadable_pdf_is_reported(app, tmp_path):
    admin = admin_client(app, tmp_path)
    assert "Could not read" in upload(admin).text
