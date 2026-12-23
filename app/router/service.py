import json
import logging
import time

from ..extensions import db
from ..models import QueryLog, RouterEntry
from . import dynamo
from .engine import normalize, route


class SqlKeywordRepository:
    """A DynamoDB class with the same list_active() replaces this in Milestone 12."""

    def list_active(self):
        rows = db.session.scalars(db.select(RouterEntry).filter_by(status="active"))
        return [{"id": r.id, "intent": r.intent, "keywords": r.keywords,
                 "answer": r.answer, "priority": r.priority} for r in rows]


def route_query(question, repository=None):
    """Return the predefined answer, or None. Every call is logged."""
    start = time.perf_counter()
    if repository is None:
        repository = dynamo.DynamoKeywordRepository() if dynamo.enabled() else SqlKeywordRepository()
    try:
        entries = repository.list_active()
    except Exception:  # keep chat working if AWS is unreachable, and record why
        logging.getLogger(__name__).exception("DynamoDB read failed, using SQLite")
        entries = SqlKeywordRepository().list_active()
    found = route(question, entries)
    if dynamo.enabled() and not found:
        try:
            dynamo.log_unmatched(normalize(question)[:500])
        except Exception:
            logging.getLogger(__name__).exception("Could not log unmatched query")
    log = QueryLog(question=normalize(question)[:500], matched=bool(found),
                   intents=", ".join(e["intent"] for _, e in found)[:300],
                   confidence=max((c for c, _ in found), default=0),
                   latency_ms=(time.perf_counter() - start) * 1000)
    db.session.add(log)
    db.session.commit()
    logging.getLogger(__name__).info(json.dumps(
        {"matched": log.matched, "intents": log.intents, "latency_ms": round(log.latency_ms, 2)}))
    return "\n\n".join(e["answer"] for _, e in found) or None
