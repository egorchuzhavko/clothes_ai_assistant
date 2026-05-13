from fastapi import APIRouter, HTTPException
from app.services.chat_session import ChatSession

router = APIRouter(prefix="/session", tags=["session"])

@router.post("/start")
async def start_session():
    session_id = await ChatSession.create_session()
    return {"session_id": session_id}