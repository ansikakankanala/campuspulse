# CampusPulse (Milestones 1-8 complete)

    python -m venv .venv
    source .venv/bin/activate        # Windows PowerShell: .venv\Scripts\Activate.ps1
    pip install -r requirements.txt
    cp .env.example .env             # then set SECRET_KEY
    python -m flask --app run create-user
    python run.py                    # http://127.0.0.1:5000
    python -m pytest

AI setup: run `ollama pull embeddinggemma` and set `GROQ_API_KEY` in `.env`.
