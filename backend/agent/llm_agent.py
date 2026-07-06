"""
Gemini-powered agentic AI loop.

If GOOGLE_API_KEY (Gemini/Vertex) is set in the environment, api.py will route
chat turns through this module instead of the offline rules_agent. This performs
genuine agentic tool-calling: the model sees the full tool registry (same functions
backing the MCP server), decides autonomously which tool(s) to call, receives results,
and can chain further calls before producing a final grounded answer with citations
back to the underlying rows (explainability).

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

GOOGLE_API_KEY = os.environ.get("GOOGLE_API_KEY")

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





def handle_message(session_id, message, role="Investigator", user_name="user", lang="en"):
    """Gemini-powered agentic loop. Falls back to rules-agent if GOOGLE_API_KEY is not set."""
    if not GOOGLE_API_KEY:
        from agent.rules_agent import handle_message as fallback
        return fallback(session_id, message, role, user_name, lang)

    return _handle_gemini(session_id, message, role, user_name, lang)




def _handle_gemini(session_id, message, role="Investigator", user_name="user", lang="en"):
    """Gemini-driven agent loop via Google API."""
    try:
        import google.generativeai as genai
    except ImportError:
        from agent.rules_agent import handle_message as fallback
        return fallback(session_id, message, role, user_name, lang)

    session = get_session(session_id)
    genai.configure(api_key=GOOGLE_API_KEY)
    client = genai.GenerativeModel("gemini-1.5-pro")
    tools = _build_gemini_tool_schemas()

    messages = session.get("llm_history", [])
    role_note = f"\n\nCurrent user role: {role}. Language for final reply: {lang}."
    messages.append({"role": "user", "parts": [message + role_note]})

    tool_calls_log = []
    for _ in range(6):  # bounded agentic loop
        try:
            resp = client.generate_content(
                messages,
                tools=tools,
                system_instruction=SYSTEM_PROMPT,
                tool_config=genai.types.ToolConfig(
                    function_calling_config=genai.types.FunctionCallingConfig("ANY")
                ),
            )
        except Exception as e:
            # If tool config is not supported in this version, try without it
            resp = client.generate_content(
                messages,
                tools=tools,
                system_instruction=SYSTEM_PROMPT,
            )

        # Append assistant response
        messages.append({"role": "model", "parts": resp.content.parts})

        # Check if there are tool calls to process
        tool_calls_made = False
        tool_results = []

        for part in resp.content.parts:
            if hasattr(part, "function_call"):
                tool_calls_made = True
                fn_call = part.function_call
                fn = tc.TOOL_REGISTRY.get(fn_call.name)
                try:
                    args = dict(fn_call.args) if hasattr(fn_call, "args") else {}
                    args = {k: v for k, v in args.items() if v not in (None, "")}
                    result = fn(**args) if fn else {"error": f"unknown tool {fn_call.name}"}
                except Exception as e:
                    result = {"error": str(e)}
                tool_calls_log.append({"tool": fn_call.name, "args": dict(fn_call.args or {}), "result": result})
                tool_results.append(
                    genai.protos.Content(
                        parts=[
                            genai.protos.Part.from_text(
                                json.dumps(result, default=str)[:8000]
                            )
                        ],
                        role="function",
                    )
                )

        # If no tool calls, we're done
        if not tool_calls_made:
            final_text = "".join(
                part.text for part in resp.content.parts if hasattr(part, "text")
            )
            session["llm_history"] = messages
            log_audit(role, user_name, "llm_agent_turn", message)
            return {"reply": final_text, "intent": "llm_agentic", "tool_calls": tool_calls_log}

        # Add tool results to message history
        if tool_results:
            messages.append({"role": "user", "parts": tool_results})

    session["llm_history"] = messages
    return {
        "reply": "I reached the tool-call limit for this turn -- please refine your question.",
        "intent": "llm_agentic",
        "tool_calls": tool_calls_log,
    }


def _build_gemini_tool_schemas():
    """Build Gemini-compatible tool schemas from tools_core function signatures."""
    import inspect
    schemas = []
    for name, fn in tc.TOOL_REGISTRY.items():
        sig = inspect.signature(fn)
        props = {}
        for pname, p in sig.parameters.items():
            props[pname] = {"type": "string", "description": f"parameter {pname}"}
        schemas.append(
            {
                "name": name,
                "description": (fn.__doc__ or name).strip(),
                "parameters": {"type": "object", "properties": props},
            }
        )
    import google.generativeai as genai
    return [genai.protos.Tool(function_declarations=schemas)]
