"""
Rule-based Agentic Orchestrator (offline fallback / default agent).

Design:
  - classify_intent(): keyword-scored intent classification (multi-intent capable)
  - resolve entities from the message using nlu.py, falling back to per-session
    memory for follow-up / context-aware queries ("what about his network?")
  - dispatch to one or more tools in tools_core.TOOL_REGISTRY (the same
    functions exposed over MCP in mcp_server/server.py)
  - synthesize a templated natural-language reply (English / Kannada)
  - enforce simple role-based access control
  - write every turn to the audit_log table

This module has NO external network dependency, so the platform is fully
functional without any API key. If an ANTHROPIC_API_KEY is present, api.py
will prefer agent/llm_agent.py instead, which performs real Claude-driven
tool-calling over the identical tool registry.
"""
import sys
import os
import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import tools_core as tc
from agent import nlu

# ---------------------------------------------------------------------------
# Session memory (in-process; fine for a prototype / single backend instance)
# ---------------------------------------------------------------------------
SESSIONS = {}


def get_session(session_id):
    if session_id not in SESSIONS:
        SESSIONS[session_id] = {
            "last_fir_id": None, "last_person_id": None, "last_person_name": None,
            "last_location": None, "history": [],
        }
    return SESSIONS[session_id]


# ---------------------------------------------------------------------------
# RBAC
# ---------------------------------------------------------------------------
ROLE_PERMISSIONS = {
    "Investigator": {"*"},
    "Analyst": {"*"},
    "Supervisor": {"*"},
    "Policymaker": {
        "hotspots", "trends", "forecast", "socio", "demographics_offender",
        "organized_groups_summary_only", "help",
    },
}


def is_allowed(role, intent):
    perms = ROLE_PERMISSIONS.get(role, set())
    return "*" in perms or intent in perms


# ---------------------------------------------------------------------------
# Intent classification
# ---------------------------------------------------------------------------
INTENT_KEYWORDS = {
    "fir_lookup": ["fir", "case detail", "complaint", "registered case", "show case"],
    "case_summary": ["summarize", "summary", "brief me", "overview of case"],
    "investigative_leads": ["lead", "leads", "recommend", "suggest", "next step", "who should"],
    "similar_cases": ["similar", "related case", "matching case", "same pattern"],
    "offender_profile": ["offender", "accused", "criminal record", "profile of", "history of"],
    "risk_ranking": ["risk score", "top offender", "most dangerous", "high risk", "risk ranking", "prioritize"],
    "network": ["network", "connection", "associate", "linked to", "relationship", "co-accused"],
    "organized_groups": ["organized crime", "gang", "syndicate", "crime group", "cartel"],
    "hotspots": ["hotspot", "hot spot", "high crime area", "crime prone", "where are crimes"],
    "trends": ["trend", "over time", "pattern", "monthly", "yearly", "increase", "decrease", "rising", "falling"],
    "forecast": ["forecast", "predict", "future", "next month", "likely to", "early warning"],
    "socio": ["socio", "unemployment", "literacy", "poverty", "demographic factor", "social factor", "correlat"],
    "demographics_offender": ["age group", "gender of offender", "offender demographic", "who commits"],
    "financial": ["transaction", "money trail", "financial link", "bank transfer", "suspicious payment", "fund"],
    "flagged_txn": ["flagged transaction", "suspicious transactions overview", "aml alert"],
    "help": ["help", "what can you do", "hello", "hi "],
}


def classify_intent(text):
    text_l = " " + text.lower() + " "
    scores = {}
    for intent, kws in INTENT_KEYWORDS.items():
        score = sum(1 for kw in kws if kw in text_l)
        if score:
            scores[intent] = score
    if not scores:
        return "help"
    return max(scores, key=scores.get)


# ---------------------------------------------------------------------------
# i18n templates
# ---------------------------------------------------------------------------
T = {
    "en": {
        "access_denied": "Your role ({role}) does not have access to this type of query. Please contact a supervisor for detailed investigative data.",
        "no_person": "I couldn't identify a specific person from your query or the conversation so far. Could you name the offender or victim?",
        "no_fir": "I couldn't identify a specific FIR from your query or the conversation so far. Please provide an FIR number (e.g. FIR-2023-00012) or case ID.",
        "help": "I can help you: look up FIRs, summarize cases, suggest investigative leads, profile offenders, rank risk, map criminal networks, detect organized groups, find crime hotspots, analyze trends, forecast emerging hotspots, explore socio-demographic factors, and trace financial transactions. Try: 'Show me the top 5 crime hotspots this year' or 'Summarize FIR-2024-00123'.",
    },
    "kn": {
        "access_denied": "ನಿಮ್ಮ ಪಾತ್ರಕ್ಕೆ ({role}) ಈ ರೀತಿಯ ಪ್ರಶ್ನೆಗೆ ಅನುಮತಿ ಇಲ್ಲ. ವಿವರವಾದ ತನಿಖಾ ಮಾಹಿತಿಗಾಗಿ ಮೇಲ್ವಿಚಾರಕರನ್ನು ಸಂಪರ್ಕಿಸಿ.",
        "no_person": "ನಿಮ್ಮ ಪ್ರಶ್ನೆಯಿಂದ ನಿರ್ದಿಷ್ಟ ವ್ಯಕ್ತಿಯನ್ನು ಗುರುತಿಸಲು ಸಾಧ್ಯವಾಗಲಿಲ್ಲ. ದಯವಿಟ್ಟು ಆರೋಪಿ ಅಥವಾ ಬಲಿಪಶುವಿನ ಹೆಸರನ್ನು ನೀಡಿ.",
        "no_fir": "ನಿರ್ದಿಷ್ಟ FIR ಗುರುತಿಸಲು ಸಾಧ್ಯವಾಗಲಿಲ್ಲ. ದಯವಿಟ್ಟು FIR ಸಂಖ್ಯೆ ನೀಡಿ (ಉದಾ: FIR-2024-00123).",
        "help": "ನಾನು FIR ಹುಡುಕಾಟ, ಪ್ರಕರಣ ಸಾರಾಂಶ, ತನಿಖಾ ಸಲಹೆಗಳು, ಆರೋಪಿ ಪ್ರೊಫೈಲ್, ಅಪರಾಧ ಜಾಲ ವಿಶ್ಲೇಷಣೆ, ಅಪರಾಧ ಹಾಟ್‌ಸ್ಪಾಟ್‌ಗಳು, ಪ್ರವೃತ್ತಿ ವಿಶ್ಲೇಷಣೆ ಮತ್ತು ಆರ್ಥಿಕ ವಹಿವಾಟು ಜಾಡು ಪತ್ತೆಯಲ್ಲಿ ಸಹಾಯ ಮಾಡಬಲ್ಲೆ.",
    },
}


def tr(lang, key, **kwargs):
    lang = lang if lang in T else "en"
    s = T[lang].get(key, T["en"].get(key, key))
    return s.format(**kwargs)


def log_audit(role, user_name, action, query_text):
    try:
        conn = tc._conn()
        conn.execute(
            "INSERT INTO audit_log (ts, user_role, user_name, action, query_text) VALUES (?,?,?,?,?)",
            (datetime.datetime.utcnow().isoformat(), role, user_name, action, query_text),
        )
        conn.commit()
        conn.close()
    except Exception:
        pass


# ---------------------------------------------------------------------------
# Main handler
# ---------------------------------------------------------------------------
def handle_message(session_id, message, role="Investigator", user_name="user", lang="en"):
    session = get_session(session_id)
    intent = classify_intent(message)

    # RBAC check (organized_groups gets a restricted summary-only variant for Policymaker)
    effective_intent = intent
    if role == "Policymaker" and intent == "organized_groups":
        effective_intent = "organized_groups_summary_only"
    if not is_allowed(role, effective_intent if effective_intent != "organized_groups" else "organized_groups"):
        log_audit(role, user_name, f"DENIED:{intent}", message)
        return {
            "reply": tr(lang, "access_denied", role=role),
            "intent": intent, "tool_calls": [], "denied": True,
        }

    conn = tc._conn()
    fir_number = nlu.extract_fir_number(message)
    fir_id = nlu.extract_fir_id(message)
    if fir_number and not fir_id:
        row = conn.execute("SELECT fir_id FROM firs WHERE fir_number=?", (fir_number,)).fetchone()
        if row:
            fir_id = row["fir_id"]
    person = nlu.extract_person_name(message, conn)
    location = nlu.extract_location(message, conn)
    category = nlu.extract_category(message)
    status = nlu.extract_status(message)
    date_from, date_to = nlu.extract_year_range(message)
    top_n = nlu.extract_top_n(message, default=10)
    conn.close()

    # fall back to session memory for context-aware follow-ups
    if not fir_id and any(w in message.lower() for w in ["it", "this case", "that case", "the case"]):
        fir_id = session["last_fir_id"]
    if not person and any(w in message.lower() for w in ["his", "her", "their", "him", "them"]):
        if session["last_person_id"]:
            person = {"person_id": session["last_person_id"], "name": session["last_person_name"]}
    if not location and session["last_location"] and "location" in intent:
        location = session["last_location"]

    tool_calls = []
    reply_parts = []

    def call(tool_name, **kwargs):
        fn = tc.TOOL_REGISTRY[tool_name]
        result = fn(**kwargs)
        tool_calls.append({"tool": tool_name, "args": kwargs, "result": result})
        return result

    if intent == "fir_lookup":
        if fir_id:
            res = call("get_fir_detail", fir_id=fir_id)
            if "error" not in res:
                f = res["fir"]
                reply_parts.append(f"{f['fir_number']} ({f['category']}) filed {f['date_filed']} at {f['location_name']}. Status: {f['status']}. {len(res['offenders'])} accused, {len(res['victims'])} victim(s).")
                session["last_fir_id"] = fir_id
            else:
                reply_parts.append(tr(lang, "no_fir"))
        else:
            res = call("search_firs", keyword=message if not category else None, location=location["name"] if location else None,
                        category=category, status=status, date_from=date_from, date_to=date_to, limit=top_n)
            reply_parts.append(f"Found {res['count']} matching FIR(s). Showing top {min(top_n, res['count'])}.")
            if res["results"]:
                session["last_fir_id"] = res["results"][0]["fir_id"]

    elif intent == "case_summary":
        if fir_id:
            res = call("case_summary", fir_id=fir_id)
            reply_parts.append(res.get("narrative", tr(lang, "no_fir")))
            session["last_fir_id"] = fir_id
        else:
            reply_parts.append(tr(lang, "no_fir"))

    elif intent == "investigative_leads":
        if fir_id:
            res = call("investigative_leads", fir_id=fir_id)
            leads = res.get("leads", [])
            reply_parts.append(f"Identified {len(leads)} lead(s) for FIR ID {fir_id}: " +
                                " | ".join(l["detail"] for l in leads))
            session["last_fir_id"] = fir_id
        else:
            reply_parts.append(tr(lang, "no_fir"))

    elif intent == "similar_cases":
        if fir_id:
            res = call("similar_cases", fir_id=fir_id, top_n=top_n)
            reply_parts.append(f"Found {len(res.get('similar_cases', []))} similar case(s) based on category, MO, and location.")
        else:
            reply_parts.append(tr(lang, "no_fir"))

    elif intent == "offender_profile":
        if person:
            res = call("get_offender_profile", offender_id=None, name=person["name"])
            if "error" not in res:
                p = res["profile"]
                reply_parts.append(f"{p['name']}, age {p['age']}, risk band {p['risk_band']} (score {p['risk_score']}). "
                                    f"{p['total_priors']} prior case(s). {res['explanation']}")
                session["last_person_id"] = p["person_id"]
                session["last_person_name"] = p["name"]
            else:
                reply_parts.append(f"No offender record found matching '{person['name']}'.")
        else:
            reply_parts.append(tr(lang, "no_person"))

    elif intent == "risk_ranking":
        res = call("offender_risk_ranking", top_n=top_n, location=location["name"] if location else None)
        reply_parts.append(f"Top {len(res['results'])} highest-risk offenders" +
                            (f" in {location['name']}" if location else "") + ".")

    elif intent == "network":
        if person:
            res = call("get_criminal_network", person_id=person.get("person_id"), name=person.get("name"), depth=2)
            reply_parts.append(f"Criminal network around {person['name']}: {len(res.get('nodes', []))} connected person(s), "
                                f"{len(res.get('edges', []))} relationship link(s).")
            session["last_person_id"] = person.get("person_id")
            session["last_person_name"] = person.get("name")
        else:
            reply_parts.append(tr(lang, "no_person"))

    elif intent in ("organized_groups", "organized_groups_summary_only"):
        res = call("detect_organized_groups", min_size=3)
        clusters = res.get("clusters", [])
        if effective_intent == "organized_groups_summary_only":
            reply_parts.append(f"{res['cluster_count']} organized-crime-scale cluster(s) detected (member identities restricted for your role).")
        else:
            reply_parts.append(f"Detected {res['cluster_count']} organized crime / repeat-offender cluster(s). "
                                f"Largest cluster has {clusters[0]['size']} members ({clusters[0]['dominant_gang_label']})." if clusters else "No clusters found.")

    elif intent == "hotspots":
        res = call("crime_hotspots", top_n=top_n, category=category, date_from=date_from, date_to=date_to)
        reply_parts.append(f"Top {len(res['hotspots'])} crime hotspot location(s)" + (f" for {category}" if category else "") + ".")

    elif intent == "trends":
        res = call("crime_trends", group_by="month", category=category, location=location["name"] if location else None)
        reply_parts.append(f"Crime trend series computed across {len(res['series'])} period(s)" + (f" for {category}" if category else "") + ".")

    elif intent == "forecast":
        res = call("forecast_hotspots", months_ahead=3, top_n=top_n or 5)
        forecasts = res.get("forecasts", [])
        rising = [f for f in forecasts if f["trend"] == "rising"]
        reply_parts.append(f"Forecast (next 3 months): {len(rising)} location(s) show a rising crime trend out of {len(forecasts)} analyzed.")

    elif intent == "socio":
        res = call("socio_demographic_insights", location=location["name"] if location else None)
        corr = res["correlations"]
        reply_parts.append(f"Correlations in this dataset: crime-vs-unemployment={corr['crime_vs_unemployment']}, "
                            f"crime-vs-poverty={corr['crime_vs_poverty_index']}, crime-vs-literacy={corr['crime_vs_literacy']}. "
                            f"{res['interpretation']}")

    elif intent == "demographics_offender":
        res = call("offender_demographics")
        reply_parts.append("Offender demographic distribution computed across gender, age, income, and education. See chart.")

    elif intent == "financial":
        if person:
            res = call("financial_link_analysis", person_id=person.get("person_id"), name=person.get("name"))
            reply_parts.append(f"{res.get('transaction_count', 0)} transaction(s) found for {person['name']}, "
                                f"{res.get('flagged_count', 0)} flagged as suspicious, total value ~{res.get('total_amount', 0)}.")
            session["last_person_id"] = person.get("person_id")
            session["last_person_name"] = person.get("name")
        else:
            reply_parts.append(tr(lang, "no_person"))

    elif intent == "flagged_txn":
        res = call("flagged_transactions_overview", top_n=top_n or 20)
        reply_parts.append(f"{res['count']} flagged suspicious transaction(s) retrieved, sorted by amount.")

    else:  # help / greeting
        reply_parts.append(tr(lang, "help"))

    session["history"].append({"role": "user", "text": message})
    reply_text = " ".join(reply_parts) if reply_parts else tr(lang, "help")
    session["history"].append({"role": "assistant", "text": reply_text})

    log_audit(role, user_name, intent, message)

    return {
        "reply": reply_text,
        "intent": intent,
        "tool_calls": tool_calls,
        "session_state": {
            "last_fir_id": session["last_fir_id"],
            "last_person_id": session["last_person_id"],
            "last_person_name": session["last_person_name"],
        },
    }
