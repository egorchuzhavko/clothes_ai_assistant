from typing import Any, Dict, Optional

from app.core.config import settings
from app.db.session import AsyncSessionLocal
from app.repositories.product_repository import ProductRepository
from app.services.cart_service import CartService
from app.services.embedding_client import get_embedding_client
from app.services.preorder_service import PreorderService


def serialize_product(p) -> Dict[str, Any]:
    variants = []
    for v in sorted(p.variants or [], key=lambda x: (len(x.size or ""), x.size or "")):
        variants.append({"size": v.size, "stock": int(v.stock or 0)})
    has_stock = any(int(v.stock or 0) > 0 for v in (p.variants or []))
    availability_label = "в наличии" if has_stock else "под заказ"
    return {
        "id": p.id,
        "name": p.name,
        "category": p.category,
        "brand": p.brand,
        "color": p.color,
        "season": p.season,
        "gender": p.gender,
        "occasion": p.occasion,
        "price": p.price,
        "description": (p.description or "")[:500],
        "image_url": p.image_url,
        "variants": variants,
        "availability_label": availability_label,
    }


class AgentToolExecutor:
    def __init__(self) -> None:
        self._tavily = None
        try:
            from app.services.tavily_client import TavilyClient

            self._tavily = TavilyClient() if (settings.tavily_api_key or "").strip() else None
        except Exception:
            self._tavily = None

    async def dispatch(self, session_id: str, name: Optional[str], args: Dict[str, Any]) -> Any:
        if name == "search_products":
            return await self.search_products(args)
        if name == "web_search":
            return await self.web_search(args)
        if name == "add_to_cart":
            return await self.add_to_cart(session_id, args)
        if name == "remove_from_cart":
            return await self.remove_from_cart(session_id, args)
        if name == "get_cart":
            return await self.get_cart(session_id)
        if name == "clear_cart":
            await CartService.clear(session_id)
            return {"ok": True, "message": "Корзина очищена"}
        if name == "submit_preorder_request":
            return await PreorderService.submit(
                session_id,
                contact=str(args.get("contact") or ""),
                request_summary=str(args.get("request_summary") or ""),
                customer_name=args.get("customer_name"),
            )
        return {"error": f"Неизвестный инструмент: {name}"}

    async def search_products(self, args: Dict[str, Any]) -> Any:
        limit = int(args.get("limit") or 10)
        limit = max(1, min(limit, 20))
        q_raw = (args.get("query") or "").strip()
        query_vec = None
        if len(q_raw) >= 2 and settings.openrouter_api_key.strip():
            try:
                query_vec = await get_embedding_client().embed_text(q_raw)
            except Exception:
                query_vec = None

        stock = bool(args.get("in_stock_only", True))

        async def _search(
            embedding,
            ilike_query: Optional[str],
            in_stock_only: bool,
        ):
            async with AsyncSessionLocal() as session:
                repo = ProductRepository(session)
                return await repo.search_products(
                    category=args.get("category"),
                    color=args.get("color"),
                    season=args.get("season"),
                    gender=args.get("gender"),
                    occasion=args.get("occasion"),
                    min_price=args.get("min_price"),
                    max_price=args.get("max_price"),
                    size=args.get("size"),
                    query=ilike_query,
                    embedding=embedding,
                    in_stock_only=in_stock_only,
                    limit=limit,
                )

        ilike = None if query_vec is not None else (q_raw or None)
        products = await _search(query_vec, ilike, stock)
        if not products and query_vec is not None:
            products = await _search(None, q_raw or None, stock)
        if not products and stock:
            products = await _search(query_vec, ilike, False)
            if not products and query_vec is not None:
                products = await _search(None, q_raw or None, False)

        items = [serialize_product(p) for p in products]
        payload: Dict[str, Any] = {
            "items": items,
            "catalog_empty": len(items) == 0,
        }
        if not items and self._tavily:
            ws = (q_raw or (args.get("category") or "")).strip()
            if not ws:
                ws = "мода обувь тренды 2025"
            try:
                payload["web_autofill"] = await self._tavily.search(ws[:400])
            except Exception:
                payload["web_autofill"] = None
        elif not items:
            payload["note"] = (
                "Каталог пуст по этому запросу; веб-поиск недоступен без ключа API — "
                "вызови web_search вручную, если ключ есть у сервера."
            )
        return payload

    async def web_search(self, args: Dict[str, Any]) -> Any:
        q = (args.get("query") or "").strip()
        if not q:
            return {"answer": "", "note": "Пустой запрос"}
        if not self._tavily:
            return {
                "answer": "",
                "note": (
                    "Веб-поиск недоступен (нет ключа API). Опирайся на каталог и общие знания, "
                    "не выдумывай конкретные цены внешних магазинов."
                ),
            }
        try:
            text = await self._tavily.search(q)
            return {"answer": text or "", "query": q}
        except Exception as e:
            return {"answer": "", "error": str(e), "query": q}

    def _pick_variant_size(self, product, requested: Optional[str]) -> Optional[str]:
        variants = [v for v in (product.variants or []) if int(v.stock or 0) > 0]
        if not variants:
            return None
        if requested and str(requested).strip():
            ru = requested.strip().upper()
            for v in variants:
                if (v.size or "").strip().upper() == ru:
                    return v.size
        return variants[0].size

    async def add_to_cart(self, session_id: str, args: Dict[str, Any]) -> Any:
        pid = args.get("product_id")
        if pid is None:
            return {"error": "Нужен product_id"}
        qty = int(args.get("quantity") or 1)
        if qty < 1:
            qty = 1
        async with AsyncSessionLocal() as session:
            repo = ProductRepository(session)
            product = await repo.get_by_id(int(pid))
            if not product:
                return {"error": "Товар не найден"}
            size = self._pick_variant_size(product, args.get("size"))
            if not size:
                return {"error": "Нет в наличии ни одного размера"}
            await CartService.add_item(
                session_id,
                product_id=product.id,
                name=product.name,
                brand=product.brand,
                price=float(product.price),
                size=size,
                quantity=qty,
            )
        summary = CartService.summarize(await CartService.get_cart(session_id))
        return {"ok": True, "added_size": size, "cart": summary}

    async def remove_from_cart(self, session_id: str, args: Dict[str, Any]) -> Any:
        pid = args.get("product_id")
        if pid is None:
            return {"error": "Нужен product_id"}
        size = args.get("size")
        items = await CartService.remove_item(
            session_id, int(pid), size=str(size).strip() if size else None
        )
        return CartService.summarize(items)

    async def get_cart(self, session_id: str) -> Any:
        items = await CartService.get_cart(session_id)
        return CartService.summarize(items)


_executor: Optional[AgentToolExecutor] = None


def get_tool_executor() -> AgentToolExecutor:
    global _executor
    if _executor is None:
        _executor = AgentToolExecutor()
    return _executor
