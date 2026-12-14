from typing import Annotated, Any, Literal, TypedDict
from langgraph.graph.message import add_messages
from langchain_core.messages import BaseMessage


class CallState(TypedDict, total=False):
    call_id: str
    caller_number: str
    language: str
    business_name: str
    messages: Annotated[list[BaseMessage], add_messages]
    stage: Literal["saludo", "descubrimiento", "resolucion", "oferta", "cierre", "transferencia", "fin"]
    intent: str
    sentiment: str
    customer: dict[str, Any]
    last_user_text: str
    last_agent_text: str
    pending_transfer: bool
    transfer_reason: str
    should_hangup: bool
    tool_events: list[dict[str, Any]]
    context_docs: list[str]
    outcome: str
