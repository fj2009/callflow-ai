import json
import time
from typing import Any, Literal
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage
from langchain_core.tools import tool
from langchain_openai import ChatOpenAI
from langgraph.graph import StateGraph, START, END
from langgraph.prebuilt import ToolNode
from sqlalchemy.ext.asyncio import AsyncSession

from app.agent.state import CallState
from app.agent.prompts import SYSTEM_PROMPT
from app.core.config import get_settings
from app.core.events import emit
from app.tools.business import consultar_catalogo, consultar_crm, actualizar_crm, transferir_a_humano, enviar_sms, log_tool_call


def build_agent(db: AsyncSession, call_id: str, caller_number: str):
    """Construye el grafo LangGraph ligado a una llamada y DB."""
    settings = get_settings()

    # -- tools cerradas sobre db/call_id --
    @tool
    async def tool_consultar_catalogo(query: str = "", categoria: str = "", sku: str = "") -> dict:
        """Busca productos por nombre, categoria o SKU. Devuelve precio, stock y descripcion."""
        t0 = time.time(); r = await consultar_catalogo(db, query=query, categoria=categoria, sku=sku)
        await log_tool_call(db, call_id, "consultar_catalogo", {"query": query, "categoria": categoria, "sku": sku}, r, "success", int((time.time()-t0)*1000))
        return r

    @tool
    async def tool_consultar_crm(telefono: str = "", nombre: str = "") -> dict:
        """Consulta el CRM por telefono o nombre para recuperar historial del cliente."""
        t0 = time.time(); tel = telefono or caller_number
        r = await consultar_crm(db, telefono=tel, nombre=nombre)
        await log_tool_call(db, call_id, "consultar_crm", {"telefono": tel, "nombre": nombre}, r, "success", int((time.time()-t0)*1000))
        return r

    @tool
    async def tool_actualizar_crm(telefono: str = "", nombre: str = "", email: str = "", notas: str = "", interes: str = "", etapa: str = "lead") -> dict:
        """Crea o actualiza el cliente en el CRM y registra el interes/etapa."""
        t0 = time.time(); tel = telefono or caller_number
        r = await actualizar_crm(db, call_id, telefono=tel, nombre=nombre, email=email, notas=notas, interes=interes, etapa=etapa)
        await log_tool_call(db, call_id, "actualizar_crm", {"telefono": tel, "nombre": nombre, "interes": interes, "etapa": etapa}, r, "success", int((time.time()-t0)*1000))
        return r

    @tool
    async def tool_transferir_a_humano(motivo: str) -> dict:
        """Transfiere la llamada a un agente humano. Usar solo cuando el cliente lo pide o no se puede resolver con seguridad."""
        t0 = time.time(); r = await transferir_a_humano(call_id, motivo, settings.transfer_number)
        await log_tool_call(db, call_id, "transferir_a_humano", {"motivo": motivo}, r, "success", int((time.time()-t0)*1000))
        return r

    @tool
    async def tool_enviar_sms(telefono: str = "", mensaje: str = "") -> dict:
        """Envia un SMS de confirmacion o enlace al cliente."""
        t0 = time.time(); tel = telefono or caller_number
        r = await enviar_sms(tel, mensaje, call_id)
        await log_tool_call(db, call_id, "enviar_sms", {"telefono": tel, "mensaje": mensaje[:120]}, r, "success" if r.get("ok") else "error", int((time.time()-t0)*1000))
        return r

    tools = [tool_consultar_catalogo, tool_consultar_crm, tool_actualizar_crm, tool_transferir_a_humano, tool_enviar_sms]
    tool_node = ToolNode(tools)

    llm = ChatOpenAI(model=settings.openai_model, api_key=settings.openai_api_key or "sk-local", temperature=0.4)
    llm_with_tools = llm.bind_tools(tools)

    def system_for(state: CallState) -> SystemMessage:
        context = "\n".join(state.get("context_docs") or []) or "(sin contexto recuperado)"
        customer = json.dumps(state.get("customer") or {}, ensure_ascii=False)
        return SystemMessage(content=SYSTEM_PROMPT.format(
            agent_name=settings.agent_name,
            business_name=settings.business_name,
            business_description=settings.business_description,
            language=settings.business_language,
            context=context,
            customer=customer,
        ))

    async def classify(state: CallState) -> dict:
        """Clasifica etapa/intencion de forma heuristica (barata, determinista)."""
        text = (state.get("last_user_text") or "").lower()
        stage = state.get("stage") or "saludo"
        intent = state.get("intent") or ""
        transfer = False
        reason = ""
        hangup = False

        if any(w in text for w in ["humano", "persona", "agente", "operador"]):
            transfer, reason, stage = True, "cliente_solicita_humano", "transferencia"
        if any(w in text for w in ["reclam", "queja", "denuncia", "estafa"]):
            transfer, reason, stage = True, "queja_grave", "transferencia"
        if any(w in text for w in ["adios", "hasta luego", "gracias, eso es todo", "colgar"]):
            hangup, stage = True, "fin"
        if not intent:
            if any(w in text for w in ["precio", "cuesta", "vale", "stock", "disponible"]):
                intent = "consulta_precio_stock"; stage = stage if stage != "saludo" else "resolucion"
            elif any(w in text for w in ["comprar", "quiero", "me llevo", "pedido"]):
                intent = "compra"; stage = "oferta"
            elif any(w in text for w in ["ayuda", "problema", "no funciona"]):
                intent = "soporte"; stage = "resolucion"
            elif any(w in text for w in ["hola", "buenas"]):
                intent = "saludo"; stage = "descubrimiento" if state.get("messages") else "saludo"

        # avance suave de etapa
        if stage == "saludo" and state.get("messages"):
            stage = "descubrimiento"
        elif stage == "descubrimiento" and intent == "consulta_precio_stock":
            stage = "resolucion"
        elif stage == "resolucion" and intent == "compra":
            stage = "oferta"

        return {"stage": stage, "intent": intent, "pending_transfer": transfer, "transfer_reason": reason, "should_hangup": hangup}

    async def _fallback_reply(state: CallState) -> str:
        text = (state.get("last_user_text") or "").lower()
        if any(w in text for w in ["precio", "cuesta", "vale", "stock", "disponible", "movil", "portatil", "auricular", "producto"]):
            r = await consultar_catalogo(db, query=state.get("last_user_text") or "")
            if r["items"]:
                p = r["items"][0]
                return f"Tenemos {p['nombre']} por {p['precio']:.0f} {p['moneda']}, con {p['stock']} unidades disponibles. Quieres que te cuente mas o te lo reservo?"
            return "Puedo consultarte el catalogo. Que producto te interesa exactamente?"
        if any(w in text for w in ["hola", "buenas"]):
            return f"Encantada. En {settings.business_name} tenemos moviles, portatiles y audio. Que estas buscando?"
        if any(w in text for w in ["adios", "gracias", "eso es todo"]):
            return "Gracias a ti por llamar. Si necesitas algo mas, aqui estoy. Que tengas un buen dia."
        return "Claro, dime que producto o duda tienes y te ayudo ahora mismo."

    async def respond(state: CallState) -> dict:
        """Llama al LLM con contexto + tools. Fallback local si no hay OPENAI_API_KEY."""
        if not settings.openai_api_key:
            reply = await _fallback_reply(state)
            return {"messages": [AIMessage(content=reply)], "last_agent_text": reply}
        messages = [system_for(state)] + list(state.get("messages") or [])
        ai: AIMessage = await llm_with_tools.ainvoke(messages)
        return {"messages": [ai], "last_agent_text": ai.content if isinstance(ai.content, str) else ""}

    async def after_tools(state: CallState) -> dict:
        """Tras tools, genera respuesta final al usuario."""
        if not settings.openai_api_key:
            # construir respuesta desde ultimo ToolMessage
            last_tool = next((m for m in reversed(state.get("messages") or []) if isinstance(m, ToolMessage)), None)
            content = last_tool.content if last_tool else ""
            try:
                data = json.loads(content) if isinstance(content, str) else content
            except Exception:
                data = {}
            if isinstance(data, dict) and data.get("items"):
                p = data["items"][0]
                reply = f"He encontrado {p['nombre']} por {p['precio']:.0f} {p['moneda']}. Hay {p['stock']} en stock. Te lo recomiendo si buscas buena relacion calidad precio. Quieres que te lo reserve?"
            elif isinstance(data, dict) and data.get("encontrado"):
                c = data.get("cliente",{})
                reply = f"Ya te tengo localizado, {c.get('nombre','')}. Como puedo ayudarte hoy?"
            elif isinstance(data, dict) and data.get("ok"):
                reply = "Perfecto, lo he registrado. Quieres que te envie un SMS de confirmacion?"
            else:
                reply = await _fallback_reply(state)
            return {"messages": [AIMessage(content=reply)], "last_agent_text": reply}
        messages = [system_for(state)] + list(state.get("messages") or [])
        ai: AIMessage = await llm_with_tools.ainvoke(messages)
        return {"messages": [ai], "last_agent_text": ai.content if isinstance(ai.content, str) else ""}

    def route_after_respond(state: CallState) -> Literal["tools", "finalize"]:
        msgs = state.get("messages") or []
        last = msgs[-1] if msgs else None
        if isinstance(last, AIMessage) and last.tool_calls:
            return "tools"
        return "finalize"

    async def finalize(state: CallState) -> dict:
        """Marca outcome y emite evento de estado."""
        stage = state.get("stage") or "descubrimiento"
        outcome = state.get("outcome") or ""
        if state.get("pending_transfer"):
            stage, outcome = "transferencia", "escalated"
        elif state.get("should_hangup"):
            stage, outcome = "fin", outcome or "resolved"
        await emit("call.state", call_id, {"stage": stage, "intent": state.get("intent"), "outcome": outcome})
        return {"stage": stage, "outcome": outcome}

    g = StateGraph(CallState)
    g.add_node("classify", classify)
    g.add_node("respond", respond)
    g.add_node("tools", tool_node)
    g.add_node("after_tools", after_tools)
    g.add_node("finalize", finalize)
    g.add_edge(START, "classify")
    g.add_edge("classify", "respond")
    g.add_conditional_edges("respond", route_after_respond, {"tools": "tools", "finalize": "finalize"})
    g.add_edge("tools", "after_tools")
    g.add_conditional_edges("after_tools", route_after_respond, {"tools": "tools", "finalize": "finalize"})
    g.add_edge("finalize", END)
    return g.compile()
