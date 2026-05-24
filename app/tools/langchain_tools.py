from __future__ import annotations

import json
import os
from typing import Any, List, Optional

from langchain_core.runnables import RunnableConfig
from langchain_core.tools import BaseTool, tool

from app.core.config import settings
from app.services import catalog_service


def _session_id(config: RunnableConfig) -> str:
    sid = (config.get("configurable") or {}).get("session_id")
    if not sid:
        raise ValueError("session_id не передан в config.configurable")
    return str(sid)


def _dump(data: Any) -> str:
    return json.dumps(data, ensure_ascii=False)


def _apply_tavily_proxy_env() -> None:
    proxy = (settings.tavily_proxy or "").strip()
    if proxy:
        os.environ["HTTP_PROXY"] = proxy
        os.environ["HTTPS_PROXY"] = proxy


@tool
async def search_products(
    category: Optional[str] = None,
    color: Optional[str] = None,
    season: Optional[str] = None,
    gender: Optional[str] = None,
    occasion: Optional[str] = None,
    min_price: Optional[float] = None,
    max_price: Optional[float] = None,
    size: Optional[str] = None,
    query: Optional[str] = None,
    in_stock_only: bool = True,
    limit: int = 10,
) -> str:
    """Поиск в каталоге магазина. Ответ: items, catalog_empty, availability_label у каждой позиции."""
    args = {
        "category": category,
        "color": color,
        "season": season,
        "gender": gender,
        "occasion": occasion,
        "min_price": min_price,
        "max_price": max_price,
        "size": size,
        "query": query,
        "in_stock_only": in_stock_only,
        "limit": limit,
    }
    return _dump(await catalog_service.search_products(args))


@tool
async def add_to_cart(
    product_id: int,
    size: Optional[str] = None,
    quantity: int = 1,
    *,
    config: RunnableConfig,
) -> str:
    """Добавить в корзину по product_id из search_products."""
    sid = _session_id(config)
    return _dump(
        await catalog_service.add_to_cart(
            sid, {"product_id": product_id, "size": size, "quantity": quantity}
        )
    )


@tool
async def remove_from_cart(
    product_id: int,
    size: Optional[str] = None,
    *,
    config: RunnableConfig,
) -> str:
    """Убрать позицию из корзины."""
    sid = _session_id(config)
    return _dump(
        await catalog_service.remove_from_cart(
            sid, {"product_id": product_id, "size": size}
        )
    )


@tool
async def get_cart(*, config: RunnableConfig) -> str:
    """Показать корзину и сумму в рублях."""
    return _dump(await catalog_service.get_cart(_session_id(config)))


@tool
async def clear_cart(*, config: RunnableConfig) -> str:
    """Очистить корзину."""
    return _dump(await catalog_service.clear_cart(_session_id(config)))


@tool
async def submit_preorder_request(
    contact: str,
    request_summary: str,
    customer_name: Optional[str] = None,
    *,
    config: RunnableConfig,
) -> str:
    """Заявка «под заказ» только при явном желании заказать и наличии контакта."""
    sid = _session_id(config)
    return _dump(
        await catalog_service.submit_preorder(
            sid, contact, request_summary, customer_name
        )
    )


def get_all_tools() -> List[BaseTool]:
    tools: List[BaseTool] = [
        search_products,
        add_to_cart,
        remove_from_cart,
        get_cart,
        clear_cart,
        submit_preorder_request,
    ]
    key = (settings.tavily_api_key or "").strip()
    if key:
        _apply_tavily_proxy_env()
        os.environ.setdefault("TAVILY_API_KEY", key)
        from langchain_community.tools.tavily_search import TavilySearchResults

        tools.append(
            TavilySearchResults(
                max_results=3,
                tavily_api_key=key,
            )
        )
    return tools
