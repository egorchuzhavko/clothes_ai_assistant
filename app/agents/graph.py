import json
from typing import Any, Dict, List, Literal, Optional

from langgraph.graph import END, StateGraph

from app.agents.state import ClothingAgentState
from app.core.config import settings
from app.services.agent_tools import get_tool_executor
from app.services.llm_client import OpenRouterClient
from app.tools.definitions import tools

_llm: Optional[OpenRouterClient] = None


def _get_llm() -> OpenRouterClient:
    global _llm
    if _llm is None:
        _llm = OpenRouterClient()
    return _llm


def _openai_messages(state: ClothingAgentState) -> List[Dict[str, Any]]:
    sys = settings.agent_system_prompt
    if state.get("preface_done"):
        sys += (
            "\n\nВ истории уже есть твоя короткая первая реплика пользователю. "
            "Не повторяй её дословно и не растягивай то же самое — сразу действуй: "
            "инструменты, факты из каталога, корзина, ответ по существу."
        )
    return [{"role": "system", "content": sys}, *state["messages"]]


async def call_model(state: ClothingAgentState) -> Dict[str, Any]:
    llm = _get_llm()
    payload = _openai_messages(state)
    response = await llm.chat_completion(payload, tools=tools)
    message = response["choices"][0].get("message") or {}
    assistant = dict(message)
    assistant.setdefault("role", "assistant")
    out: Dict[str, Any] = {
        "messages": state["messages"] + [assistant],
        "session_id": state["session_id"],
    }
    if state.get("preface_done"):
        out["preface_done"] = True
    return out


def route_after_model(state: ClothingAgentState) -> Literal["tools", "end", "finalize"]:
    last = state["messages"][-1]
    if last.get("tool_calls"):
        return "tools"
    if (last.get("content") or "").strip():
        return "end"
    return "finalize"


async def run_tools(state: ClothingAgentState) -> Dict[str, Any]:
    last = state["messages"][-1]
    tool_calls = last.get("tool_calls") or []
    executor = get_tool_executor()
    sid = state["session_id"]
    out_messages = list(state["messages"])
    for tool_call in tool_calls:
        fn = tool_call.get("function") or {}
        name = fn.get("name")
        raw_args = fn.get("arguments") or "{}"
        try:
            args = json.loads(raw_args) if isinstance(raw_args, str) else raw_args
        except json.JSONDecodeError:
            args = {}
        tid = tool_call.get("id") or ""
        payload = await executor.dispatch(sid, name, args if isinstance(args, dict) else {})
        out_messages.append(
            {
                "role": "tool",
                "tool_call_id": tid,
                "content": json.dumps(payload, ensure_ascii=False),
            }
        )
    out: Dict[str, Any] = {"messages": out_messages, "session_id": sid}
    if state.get("preface_done"):
        out["preface_done"] = True
    return out


async def finalize_empty(state: ClothingAgentState) -> Dict[str, Any]:
    llm = _get_llm()
    payload = _openai_messages(state)
    follow = await llm.chat_completion(payload, tools=None)
    final = follow["choices"][0].get("message") or {}
    assistant = dict(final)
    assistant.setdefault("role", "assistant")
    out: Dict[str, Any] = {
        "messages": state["messages"] + [assistant],
        "session_id": state["session_id"],
    }
    if state.get("preface_done"):
        out["preface_done"] = True
    return out


def build_clothing_graph():
    workflow = StateGraph(ClothingAgentState)
    workflow.add_node("model", call_model)
    workflow.add_node("tools", run_tools)
    workflow.add_node("finalize", finalize_empty)

    workflow.set_entry_point("model")

    workflow.add_conditional_edges(
        "model",
        route_after_model,
        {
            "tools": "tools",
            "end": END,
            "finalize": "finalize",
        },
    )

    workflow.add_edge("tools", "model")
    workflow.add_edge("finalize", END)

    return workflow.compile()


clothing_graph = build_clothing_graph()


def extract_assistant_text(messages: List[Dict[str, Any]]) -> str:
    for m in reversed(messages):
        if m.get("role") != "assistant":
            continue
        if m.get("tool_calls"):
            continue
        text = (m.get("content") or "").strip()
        if text:
            return text
    return "Не удалось сформулировать ответ — напишите короче, пожалуйста."
