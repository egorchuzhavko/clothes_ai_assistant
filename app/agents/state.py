from typing import Any, Dict, List, TypedDict

from typing_extensions import NotRequired


class ClothingAgentState(TypedDict):
    messages: List[Dict[str, Any]]
    session_id: str
    preface_done: NotRequired[bool]
