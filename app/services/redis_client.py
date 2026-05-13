import redis.asyncio as redis
from app.core.config import settings

class RedisClient:
    _client = None

    @classmethod
    async def get_client(cls):
        if cls._client is None:
            cls._client = redis.from_url(settings.redis_url, decode_responses=True)
        return cls._client