from contextlib import asynccontextmanager
from fastapi import FastAPI, WebSocket
from fastapi.middleware.cors import CORSMiddleware
from app.api.routes import session as session_router
from app.api.websocket.chat import ChatWebSocket
from app.db.base import Base
from app.db.session import engine
from app.db.session import init_vector_extension
from app.db.seed import backfill_product_embeddings, seed_catalog_if_empty

@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_vector_extension()
    
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    await seed_catalog_if_empty()
    await backfill_product_embeddings()
    yield

app = FastAPI(lifespan=lifespan, title="Clothing AI Assistant")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(session_router.router)

@app.websocket("/chat")
async def websocket_chat(websocket: WebSocket):
    handler = ChatWebSocket(websocket)
    await handler.handle()