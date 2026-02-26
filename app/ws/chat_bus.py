import asyncio
import json
import structlog
from redis.asyncio import Redis

from app.core.settings import settings

logger = structlog.get_logger("ws.chat_bus")


class ChatBus:
    def __init__(self):
        self._redis: Redis | None = None
        self._pubsub = None
        self._task: asyncio.Task | None = None
        self._started = False
        self._handler = None

    @property
    def enabled(self) -> bool:
        return bool(settings.chat_enabled and settings.chat_use_redis and settings.redis_url)

    async def start(self, message_handler):
        if not self.enabled or self._started:
            return
        self._handler = message_handler
        try:
            self._redis = Redis.from_url(settings.redis_url, decode_responses=True)
            self._pubsub = self._redis.pubsub()
            pattern = f"{settings.chat_redis_channel_prefix}*"
            await self._pubsub.psubscribe(pattern)
            self._task = asyncio.create_task(self._consume_loop(), name="chat-bus-consumer")
            self._started = True
            logger.info("Chat bus started", pattern=pattern)
        except Exception as exc:
            self._redis = None
            self._pubsub = None
            self._task = None
            self._started = False
            logger.warning("Chat bus disabled (redis unavailable)", error=str(exc))

    async def stop(self):
        if not self._started:
            return
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
        if self._pubsub:
            await self._pubsub.close()
        if self._redis:
            await self._redis.close()
        self._task = None
        self._pubsub = None
        self._redis = None
        self._started = False
        logger.info("Chat bus stopped")

    async def publish_room_event(self, room_id: str, payload: dict):
        if not self.enabled or not self._redis:
            return False
        channel = f"{settings.chat_redis_channel_prefix}{room_id}"
        await self._redis.publish(channel, json.dumps(payload))
        return True

    async def _consume_loop(self):
        while True:
            message = await self._pubsub.get_message(ignore_subscribe_messages=True, timeout=1.0)
            if not message:
                await asyncio.sleep(0.05)
                continue
            try:
                data = json.loads(message.get("data") or "{}")
                if self._handler:
                    await self._handler(data)
            except Exception as exc:
                logger.warning("Failed to process chat bus message", error=str(exc))
