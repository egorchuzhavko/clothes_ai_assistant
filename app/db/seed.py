from sqlalchemy import delete, func, select

from app.core.config import settings
from app.db.catalog_seed import SEED_PRODUCTS
from app.db.models import Product, ProductVariant
from app.db.session import AsyncSessionLocal


async def _insert_catalog(session) -> None:
    for raw in SEED_PRODUCTS:
        row = dict(raw)
        sizes = row.pop("sizes")
        p = Product(**row)
        session.add(p)
        await session.flush()
        for size, stock in sizes:
            session.add(
                ProductVariant(product_id=p.id, size=size, stock=stock)
            )


async def seed_catalog_if_empty() -> None:
    async with AsyncSessionLocal() as session:
        cnt = await session.scalar(select(func.count()).select_from(Product))
        if cnt and cnt > 0:
            return

        await _insert_catalog(session)
        await session.commit()


async def seed_catalog_replace_all() -> None:
    """Удаляет все товары и варианты (CASCADE) и заново заливает SEED_PRODUCTS."""
    async with AsyncSessionLocal() as session:
        await session.execute(delete(Product))
        await _insert_catalog(session)
        await session.commit()


async def backfill_product_embeddings() -> None:
    if not settings.openrouter_api_key.strip():
        return
    from app.services.embedding_client import get_embedding_client

    ec = get_embedding_client()
    async with AsyncSessionLocal() as session:
        r = await session.execute(
            select(Product).where(Product.embedding.is_(None))
        )
        products = list(r.scalars().all())
        if not products:
            return
        texts = [
            (
                f"{p.name}. {p.description or ''} [{p.category}] "
                f"{p.brand or ''}"
            ).strip()
            for p in products
        ]
        vectors = await ec.embed_many(texts)
        for p, vec in zip(products, vectors):
            p.embedding = vec
        await session.commit()
