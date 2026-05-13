import uuid
import json
from typing import List, Dict, Any
from app.services.redis_client import RedisClient
from app.core.config import settings

class ChatSession:
    @staticmethod
    def _session_key(session_id: str) -> str:
        return f"chat:session:{session_id}"

    @staticmethod
    def _history_key(session_id: str) -> str:
        return f"chat:history:{session_id}"

    @staticmethod
    async def create_session() -> str:
        session_id = str(uuid.uuid4())
        redis = await RedisClient.get_client()
        await redis.set(
            ChatSession._session_key(session_id),
            "active",
            ex=settings.chat_session_ttl_seconds
        )
        return session_id

    @staticmethod
    async def add_message(session_id: str, role: str, content: str):
        redis = await RedisClient.get_client()
        pipe = redis.pipeline()
        pipe.set(
            ChatSession._session_key(session_id),
            "active",
            ex=settings.chat_session_ttl_seconds,
        )
        pipe.rpush(
            ChatSession._history_key(session_id),
            json.dumps({"role": role, "content": content})
        )
        pipe.ltrim(
            ChatSession._history_key(session_id),
            -settings.chat_history_max_length,
            -1
        )
        pipe.expire(ChatSession._history_key(session_id), settings.chat_session_ttl_seconds)
        await pipe.execute()

    @staticmethod
    async def get_history(session_id: str, limit: int = 10) -> List[Dict[str, str]]:
        redis = await RedisClient.get_client()
        items = await redis.lrange(ChatSession._history_key(session_id), -limit, -1)
        history = []
        for item in items:
            try:
                history.append(json.loads(item))
            except Exception:
                pass
        return history

    @staticmethod
    async def session_exists(session_id: str) -> bool:
        redis = await RedisClient.get_client()
        return await redis.exists(ChatSession._session_key(session_id)) == 1