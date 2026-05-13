import json
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, Optional

from app.core.config import settings
from app.services.redis_client import RedisClient


class PreorderService:
    @staticmethod
    def _session_key(session_id: str) -> str:
        return f"preorder:latest:{session_id}"

    @staticmethod
    def _log_key() -> str:
        return "preorder:log"

    @staticmethod
    async def submit(
        session_id: str,
        *,
        contact: str,
        request_summary: str,
        customer_name: Optional[str] = None,
    ) -> Dict[str, Any]:
        contact = (contact or "").strip()
        request_summary = (request_summary or "").strip()
        if not contact:
            return {"ok": False, "error": "Нужен контакт для связи"}
        if not request_summary:
            return {
                "ok": False,
                "error": "Нужно краткое описание желаемой позиции",
            }

        ref = str(uuid.uuid4())[:8].upper()
        payload: Dict[str, Any] = {
            "reference": ref,
            "session_id": session_id,
            "contact": contact,
            "customer_name": (customer_name or "").strip() or None,
            "request_summary": request_summary,
            "created_at": datetime.now(timezone.utc).isoformat(),
        }

        redis = await RedisClient.get_client()
        key = PreorderService._session_key(session_id)
        await redis.set(key, json.dumps(payload, ensure_ascii=False))
        await redis.expire(key, settings.chat_session_ttl_seconds)
        log_key = PreorderService._log_key()
        await redis.rpush(log_key, json.dumps(payload, ensure_ascii=False))
        await redis.ltrim(log_key, -200, -1)
        log_ttl = settings.chat_session_ttl_seconds * 24
        await redis.expire(log_key, log_ttl)

        return {"ok": True, "reference": ref, "message": "Заявка принята"}

    @staticmethod
    async def get_latest(session_id: str) -> Optional[Dict[str, Any]]:
        redis = await RedisClient.get_client()
        raw = await redis.get(PreorderService._session_key(session_id))
        if not raw:
            return None
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            return None
