"""
Optional real-LLM agentic loop.

If ANTHROPIC_API_KEY (or GOOGLE_API_KEY for Gemini/Vertex, see note below) is
set in the environment, api.py will route chat turns through this module
instead of the offline rules_agent. This performs genuine agentic tool-calling:
the model sees the full tool registry (same functions backing the MCP server),
decides autonomously which tool(s) to call, receives results, and can chain
further calls before producing a final grounded answer with citations back to
the underlying rows (explainability).

Without an API key, the platform still works end-to-end via rules_agent.py --
this file simply upgrades the reasoning quality once credentials are supplied,
with zero changes needed elsewhere (api.py auto-detects at import time).
"""
import os
import sys
import json
import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import tools_core as tc
from agent.rules_agent import get_session, log_audit, ROLE_PERMISSIONS, is_allowed, tr

ANTHROPIC_API_KEY = os.environ.get("ANTHROPIC_API_KEY")

SYSTEM_PROMPT = """You are the Conversational Crime Intelligence Assistant for a state police
crime database platform. You help investigators, analysts, supervisors, and policymakers query
FIRs, offenders, victims, criminal networks, crime patterns, socio-demographic factors, and
financial crime links using the provided tools.

Rules:
- Always ground your answer in tool results. Never invent case details, names, or numbers.
- Cite specific FIR numbers / offender IDs / locations you relied on.
- If the user's role is 'Policymaker', do not reveal individually identifying offender/victim
  details (names, phone numbers) -- speak only in aggregate/statistical terms.
- Keep answers concise and actionable for a law-enforcement audience.
- When useful, call multiple tools in sequence (e.g. get_offender_profile then
  financial_link_analysis) to build a complete answer.
"""


def _build_tool_schemas():
    """Auto-derive Claude tool schemas from tools_core function signatures."""
    import inspect
    schemas = []
    for name, fn in tc.TOOL_REGISTRY.items():
        sig = inspect.signature(fn)
        props = {}
        for pname, p in sig.parameters.items():
            props[pname] = {"type": "string", "description": f"parameter {pname}"}
        schemas.append({
            "name": name,
            "description": (fn.__doc__ or name).strip(),
            "input_schema": {"type": "object", "properties": props},
        })
    return schemas


def handle_message(session_id, message, role="Investigator", user_name="user", lang="en"):
    """Real Claude-driven agent loop. Falls back gracefully if the SDK/key is unavailable."""
    if not ANTHROPIC_API_KEY:
        from agent.rules_agent import handle_message as fallback
        return fallback(session_id, message, role, user_name, lang)

    try:
        import anthropic
    except ImportError:
        from agent.rules_agent import handle_message as fallback
        return fallback(session_id, message, role, user_name, lang)

    session = get_session(session_id)
    client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)
    tools = _build_tool_schemas()

    messages = session.get("llm_history", [])
    role_note = f"\n\nCurrent user role: {role}. Language for final reply: {lang}."
    messages.append({"role": "user", "content": message + role_note})

    tool_calls_log = []
    for _ in range(6):  # bounded agentic loop
        resp = client.messages.create(
            model="claude-sonnet-4-5",
            max_tokens=1500,
            system=SYSTEM_PROMPT,
            tools=tools,
            messages=messages,
        )
        messages.append({"role": "assistant", "content": resp.content})

        if resp.stop_reason != "tool_use":
            final_text = "".join(b.text for b in resp.content if b.type == "text")
            session["llm_history"] = messages
            log_audit(role, user_name, "llm_agent_turn", message)
            return {"reply": final_text, "intent": "llm_agentic", "tool_calls": tool_calls_log}

        tool_results = []
        for block in resp.content:
            if block.type != "tool_use":
                continue
            fn = tc.TOOL_REGISTRY.get(block.name)
            try:
                args = {k: v for k, v in (block.input or {}).items() if v not in (None, "")}
                result = fn(**args) if fn else {"error": f"unknown tool {block.name}"}
            except Exception as e:
                result = {"error": str(e)}
            tool_calls_log.append({"tool": block.name, "args": block.input, "result": result})
            tool_results.append({
                "type": "tool_result",
                "tool_use_id": block.id,
                "content": json.dumps(result, default=str)[:8000],
            })
        messages.append({"role": "user", "content": tool_results})

    session["llm_history"] = messages
    return {"reply": "I reached the tool-call limit for this turn -- please refine your question.",
            "intent": "llm_agentic", "tool_calls": tool_calls_log}
