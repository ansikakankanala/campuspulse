from app.llm.provider import LLMError
from test_app import app, register  # noqa: F401
from test_resources import admin_client, upload
from test_retrieval import make_pdf


class FakeAI:
    embed_model = "fake"
    reply = "It removes redundancy [1]"
    down = False

    def embed(self, texts):
        if self.down:
            raise LLMError("down")
        return [[1.0, 0.0] if "ormali" in t else [0.0, 1.0] for t in texts]

    def chat(self, messages):
        if self.down:
            raise LLMError("down")
        self.seen = messages
        return self.reply


def setup(app, tmp_path):
    app.config["AI"] = FakeAI()
    upload(admin_client(app, tmp_path), content=make_pdf("Normalization removes redundancy"))
    student = app.test_client()
    register(student)
    return student, app.config["AI"]


def ask(client, question):
    return client.post("/chat", data={"question": question}, follow_redirects=True).text


def test_grounded_answer_and_follow_up(app, tmp_path):
    student, ai = setup(app, tmp_path)
    page = ask(student, "What is normalization?")
    assert "removes redundancy [1]" in page and "page 1" in page
    ask(student, "Explain that simply")
    assert any(m["content"] == "What is normalization?" for m in ai.seen[:-1])


def test_not_found_and_model_down(app, tmp_path):
    student, ai = setup(app, tmp_path)
    ai.reply = "NOT_FOUND"
    assert "find enough information" in ask(student, "What is normalization?")
    ai.down = True
    student.post("/chat/new")
    page = ask(student, "What is normalization?")
    assert "reachable" in page and "page 1" in page


def test_unrelated_question_never_reaches_model(app, tmp_path):
    student, ai = setup(app, tmp_path)
    assert "find enough information" in ask(student, "thermodynamics entropy laws")
    assert not hasattr(ai, "seen")


def test_uncited_answer_is_not_presented_as_grounded(app, tmp_path):
    student, ai = setup(app, tmp_path)
    ai.reply = "A confident claim with no source"
    page = ask(student, "What is normalization?")
    assert "confident claim" not in page and "with sources" in page


def test_citations_are_cleaned_and_renumbered():
    from app.chat.service import cite
    reply, used = cite("A【3†L1】 and B [1, 9]", ["p1", "p2", "p3"])
    assert reply == "A[1] and B [2]" and used == ["p3", "p1"]


def test_embeddings_are_created_at_upload(app, tmp_path):
    from app.extensions import db
    from app.models import ChunkEmbedding
    setup(app, tmp_path)
    with app.app_context():
        assert db.session.query(ChunkEmbedding).count() == 1
