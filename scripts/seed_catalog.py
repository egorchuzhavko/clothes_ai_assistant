#!/usr/bin/env python3
"""
Заполнить каталог из app/db/catalog_seed.py.

Без флагов: добавляет товары только если таблица products пуста.
С --force: удаляет все товары и заливает каталог заново.

Нужны POSTGRES_URL и (опционально) OPENROUTER_API_KEY для эмбеддингов.
Запуск из корня репозитория::

    python scripts/seed_catalog.py
    python scripts/seed_catalog.py --force
"""

from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))


async def _run(force: bool) -> None:
    from app.db.seed import (
        backfill_product_embeddings,
        seed_catalog_if_empty,
        seed_catalog_replace_all,
    )

    if force:
        await seed_catalog_replace_all()
        print("Каталог перезаписан (все старые товары удалены).")
    else:
        await seed_catalog_if_empty()
        print("Каталог: добавлены товары, если база была пуста.")

    await backfill_product_embeddings()
    print("Эмбеддинги обновлены (если задан OPENROUTER_API_KEY).")


def main() -> None:
    p = argparse.ArgumentParser(
        description="Заполнить каталог (см. docstring модуля).",
    )
    p.add_argument(
        "--force",
        action="store_true",
        help="Удалить текущий каталог и залить SEED_PRODUCTS с нуля",
    )
    args = p.parse_args()
    asyncio.run(_run(args.force))


if __name__ == "__main__":
    main()
