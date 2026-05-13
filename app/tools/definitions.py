search_products_tool = {
    "type": "function",
    "function": {
        "name": "search_products",
        "description": (
            "Поиск в каталоге магазина. Ответ — JSON-объект: items (массив позиций), catalog_empty (bool). "
            "У каждой позиции есть availability_label: «в наличии» или «под заказ» (нет ни одного размера на складе). "
            "В сообщении пользователю сразу после названия товара из каталога дописывай в скобках ровно текст из "
            "availability_label, например: Кроссовки X (в наличии). Если catalog_empty true — в поле web_autofill "
            "может прийти краткий результат автопоиска в интернете; используй его и отметь ориентиры как "
            "«название или описание (под заказ)», если это не строка из items. При общих формулировках вызывай "
            "с category или query и limit 8–10. Не придумывай товары вне items."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "category": {
                    "type": "string",
                    "description": "Категория: кроссовки, джинсы, куртка, платье, футболка, худи и т.п.",
                },
                "color": {"type": "string", "description": "Цвет или оттенок"},
                "season": {
                    "type": "string",
                    "description": "Сезон: spring, summer, autumn, winter или all",
                    "enum": ["spring", "summer", "autumn", "winter", "all"],
                },
                "gender": {
                    "type": "string",
                    "description": "Пол: male, female, unisex",
                    "enum": ["male", "female", "unisex"],
                },
                "occasion": {"type": "string", "description": "Повод: спорт, офис, casual, вечер и т.д."},
                "min_price": {"type": "number"},
                "max_price": {"type": "number"},
                "size": {"type": "string", "description": "Размер (S, M, L, 42 и т.д.) — отфильтрует по наличию"},
                "query": {
                    "type": "string",
                    "description": (
                        "Свободный запрос: по смыслу ищется по описанию товаров (эмбеддинги), "
                        "плюс при необходимости по подстроке в каталоге. Удобно для «что-то лёгкое на лето», "
                        "«на офис неформально» и т.п."
                    ),
                },
                "in_stock_only": {"type": "boolean", "default": True},
                "limit": {"type": "integer", "description": "Сколько позиций вернуть (по умолчанию до 10)", "default": 10},
            },
            "required": [],
        },
    },
}

web_search_tool = {
    "type": "function",
    "function": {
        "name": "web_search",
        "description": (
            "Интернет: тренды, рынок, бренды, цены в мире. Обязательно вызывай, если search_products вернул "
            "catalog_empty или пользователь хочет то, чего нет в items. В тексте для пользователя любые "
            "модели/цены только из внешних источников помечай как «… (под заказ)», не выдавай за полку магазина."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "Короткий поисковый запрос на русском или английском",
                }
            },
            "required": ["query"],
        },
    },
}

add_to_cart_tool = {
    "type": "function",
    "function": {
        "name": "add_to_cart",
        "description": (
            "Добавить в корзину товар из каталога по id из элемента массива items ответа search_products. Размер — "
            "если у товара несколько размеров — бери выбранный пользователем или первый доступный из variants."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "product_id": {"type": "integer"},
                "size": {
                    "type": "string",
                    "description": "Размер; если пользователь не назвал — можно не передавать, возьмётся первый доступный",
                },
                "quantity": {"type": "integer", "default": 1},
            },
            "required": ["product_id"],
        },
    },
}

remove_from_cart_tool = {
    "type": "function",
    "function": {
        "name": "remove_from_cart",
        "description": "Убрать позицию из корзины по product_id; при нескольких размерах уточни size.",
        "parameters": {
            "type": "object",
            "properties": {
                "product_id": {"type": "integer"},
                "size": {"type": "string", "description": "Если не указать — удалится первая строка с этим product_id"},
            },
            "required": ["product_id"],
        },
    },
}

get_cart_tool = {
    "type": "function",
    "function": {
        "name": "get_cart",
        "description": (
            "Показать корзину и сумму. Вызывай перед оформлением заказа или когда пользователь спрашивает, "
            "что он набрал."
        ),
        "parameters": {"type": "object", "properties": {}, "required": []},
    },
}

clear_cart_tool = {
    "type": "function",
    "function": {
        "name": "clear_cart",
        "description": "Очистить корзину, если пользователь передумал полностью.",
        "parameters": {"type": "object", "properties": {}, "required": []},
    },
}

submit_preorder_request_tool = {
    "type": "function",
    "function": {
        "name": "submit_preorder_request",
        "description": (
            "Зафиксировать заявку «под заказ» только если пользователь явно хочет заказать/оформить заявку через "
            "магазин (не при простом подборе или вопросах «что есть») и уже назвал контакт (телефон, @telegram, email) "
            "или только что прислал его по твоей просьбе после явного намерения заказать. Не вызывай без контакта и "
            "без явного желания оформить заказ."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "contact": {
                    "type": "string",
                    "description": "Как связаться: телефон, @ник в Telegram, email",
                },
                "customer_name": {
                    "type": "string",
                    "description": "Имя, если пользователь назвал",
                },
                "request_summary": {
                    "type": "string",
                    "description": "Что ищем под заказ: модель, бренд, размер, цвет, бюджет одной строкой",
                },
            },
            "required": ["contact", "request_summary"],
        },
    },
}

tools = [
    search_products_tool,
    web_search_tool,
    add_to_cart_tool,
    remove_from_cart_tool,
    get_cart_tool,
    clear_cart_tool,
    submit_preorder_request_tool,
]
