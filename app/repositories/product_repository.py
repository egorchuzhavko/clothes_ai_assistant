from typing import List, Optional

from sqlalchemy import and_, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.db.models import Product, ProductVariant


def _normalize_gender(value: Optional[str]) -> Optional[str]:
    if not value:
        return None
    v = str(value).strip().lower()
    mapping = {
        "мужской": "male",
        "мужчина": "male",
        "м": "male",
        "male": "male",
        "женский": "female",
        "женщина": "female",
        "ж": "female",
        "female": "female",
        "унисекс": "unisex",
        "unisex": "unisex",
    }
    return mapping.get(v, v if v in ("male", "female", "unisex") else None)


def _normalize_season(value: Optional[str]) -> Optional[str]:
    if not value:
        return None
    v = str(value).strip().lower()
    mapping = {
        "весна": "spring",
        "лето": "summer",
        "осень": "autumn",
        "зима": "winter",
        "всесезон": "all",
        "всесезонный": "all",
        "spring": "spring",
        "summer": "summer",
        "autumn": "autumn",
        "winter": "winter",
        "all": "all",
    }
    return mapping.get(v, v if v in ("spring", "summer", "autumn", "winter", "all") else None)


class ProductRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_by_id(self, product_id: int) -> Optional[Product]:
        q = (
            select(Product)
            .where(Product.id == product_id)
            .options(selectinload(Product.variants))
        )
        r = await self.session.execute(q)
        return r.scalar_one_or_none()

    async def search_products(
        self,
        category: str = None,
        color: str = None,
        season: str = None,
        gender: str = None,
        occasion: str = None,
        min_price: float = None,
        max_price: float = None,
        size: str = None,
        query: str = None,
        in_stock_only: bool = True,
        embedding: Optional[List[float]] = None,
        limit: int = 20,
        offset: int = 0,
    ):
        gender = _normalize_gender(gender)
        season = _normalize_season(season)

        stmt = select(Product).options(selectinload(Product.variants))
        filters = []

        if category and str(category).strip():
            term = f"%{category.strip()}%"
            filters.append(
                or_(
                    Product.category.ilike(term),
                    Product.name.ilike(term),
                )
            )

        if color and str(color).strip():
            filters.append(Product.color.ilike(f"%{color.strip()}%"))

        if season and season != "all":
            filters.append(Product.season == season)

        if gender:
            filters.append(Product.gender == gender)

        if occasion and str(occasion).strip():
            filters.append(Product.occasion.ilike(f"%{occasion.strip()}%"))

        if query and str(query).strip() and embedding is None:
            qterm = f"%{query.strip()}%"
            filters.append(
                or_(
                    Product.name.ilike(qterm),
                    Product.description.ilike(qterm),
                    Product.brand.ilike(qterm),
                )
            )

        if min_price is not None:
            filters.append(Product.price >= min_price)
        if max_price is not None:
            filters.append(Product.price <= max_price)

        if size or in_stock_only:
            subq = select(ProductVariant.product_id).distinct()
            subq_filters = []
            if size and str(size).strip():
                su = size.strip().upper()
                subq_filters.append(func.upper(ProductVariant.size) == su)
            if in_stock_only:
                subq_filters.append(ProductVariant.stock > 0)
            if subq_filters:
                subq = subq.filter(and_(*subq_filters))
            filters.append(Product.id.in_(subq))

        if filters:
            stmt = stmt.filter(and_(*filters))

        if embedding is not None:
            stmt = stmt.filter(Product.embedding.isnot(None)).order_by(
                Product.embedding.cosine_distance(embedding)
            )
        else:
            stmt = stmt.order_by(Product.id)

        stmt = stmt.offset(offset).limit(limit)
        result = await self.session.execute(stmt)
        return list(result.scalars().unique().all())
