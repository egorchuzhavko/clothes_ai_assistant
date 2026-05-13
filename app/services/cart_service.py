import json
from typing import Any, Dict, List, Optional

from app.services.redis_client import RedisClient
from app.core.config import settings


class CartService:
    @staticmethod
    def _cart_key(session_id: str) -> str:
        return f"cart:items:{session_id}"

    @staticmethod
    async def get_cart(session_id: str) -> List[Dict[str, Any]]:
        redis = await RedisClient.get_client()
        raw = await redis.get(CartService._cart_key(session_id))
        if not raw:
            return []
        try:
            data = json.loads(raw)
            return data if isinstance(data, list) else []
        except json.JSONDecodeError:
            return []

    @staticmethod
    async def _save(session_id: str, items: List[Dict[str, Any]]) -> None:
        redis = await RedisClient.get_client()
        key = CartService._cart_key(session_id)
        if not items:
            await redis.delete(key)
            return
        await redis.set(key, json.dumps(items, ensure_ascii=False))
        await redis.expire(key, settings.chat_session_ttl_seconds)

    @staticmethod
    async def add_item(
        session_id: str,
        *,
        product_id: int,
        name: str,
        brand: Optional[str],
        price: float,
        size: str,
        quantity: int = 1,
    ) -> List[Dict[str, Any]]:
        items = await CartService.get_cart(session_id)
        for line in items:
            if line.get("product_id") == product_id and line.get("size") == size:
                line["quantity"] = int(line.get("quantity", 1)) + quantity
                await CartService._save(session_id, items)
                return items
        items.append(
            {
                "product_id": product_id,
                "name": name,
                "brand": brand,
                "price": float(price),
                "size": size,
                "quantity": quantity,
            }
        )
        await CartService._save(session_id, items)
        return items

    @staticmethod
    async def remove_item(session_id: str, product_id: int, size: Optional[str] = None) -> List[Dict[str, Any]]:
        items = await CartService.get_cart(session_id)
        new_items: List[Dict[str, Any]] = []
        removed = False
        for line in items:
            if not removed and line.get("product_id") == product_id:
                if size is None or line.get("size") == size:
                    removed = True
                    continue
            new_items.append(line)
        await CartService._save(session_id, new_items)
        return new_items

    @staticmethod
    async def clear(session_id: str) -> None:
        redis = await RedisClient.get_client()
        await redis.delete(CartService._cart_key(session_id))

    @staticmethod
    def summarize(items: List[Dict[str, Any]]) -> Dict[str, Any]:
        total = 0.0
        for line in items:
            qty = int(line.get("quantity", 1))
            total += float(line.get("price", 0)) * qty
        return {"lines": items, "total": round(total, 2), "currency": "RUB"}
