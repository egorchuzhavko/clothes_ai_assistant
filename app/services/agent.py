from typing import Any, Awaitable, Callable, Dict, List, Optional, Tuple

from app.agents.graph import clothing_graph, extract_assistant_text
from app.services.llm_client import OpenRouterClient

PREFACE_SYSTEM = (
    "Ты консультант в магазине одежды. Ниже — история чата и последнее сообщение пользователя.\n"
    "Ответь ОДНОЙ короткой живой фразой по-русски (до 18 слов): что сейчас сделаешь — "
    "подумаешь, глянешь каталог, уточнишь размер или бюджет, поищешь в интернете тренды и т.п.\n"
    "Запрещено: шаблонные приветствия, списки, цены, названия товаров, новые вопросы пользователю — "
    "только твоя мысль вслух про следующий шаг."
)


def _history_to_messages(history: List[Dict]) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    for h in history:
        role = h.get("role")
        content = h.get("content")
        if role not in ("user", "assistant") or not content:
            continue
        out.append({"role": role, "content": content})
    return out


class ClothingAgent:
    def __init__(self) -> None:
        self._llm = OpenRouterClient()

    async def _generate_preface(self, messages: List[Dict[str, Any]]) -> str:
        payload = [{"role": "system", "content": PREFACE_SYSTEM}, *messages]
        try:
            resp = await self._llm.chat_completion(
                payload,
                tools=None,
                max_tokens=96,
                temperature=0.88,
            )
            text = (resp["choices"][0].get("message") or {}).get("content") or ""
            return text.strip()
        except Exception:
            return ""

    async def process_message(
        self,
        session_id: str,
        user_message: str,
        history: List[Dict],
        emit: Optional[Callable[[str], Awaitable[None]]] = None,
    ) -> Tuple[Optional[str], str]:
        messages = _history_to_messages(history) + [{"role": "user", "content": user_message}]
        preface = await self._generate_preface(messages)
        if preface and emit:
            await emit(preface)

        graph_messages = messages.copy()
        graph_state: Dict[str, Any] = {
            "messages": graph_messages,
            "session_id": session_id,
        }
        if preface:
            graph_messages.append({"role": "assistant", "content": preface})
            graph_state["preface_done"] = True

        out = await clothing_graph.ainvoke(
            graph_state,
            config={"recursion_limit": 50},
        )
        body = extract_assistant_text(out["messages"])
        return (preface or None, body)
