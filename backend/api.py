"""
FastAPI Gateway for the Crime Intelligence Conversational Platform.

Exposes:
  POST /api/chat                 -> agentic chat turn (rule-based or LLM-driven)
  GET  /api/dashboard/overview    -> aggregate stats for the analytics dashboard
  GET  /api/network               -> criminal network graph for a person
  GET  /api/organized-groups       -> detected organized-crime clusters
  GET  /api/hotspots, /api/trends, /api/forecast, /api/socio, /api/offender-demographics
  GET  /api/offenders/top          -> risk ranking
  GET  /api/fir/{fir_id}           -> FIR detail
  GET  /api/audit                  -> audit log (Supervisor/Analyst only)
  GET  /api/health

CORS is wide open since this is a local prototype.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from fastapi import FastAPI, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Optional

import tools_core as tc

USE_LLM = bool(os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("GOOGLE_API_KEY"))
if USE_LLM:
    from agent import llm_agent as active_agent
else:
    from agent import rules_agent as active_agent

app = FastAPI(title="Crime Intelligence Conversational AI Platform")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class ChatRequest(BaseModel):
    session_id: str
    message: str
    role: Optional[str] = "Investigator"
    user_name: Optional[str] = "user"
    lang: Optional[str] = "en"


@app.get("/api/health")
def health():
    return {"status": "ok", "llm_mode": USE_LLM}


@app.post("/api/chat")
def chat(req: ChatRequest):
    result = active_agent.handle_message(
        session_id=req.session_id, message=req.message,
        role=req.role, user_name=req.user_name, lang=req.lang,
    )
    return result


@app.get("/api/dashboard/overview")
def dashboard_overview():
    conn = tc._conn()
    total_firs = conn.execute("SELECT COUNT(*) c FROM firs").fetchone()["c"]
    total_offenders = conn.execute("SELECT COUNT(*) c FROM offenders").fetchone()["c"]
    total_victims = conn.execute("SELECT COUNT(*) c FROM victims").fetchone()["c"]
    open_cases = conn.execute("SELECT COUNT(*) c FROM firs WHERE status='Under Investigation'").fetchone()["c"]
    flagged_txns = conn.execute("SELECT COUNT(*) c FROM financial_transactions WHERE flagged_suspicious=1").fetchone()["c"]
    by_category = tc._rows_to_dicts(conn.execute("""
        SELECT c.name AS category, COUNT(*) AS count FROM firs f
        JOIN crime_categories c ON f.category_id=c.category_id
        GROUP BY c.name ORDER BY count DESC
    """).fetchall())
    by_status = tc._rows_to_dicts(conn.execute("""
        SELECT status, COUNT(*) AS count FROM firs GROUP BY status
    """).fetchall())
    conn.close()
    trends = tc.crime_trends(group_by="month")
    hotspots = tc.crime_hotspots(top_n=8)
    return {
        "total_firs": total_firs, "total_offenders": total_offenders,
        "total_victims": total_victims, "open_cases": open_cases,
        "flagged_transactions": flagged_txns,
        "by_category": by_category, "by_status": by_status,
        "monthly_trend": trends["series"], "top_hotspots": hotspots["hotspots"],
    }


@app.get("/api/network")
def network(person_id: Optional[int] = None, name: Optional[str] = None, depth: int = 1):
    return tc.get_criminal_network(person_id=person_id, name=name, depth=depth)


@app.get("/api/organized-groups")
def organized_groups(min_size: int = 3):
    return tc.detect_organized_groups(min_size=min_size)


@app.get("/api/hotspots")
def hotspots(top_n: int = 10, category: Optional[str] = None):
    return tc.crime_hotspots(top_n=top_n, category=category)


@app.get("/api/trends")
def trends(group_by: str = "month", category: Optional[str] = None, location: Optional[str] = None):
    return tc.crime_trends(group_by=group_by, category=category, location=location)


@app.get("/api/forecast")
def forecast(months_ahead: int = 3, top_n: int = 5):
    return tc.forecast_hotspots(months_ahead=months_ahead, top_n=top_n)


@app.get("/api/socio")
def socio(location: Optional[str] = None):
    return tc.socio_demographic_insights(location=location)


@app.get("/api/offender-demographics")
def offender_demographics():
    return tc.offender_demographics()


@app.get("/api/offenders/top")
def top_offenders(top_n: int = 10, location: Optional[str] = None):
    return tc.offender_risk_ranking(top_n=top_n, location=location)


@app.get("/api/offenders/{offender_id}")
def offender_detail(offender_id: int):
    return tc.get_offender_profile(offender_id=offender_id)


@app.get("/api/fir/search")
def fir_search(keyword: Optional[str] = None, location: Optional[str] = None,
                category: Optional[str] = None, status: Optional[str] = None, limit: int = 25):
    return tc.search_firs(keyword=keyword, location=location, category=category, status=status, limit=limit)


@app.get("/api/fir/{fir_id}")
def fir_detail(fir_id: int):
    return tc.get_fir_detail(fir_id=fir_id)


@app.get("/api/fir/{fir_id}/similar")
def fir_similar(fir_id: int, top_n: int = 5):
    return tc.similar_cases(fir_id=fir_id, top_n=top_n)


@app.get("/api/fir/{fir_id}/leads")
def fir_leads(fir_id: int):
    return tc.investigative_leads(fir_id=fir_id)


@app.get("/api/financial/{person_id}")
def financial(person_id: int):
    return tc.financial_link_analysis(person_id=person_id)


@app.get("/api/financial-flagged")
def financial_flagged(top_n: int = 20):
    return tc.flagged_transactions_overview(top_n=top_n)


@app.get("/api/audit")
def audit(role: str = Query("Investigator"), limit: int = 100):
    if role not in ("Supervisor", "Analyst"):
        return {"error": "Access restricted to Supervisor/Analyst roles."}
    conn = tc._conn()
    rows = tc._rows_to_dicts(conn.execute(
        "SELECT * FROM audit_log ORDER BY log_id DESC LIMIT ?", (limit,)).fetchall())
    conn.close()
    return {"count": len(rows), "logs": rows}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("api:app", host="0.0.0.0", port=8000, reload=False)
