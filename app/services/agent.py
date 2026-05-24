from typing import Any, Dict, List

from langchain_core.messages import AIMessage, HumanMessage

from app.agents.react_agent import extract_assistant_text, get_clothing_react_agent


def _history_to_messages(history: List[Dict]) -> List[Any]:
    out: List[Any] = []
    for h in history:
        role = h.get("role")
        content = h.get("content")
        if role not in ("user", "assistant") or not content:
            continue
        if role == "user":
            out.append(HumanMessage(content=content))
        else:
            out.append(AIMessage(content=content))
    return out


class ClothingAgent:
    def __init__(self) -> None:
        self._agent = get_clothing_react_agent()

    async def process_message(
        self,
        session_id: str,
        user_message: str,
        history: List[Dict],
    ) -> str:
        lc_messages = _history_to_messages(history)
        lc_messages.append(HumanMessage(content=user_message))

        out = await self._agent.ainvoke(
            {"messages": lc_messages},
            config={
                "configurable": {"session_id": session_id},
                "recursion_limit": 50,
            },
        )
        return extract_assistant_text(out["messages"])
