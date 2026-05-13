import json
import traceback

from typing import Optional

from fastapi import WebSocket, WebSocketDisconnect

from app.services.agent import ClothingAgent
from app.services.chat_session import ChatSession

_agent: Optional[ClothingAgent] = None


def _get_agent() -> ClothingAgent:
    global _agent
    if _agent is None:
        _agent = ClothingAgent()
    return _agent


class ChatWebSocket:
    def __init__(self, websocket: WebSocket):
        self.websocket = websocket
        self.session_id = None

    async def handle(self):
        await self.websocket.accept()
        try:
            data = await self.websocket.receive_text()
            msg = json.loads(data)
            self.session_id = msg.get("session_id")
            if not self.session_id or not await ChatSession.session_exists(
                self.session_id
            ):
                await self.websocket.send_json({"error": "Invalid session_id"})
                await self.websocket.close()
                return

            await self.websocket.send_json(
                {"status": "connected", "session_id": self.session_id}
            )

            while True:
                user_msg = await self.websocket.receive_text()
                user_data = json.loads(user_msg)
                content = user_data.get("message")
                if not content:
                    continue

                history = await ChatSession.get_history(self.session_id, limit=30)
                await ChatSession.add_message(self.session_id, "user", content)

                agent = _get_agent()

                async def emit_preface(text: str) -> None:
                    await self.websocket.send_json(
                        {"role": "assistant", "content": text, "partial": True}
                    )

                preface, reply = await agent.process_message(
                    self.session_id, content, history, emit=emit_preface
                )

                if preface:
                    await ChatSession.add_message(
                        self.session_id, "assistant", preface
                    )
                await ChatSession.add_message(self.session_id, "assistant", reply)
                await self.websocket.send_json(
                    {"role": "assistant", "content": reply}
                )

        except WebSocketDisconnect:
            pass
        except Exception:
            traceback.print_exc()
            await self.websocket.close()
