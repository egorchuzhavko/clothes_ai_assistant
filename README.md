# clothes_ai_assistant

Окружение

Скопировать .env.example в .env, задать ключи. POSTGRES_URL и REDIS_URL в примере под docker-compose: Postgres с хоста на порту 5433, Redis на 6380. OPENROUTER_API_KEY обязателен для LLM и эмбеддингов. TAVILY_API_KEY и TAVILY_PROXY опционально (внешний поиск; без VPN/прокси Tavily может отвечать 403).

Инфраструктура

docker compose up -d postgres redis

или

docker compose up -d

Миграции БД

Postgres доступен по POSTGRES_URL. Корень репозитория, зависимости из requirements.txt установлены.

alembic upgrade head

Заполнение каталога

Postgres запущен, схема есть (после миграций или create_all). Корень репозитория.

python scripts/seed_catalog.py

Товары добавляются только если products пуста. Полная перезапись каталога:

python scripts/seed_catalog.py --force

Запуск приложения

Локально: Redis и Postgres подняты, .env готов. Агент: LangChain (ChatOpenAI → OpenRouter) + langgraph.prebuilt.create_react_agent; веб-поиск через langchain_community (Tavily).

pip install -r requirements.txt
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

Compose: приложение на порту 8000. Скрипты с хоста используют в .env localhost:5433 и localhost:6380; в compose сервис app подставляет свои URL к postgres и redis внутри сети.
