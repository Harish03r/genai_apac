# Crime Intelligence & Decision Platform (Prototype)

An agentic AI + MCP-based Conversational Crime Intelligence and Analytics Platform,
built for the "AI-powered Decision Intelligence Platform" competition brief (Public
Safety solution area) and matching the KSP Crime Database challenge brief.

This is a **fully working, runnable prototype** on a synthetic (fully anonymized,
randomly generated) crime database. No real persons, cases, or locations are
represented anywhere in the code or data.

---

## What's implemented against the brief

| Framework pillar | Implementation |
|---|---|
| Conversational Crime Intelligence Interface | Chat UI (`frontend`), English + Kannada, voice input (Web Speech API), context-aware follow-ups, PDF export of conversation |
| Criminal Network & Relationship Analysis | `get_criminal_network`, `detect_organized_groups` tools + force-directed graph visualization |
| Crime Pattern & Trend Analytics | `crime_hotspots`, `crime_trends`, seasonal/hotspot data baked into the synthetic generator |
| Sociological Crime Insights | `socio_demographic_insights`, `offender_demographics` correlating crime rate with unemployment/literacy/poverty |
| Criminology-Based Offender Profiling | `get_offender_profile`, `offender_risk_ranking` (heuristic risk scoring + behavioral pattern extraction) |
| Investigator Decision Support | `case_summary`, `investigative_leads`, `similar_cases` |
| Financial Crime & Transaction Link Analysis | `financial_link_analysis`, `flagged_transactions_overview` |
| Crime Forecasting & Early Warning | `forecast_hotspots` (trend extrapolation; swap-in point for Vertex AI Forecasting / BQML) |
| Explainable AI & Transparent Analytics | Every chat reply includes a "tool trace" showing exactly which tool(s) and arguments produced the answer |
| Secure Role-Based Access & Governance | 4 roles (Investigator/Analyst/Supervisor/Policymaker), RBAC-gated intents, full audit log |

## Tech stack

- **Agentic AI**: `backend/agent/rules_agent.py` is an offline, dependency-free
  agentic orchestrator (intent classification -> tool selection -> multi-turn
  session memory -> templated NLG). `backend/agent/llm_agent.py` is a genuine
  LLM-powered agentic loop that activates automatically when `ANTHROPIC_API_KEY`
  or `GOOGLE_API_KEY` environment variables are set. Supports both Claude (Anthropic)
  and Gemini (Google) with identical tool-calling behavior and autonomous reasoning.
  Falls back to rules-agent gracefully if no API keys are present.
- **MCP (Model Context Protocol)**: `backend/mcp_server/server.py` is a real MCP
  server (built with the official `mcp` Python SDK / FastMCP) exposing all 16
  crime-intelligence tools. Point Claude Desktop, an MCP Inspector, or any other
  MCP client at it to verify standards-compliant tool discovery/execution.
- **FastAPI gateway** (`backend/api.py`): the web-facing REST layer the React
  frontend talks to; internally it calls the exact same tool implementations
  (`backend/tools_core.py`) that the MCP server wraps.
- **React frontend** (`frontend/`): chat, network graph (react-force-graph-2d),
  analytics dashboards (Recharts), offender risk explorer, audit log.
- **Synthetic dataset**: `backend/data/generate_data.py` builds a SQLite
  database (`crime.db`) with ~40 locations, 900 persons, 260 offenders (with
  computed risk scores/bands and "crew" co-offending structure), 350 victims,
  500 FIRs across 20 IPC-style crime categories, ~1,600 network edges, ~300
  financial transactions, and 8 years of socio-economic indicators per location.

## Running it locally

### 1. Backend

```bash
cd backend
python3 -m venv .venv && source .venv/bin/activate   # optional but recommended
pip install -r requirements.txt

# (re)generate the synthetic database if you want fresh data:
python3 data/generate_data.py

# OPTIONAL: Enable LLM-powered agentic reasoning with Claude (Anthropic):
export ANTHROPIC_API_KEY=sk-ant-...

# OR enable Gemini-powered agent reasoning (Google):
export GOOGLE_API_KEY=<your-google-api-key>

# (If both keys are set, Gemini takes priority)

python3 -m uvicorn api:app --host 0.0.0.0 --port 8000
```

Backend runs at http://localhost:8000. Check http://localhost:8000/api/health.

**API Key Setup:**
- **Claude/Anthropic**: Get your key from [Anthropic Console](https://console.anthropic.com/) 
- **Google Gemini**: Get your key from [Google AI Studio](https://makersuite.google.com/app/apikey)
- Copy [`.env.example`](.env.example) to `.env` and fill in your credentials (optional: you can also set environment variables directly)

### 2. Frontend

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:5173.

### 3. (Optional) Run the standalone MCP server

To verify genuine MCP compliance with an MCP client (e.g. Claude Desktop, or the
`mcp dev` inspector):

```bash
cd backend
mcp dev mcp_server/server.py
```

or add it to Claude Desktop's `claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "crime-intelligence": {
      "command": "python3",
      "args": ["/absolute/path/to/backend/mcp_server/server.py"]
    }
  }
}
```

## Roles for demo purposes

Switch roles in the top bar to see RBAC in action:
- **Investigator / Analyst / Supervisor**: full access to all tools, including
  named offender/victim data and financial link analysis.
- **Policymaker**: restricted to aggregate/statistical views only (hotspots,
  trends, forecasts, socio-demographic correlations) -- no individually
  identifying data. Try asking a Policymaker-role question like "tell me about
  the criminal record of Brian Simmons" and note the access-denied response,
  which is also written to the audit log.

## Try these in the chat

- "Show me the top 5 crime hotspots this year"
- "Summarize FIR-2024-00123" (use a real FIR number/id from the Offender/Analytics tabs)
- "What's the risk profile of the top offender?" then follow up with "show his network"
- "Detect organized crime groups"
- "What socio-economic factors correlate with crime here?"
- "Forecast hotspots for the next 3 months"
- "Show flagged suspicious transactions"

## Extending toward the full Google Cloud vision

This prototype intentionally uses local, dependency-light substitutes so it
runs anywhere with just Python + Node. Natural upgrade paths, with zero
architecture change required:

- Swap SQLite -> **AlloyDB/BigQuery** (tools_core.py's SQL is close to portable).
- Swap the heuristic forecaster -> **Vertex AI Forecasting / BigQuery ML**.
- **Already works**: Gemini agent reasoning via `GOOGLE_API_KEY` (set the env var to activate).
  You can also use **Vertex AI Agent Builder** or **Vertex AI Generative AI** as drop-in
  replacements -- the tool registry and JSON contracts are LLM-agnostic.
- Deploy `api.py` and the MCP server on **Cloud Run**; front with **Cloud
  Functions** for event-driven alerting (early warning notifications).
- Add **Looker** dashboards on top of the same BigQuery tables for the
  Supervisor/Policymaker analytics views.

## Repository layout

```
crimeintel/
  backend/
    tools_core.py          # 16 crime-intelligence tool implementations (shared)
    api.py                 # FastAPI gateway used by the React frontend
    mcp_server/server.py   # Real MCP server wrapping the same tools
    agent/
      nlu.py               # entity extraction (FIR#, names, locations, dates...)
      rules_agent.py       # offline agentic orchestrator (default)
      llm_agent.py         # Claude-driven agentic orchestrator (auto-enabled with API key)
    data/
      generate_data.py     # synthetic dataset generator
      crime.db             # generated SQLite database (already included)
    requirements.txt
  frontend/
    src/
      App.jsx
      api.js
      i18n.js               # English / Kannada strings
      components/
        ChatPanel.jsx        # chat + voice + PDF export
        NetworkGraph.jsx     # criminal network + organized-groups visualization
        AnalyticsDashboard.jsx
        OffendersPanel.jsx
        AuditPanel.jsx
    package.json
    vite.config.js
```
