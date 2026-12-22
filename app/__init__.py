from pathlib import Path

import click
from flask import Flask, render_template

from config import Config
from .extensions import csrf, db, limiter, login_manager
from .models import ROLES, User


def create_app(overrides=None):
    app = Flask(__name__)
    app.config.from_object(Config)
    app.config["MAX_CONTENT_LENGTH"] = 10 * 1024 * 1024
    app.config["UPLOAD_FOLDER"] = str(Path(app.instance_path) / "uploads")
    app.config.update(overrides or {})
    if not app.config["SECRET_KEY"]:
        raise RuntimeError("SECRET_KEY is missing. Copy .env.example to .env and set it.")

    for extension in (db, login_manager, csrf, limiter):
        extension.init_app(app)
    login_manager.login_view = "auth.login"

    from .auth.routes import bp as auth_bp
    from .main.routes import bp as main_bp
    app.register_blueprint(auth_bp)
    app.register_blueprint(main_bp)
    from .resources.routes import bp as resources_bp
    app.register_blueprint(resources_bp)
    from .chat.routes import bp as chat_bp
    app.register_blueprint(chat_bp)
    from .router.routes import bp as router_bp
    app.register_blueprint(router_bp)
    from .insights.routes import bp as insights_bp
    app.register_blueprint(insights_bp)
    from .main.dashboard import bp as dashboard_bp
    app.register_blueprint(dashboard_bp)
    from .catalog import academic, bp as catalog_bp, key, year_of
    from .models import Department
    app.register_blueprint(catalog_bp)

    @app.context_processor
    def departments():
        return {"academic": academic, "year_of": year_of, "department_names": lambda: db.session.scalars(db.select(Department.name).order_by(Department.name)).all(),
                "same_name": lambda a, b: key(a) == key(b)}
    from .formatting import render
    app.add_template_filter(render, "md")

    @app.errorhandler(413)
    def too_large(error):
        return "File is too large. The maximum is 10 MB. Go back and choose a smaller PDF.", 413

    @app.errorhandler(429)
    def slow_down(error):
        return render_template("error.html", code=429), 429

    with app.app_context():
        db.create_all()

    @app.cli.command("reprocess-all")
    def reprocess_all():
        """Rebuild search chunks for every uploaded document."""
        from .models import Document
        from .chat.service import embed_missing
        from .llm.provider import LLMError, get_ai
        from .retrieval.ingest import process
        for document in db.session.scalars(db.select(Document)).all():
            process(document, Path(app.config["UPLOAD_FOLDER"]) / document.stored_name)
            db.session.commit()
            note = document.index_status.message
            ai = get_ai()
            if ai:
                try:
                    embed_missing(document.chunks, ai)
                    note += ", embeddings ready"
                except LLMError as error:
                    note += f", embeddings FAILED: {error}"
            click.echo(f"{document.title}: {note}")

    @app.errorhandler(403)
    @app.errorhandler(404)
    def friendly(error):
        return render_template("error.html", code=error.code), error.code

    @app.cli.command("check-ai")
    def check_ai():
        """Say whether the chat and embedding models respond."""
        from .llm.provider import LLMError, get_ai
        ai = get_ai()
        for label, call in ((ai.embed_model, lambda: ai.embed(["hello"])),
                            (ai.chat_model, lambda: ai.chat([{"role": "user", "content": "Say OK"}]))):
            try:
                call()
                click.echo(f"OK      {label}")
            except LLMError as error:
                click.echo(f"FAILED  {label}: {error}")

    @app.cli.command("seed-demo")
    def seed_demo():
        """Create or reset two LOCAL demo accounts. Never run this on a public server."""
        from .models import StudentProfile, Subject
        subject = db.session.scalar(db.select(Subject).order_by(Subject.id))
        for email, password, role in (("admin@admin.com", "Admin@123", "admin"),
                                      ("student@student.con", "Student@123", "student")):
            user = db.session.scalar(db.select(User).filter_by(email=email)) or User(email=email)
            user.name, user.role = f"Demo {role}", role
            user.set_password(password)
            if role == "student" and subject:
                user.profile = user.profile or StudentProfile()
                for field in ("department", "course", "semester"):
                    setattr(user.profile, field, getattr(subject, field))
            db.session.add(user)
            db.session.commit()
            click.echo(f"Ready: {email}")

    @app.cli.command("create-user")
    @click.option("--email", prompt=True)
    @click.option("--name", prompt=True)
    @click.option("--role", type=click.Choice(ROLES), prompt=True)
    @click.password_option()
    def create_user(email, name, role, password):
        """Create a student or admin account."""
        email = email.strip().lower()
        if len(password) < 8:
            raise click.ClickException("Use at least 8 characters.")
        if db.session.scalar(db.select(User).filter_by(email=email)):
            raise click.ClickException("That email already exists.")
        user = User(email=email, name=name.strip(), role=role)
        user.set_password(password)
        db.session.add(user)
        db.session.commit()
        click.echo(f"Created {role}: {email}")

    return app
