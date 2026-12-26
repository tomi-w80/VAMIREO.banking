"""Übergabe von PIN, TAN und Auswahl an den laufenden Abruf (B-F-09).

Der Weg führt über Redis Pub/Sub: Redis reicht die Nachricht nur an verbundene Empfänger durch und legt sie nirgends ab,
auch nicht in seiner Sicherungsdatei. Zusätzlich ist sie verschlüsselt und an genau eine Rückfrage gebunden. Hört
niemand zu, wird nichts aufgehoben; die Person erfährt, dass der Vorgang nicht mehr läuft.
"""

import json
import uuid
from types import TracebackType
from typing import Any

import redis
from cryptography.exceptions import InvalidTag

from app.core.config import get_settings
from app.core.crypto import CryptoConfigError, decrypt_bytes, encrypt_bytes

_PURPOSE = "bank-dialogue"


def _name(run_id: uuid.UUID) -> str:
    return f"banking:dialogue:{run_id}"


def send(run_id: uuid.UUID, message: dict[str, Any]) -> bool:
    """Falsch, wenn der Abruf nicht (mehr) zuhört."""
    blob = encrypt_bytes(json.dumps(message).encode(), _name(run_id), _PURPOSE)
    client = redis.Redis.from_url(get_settings().redis_dsn, socket_timeout=5, socket_connect_timeout=3)
    try:
        return int(client.publish(_name(run_id), blob)) > 0
    except redis.RedisError:
        return False
    finally:
        client.close()


class Receiver:
    def __init__(self, run_id: uuid.UUID) -> None:
        self._run_id = run_id
        self._client = redis.Redis.from_url(get_settings().redis_dsn, socket_connect_timeout=5)
        self._pubsub = self._client.pubsub(ignore_subscribe_messages=True)

    def __enter__(self) -> "Receiver":
        self._pubsub.subscribe(_name(self._run_id))
        # Auf die Bestätigung warten, damit ab jetzt keine Antwort verloren geht
        self._pubsub.parse_response(timeout=5)
        return self

    def __exit__(self, t: type[BaseException] | None, v: BaseException | None, tb: TracebackType | None) -> None:
        self._pubsub.close()
        self._client.close()

    def get(self, timeout: float) -> dict[str, Any] | None:
        raw = self._pubsub.get_message(timeout=timeout)
        if not raw or raw.get("type") != "message":
            return None
        try:
            message = json.loads(decrypt_bytes(raw["data"], _name(self._run_id), _PURPOSE))
        except (InvalidTag, CryptoConfigError, ValueError):
            return None
        return message if isinstance(message, dict) else None
