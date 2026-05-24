from __future__ import annotations

from typing import Any, Dict, List, Optional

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


async def search_products(args: Dict[str, Any]) -> Dict[str, Any]:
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
    if not items:
        if settings.tavily_api_key.strip():
            payload["hint"] = (
                "catalog_empty: если у пользователя уже есть категория и детали "
                "(бюджет, размер, стиль, цвет, сезон) — вызови tavily_search_results."
            )
        else:
            payload["note"] = (
                "Каталог пуст; веб-поиск недоступен (нет TAVILY_API_KEY)."
            )
    return payload


def _pick_variant_size(product, requested: Optional[str]) -> Optional[str]:
    variants = [v for v in (product.variants or []) if int(v.stock or 0) > 0]
    if not variants:
        return None
    if requested and str(requested).strip():
        ru = requested.strip().upper()
        for v in variants:
            if (v.size or "").strip().upper() == ru:
                return v.size
    return variants[0].size


async def add_to_cart(session_id: str, args: Dict[str, Any]) -> Dict[str, Any]:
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
        size = _pick_variant_size(product, args.get("size"))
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


async def remove_from_cart(session_id: str, args: Dict[str, Any]) -> Dict[str, Any]:
    pid = args.get("product_id")
    if pid is None:
        return {"error": "Нужен product_id"}
    size = args.get("size")
    items = await CartService.remove_item(
        session_id, int(pid), size=str(size).strip() if size else None
    )
    return CartService.summarize(items)


async def get_cart(session_id: str) -> Dict[str, Any]:
    items = await CartService.get_cart(session_id)
    return CartService.summarize(items)


async def clear_cart(session_id: str) -> Dict[str, Any]:
    await CartService.clear(session_id)
    return {"ok": True, "message": "Корзина очищена"}


async def submit_preorder(
    session_id: str,
    contact: str,
    request_summary: str,
    customer_name: Optional[str] = None,
) -> Dict[str, Any]:
    return await PreorderService.submit(
        session_id,
        contact=contact,
        request_summary=request_summary,
        customer_name=customer_name,
    )
