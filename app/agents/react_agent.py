from __future__ import annotations

from functools import lru_cache
from typing import Any, List, Optional

from langchain_core.messages import AIMessage, BaseMessage
from langgraph.prebuilt import create_react_agent

from app.core.config import settings
from app.services.llm import get_chat_model
from app.tools.langchain_tools import get_all_tools


@lru_cache
def get_clothing_react_agent():
    model = get_chat_model()
    tools = get_all_tools()
    return create_react_agent(
        model,
        tools,
        prompt=settings.agent_system_prompt,
    )


def extract_assistant_text(messages: List[BaseMessage]) -> str:
    for m in reversed(messages):
        if not isinstance(m, AIMessage):
            continue
        if getattr(m, "tool_calls", None):
            continue
        text = (m.content or "").strip()
        if isinstance(text, list):
            parts = []
            for block in text:
                if isinstance(block, dict) and block.get("type") == "text":
                    parts.append(block.get("text") or "")
                elif isinstance(block, str):
                    parts.append(block)
            text = "".join(parts).strip()
        if text:
            return str(text)
    return "Не удалось сформулировать ответ — напишите короче, пожалуйста."
