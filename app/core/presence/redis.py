import redis.asyncio as redis
from app.core.settings import settings

# Single shared Redis client
redis_client = redis.from_url(
    settings.redis_url,
    decode_responses=True,
)
