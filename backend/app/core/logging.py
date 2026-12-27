"""Strukturierte JSON-Protokolle ohne personenbezogene Inhalte."""

import json
import logging
import sys
import traceback

from app.core.time import utcnow


def _chain(exc: BaseException | None) -> list[str]:
    """Art und Aufrufstellen eines Fehlers und seiner Ursachen, ohne Meldungstexte: Sie könnten Kontodaten enthalten."""
    out: list[str] = []
    seen: set[int] = set()
    while exc is not None and id(exc) not in seen:
        seen.add(id(exc))
        state = getattr(exc, "sqlstate", None)
        kind = f"{type(exc).__module__}.{type(exc).__qualname__}" + (f" (SQLSTATE {state})" if state else "")
        frames = [f"{f.filename}:{f.lineno} {f.name}" for f in traceback.extract_tb(exc.__traceback__)]
        out.append(" < ".join([kind, *reversed(frames[-25:])]))
        exc = exc.__cause__ or (None if exc.__suppress_context__ else exc.__context__)
    return out


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, object] = {
            "ts": utcnow().isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "msg": record.getMessage(),
        }
        if record.exc_info:
            payload["exc"] = _chain(record.exc_info[1])
            if record.name == "celery.app.trace" and isinstance(record.args, dict):
                # Celery schreibt den Text der Ausnahme in die Meldung
                payload["msg"] = f"Hintergrundaufgabe fehlgeschlagen: {record.args.get('name')}"
        return json.dumps(payload, ensure_ascii=False)


def configure_logging(level: str) -> None:
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter())
    root = logging.getLogger()
    root.handlers[:] = [handler]
    root.setLevel(level.upper())
    # Zugriffsprotokolle von uvicorn enthalten URLs mit IDs, aber keine Inhalte – Stufe WARNING genügt.
    logging.getLogger("uvicorn.access").setLevel(logging.WARNING)
    logging.getLogger("ldap3").setLevel(logging.WARNING)
