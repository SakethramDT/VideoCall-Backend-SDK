import structlog
from datetime import datetime, timezone

from app.core.presence.redis import redis_client

logger = structlog.get_logger("presence")


class PresenceService:
    """
    Handles real-time presence using Redis.
    """

    PARTICIPANT_TTL_SECONDS = 60  # heartbeat window

    def _room_key(self, room_id: str) -> str:
        return f"room:{room_id}:participants"

    def _participant_key(self, room_id: str, user_id: str) -> str:
        return f"room:{room_id}:participant:{user_id}"

    # --------------------------------------------------

    async def mark_joined(
        self,
        *,
        room_id: str,
        user_id: str,
        role: str,
    ) -> None:
        """
        Mark participant as online.
        """

        now = datetime.now(timezone.utc).isoformat()

        room_key = self._room_key(room_id)
        participant_key = self._participant_key(room_id, user_id)

        async with redis_client.pipeline(transaction=True) as pipe:
            pipe.sadd(room_key, user_id)
            pipe.hset(
                participant_key,
                mapping={
                    "role": role,
                    "joined_at": now,
                    "last_seen": now,
                },
            )
            pipe.expire(participant_key, self.PARTICIPANT_TTL_SECONDS)
            pipe.expire(room_key, self.PARTICIPANT_TTL_SECONDS)
            await pipe.execute()

        logger.info(
            "Participant marked online",
            room_id=room_id,
            user_id=user_id,
        )

    # --------------------------------------------------

    async def heartbeat(
        self,
        *,
        room_id: str,
        user_id: str,
    ) -> None:
        """
        Refresh TTL to indicate participant is still alive.
        """

        participant_key = self._participant_key(room_id, user_id)
        now = datetime.now(timezone.utc).isoformat()

        await redis_client.hset(
            participant_key,
            "last_seen",
            now,
        )
        await redis_client.expire(
            participant_key,
            self.PARTICIPANT_TTL_SECONDS,
        )

        logger.debug(
            "Presence heartbeat",
            room_id=room_id,
            user_id=user_id,
        )

    # --------------------------------------------------

    async def mark_left(
        self,
        *,
        room_id: str,
        user_id: str,
    ) -> None:
        """
        Explicit leave (best-effort).
        """

        room_key = self._room_key(room_id)
        participant_key = self._participant_key(room_id, user_id)

        async with redis_client.pipeline(transaction=True) as pipe:
            pipe.srem(room_key, user_id)
            pipe.delete(participant_key)
            await pipe.execute()

        logger.info(
            "Participant marked offline",
            room_id=room_id,
            user_id=user_id,
        )

    # --------------------------------------------------

    async def list_online(
        self,
        *,
        room_id: str,
    ) -> list[str]:
        """
        List currently online participants.
        """

        room_key = self._room_key(room_id)
        users = await redis_client.smembers(room_key)

        logger.debug(
            "Fetched online participants",
            room_id=room_id,
            count=len(users),
        )

        return list(users)
    # --------------------------------------------------