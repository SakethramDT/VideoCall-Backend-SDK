import pytest
import fakeredis.aioredis

from app.core.presence.presence_service import PresenceService


@pytest.mark.asyncio
async def test_presence_join_heartbeat_leave(monkeypatch):
    """
    Verify presence lifecycle:
    join -> heartbeat -> leave
    """

    fake_redis = fakeredis.aioredis.FakeRedis(decode_responses=True)

    # Monkeypatch redis client used by PresenceService
    monkeypatch.setattr(
        "app.core.presence.presence_service.redis_client",
        fake_redis,
    )

    presence = PresenceService()

    room_id = "room_123"
    user_id = "user_1"

    # Join
    await presence.mark_joined(
        room_id=room_id,
        user_id=user_id,
        role="host",
    )

    online = await presence.list_online(room_id=room_id)
    assert user_id in online

    # Heartbeat
    await presence.heartbeat(
        room_id=room_id,
        user_id=user_id,
    )

    # Leave
    await presence.mark_left(
        room_id=room_id,
        user_id=user_id,
    )

    online = await presence.list_online(room_id=room_id)
    assert user_id not in online
