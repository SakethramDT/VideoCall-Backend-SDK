import pytest
import fakeredis.aioredis
from fastapi.testclient import TestClient

from app.main import app


@pytest.mark.asyncio
def test_websocket_join_and_leave(monkeypatch):
    """
    Verify WebSocket join, heartbeat, and leave.
    """

    # Fake JWT payload
    fake_payload = {
        "room_id": "room_123",
        "sub": "user_1",
        "tenant_id": "tenant_1",
        "role": "host",
    }

    # Mock WS auth
    monkeypatch.setattr(
        "app.ws.auth.authenticate_ws",
        lambda token: fake_payload,
    )

    # Mock Redis
    fake_redis = fakeredis.aioredis.FakeRedis(decode_responses=True)
    monkeypatch.setattr(
        "app.core.presence.presence_service.redis_client",
        fake_redis,
    )

    client = TestClient(app)

    with client.websocket_connect("/ws?token=fake") as ws:
        # Receive join broadcast
        msg = ws.receive_json()
        assert msg["type"] == "user_joined"
        assert msg["user_id"] == "user_1"

        # Heartbeat
        ws.send_json({"type": "ping"})
        pong = ws.receive_json()
        assert pong["type"] == "pong"

    # After disconnect, presence should be cleared
    online = fake_redis.smembers("room:room_123:participants")
    assert "user_1" not in online
