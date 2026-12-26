"""Übergabe von PIN und TAN über Redis (B-F-09): verschlüsselt, flüchtig, nur an den wartenden Abruf."""

import os
import uuid

import pytest
import redis

from app.banking import channel
from app.core.config import get_settings

URL = os.environ.get("BANKING_TEST_REDIS_URL")


def test_unreachable_redis_is_reported_as_not_delivered(monkeypatch):
    monkeypatch.setattr(get_settings(), "redis_url", "redis://127.0.0.1:1/0")
    assert channel.send(uuid.uuid4(), {"value": "1"}) is False


@pytest.mark.skipif(not URL, reason="BANKING_TEST_REDIS_URL nicht gesetzt")
def test_message_reaches_only_the_listening_run_and_is_not_kept():
    run, other = uuid.uuid4(), uuid.uuid4()
    client = redis.Redis.from_url(URL)
    before = client.dbsize()
    assert channel.send(run, {"value": "geheim"}) is False  # niemand hört zu, nichts wird aufgehoben
    raw = client.pubsub(ignore_subscribe_messages=True)
    raw.subscribe(f"banking:dialogue:{run}")
    raw.parse_response(timeout=5)
    with channel.Receiver(run) as mine, channel.Receiver(other) as foreign:
        assert mine.get(0.05) is None
        assert channel.send(run, {"value": "geheim", "save": True})
        assert mine.get(2) == {"value": "geheim", "save": True}
        assert foreign.get(0.1) is None
        seen = raw.get_message(timeout=2)
        assert seen and b"geheim" not in seen["data"]
        # Fremde oder veränderte Nachrichten werden verworfen
        client.publish(f"banking:dialogue:{run}", b"v1" + b"x" * 40)
        assert mine.get(1) is None
    assert client.dbsize() == before
    raw.close()
