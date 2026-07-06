"""
Crime Intelligence MCP Server
=============================
This is a REAL Model Context Protocol (MCP) server (built with the official
`mcp` Python SDK / FastMCP) that exposes the crime-database tool suite so any
MCP-compatible client or agent (Claude, an ADK agent, etc.) can call it.

Run standalone (stdio transport, for use with Claude Desktop / MCP Inspector):
    python server.py

Or list tools quickly:
    mcp dev server.py

The FastAPI web gateway (backend/api.py) uses the identical implementations in
tools_core.py directly, in-process, for low-latency chat responses -- but every
one of those functions is *also* independently reachable as a standard MCP tool
via this server, which is what you should point Claude Desktop / an MCP
Inspector / any other MCP client at to verify genuine MCP compliance.
"""
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from mcp.server.fastmcp import FastMCP
import tools_core as tc

mcp = FastMCP("crime-intelligence")


@mcp.tool()
def search_firs(keyword: str = "", location: str = "", category: str = "",
                 status: str = "", date_from: str = "", date_to: str = "", limit: int = 25) -> dict:
    """Search First Information Reports (FIRs) by keyword, location, crime category, status, or date range."""
    return tc.search_firs(keyword or None, location or None, category or None,
                           status or None, date_from or None, date_to or None, limit)


@mcp.tool()
def get_fir_detail(fir_id: int = 0, fir_number: str = "") -> dict:
    """Get full detail for a single FIR: offenders, victims, timeline, linked financial transactions."""
    return tc.get_fir_detail(fir_id or None, fir_number or None)


@mcp.tool()
def get_offender_profile(offender_id: int = 0, name: str = "") -> dict:
    """Get an offender's full profile: demographics, case history, behavioral pattern, and risk score explanation."""
    return tc.get_offender_profile(offender_id or None, name or None)


@mcp.tool()
def offender_risk_ranking(top_n: int = 10, location: str = "", min_band: str = "") -> dict:
    """Rank offenders by computed risk score, optionally filtered by home location or risk band (Low/Medium/High)."""
    return tc.offender_risk_ranking(top_n, location or None, min_band or None)


@mcp.tool()
def get_criminal_network(person_id: int = 0, name: str = "", depth: int = 1) -> dict:
    """Return the criminal network graph (nodes + edges) around a person, up to `depth` hops."""
    return tc.get_criminal_network(person_id or None, name or None, depth)


@mcp.tool()
def detect_organized_groups(min_size: int = 3) -> dict:
    """Detect organized-crime clusters / repeat-offender networks via connected-component analysis."""
    return tc.detect_organized_groups(min_size)


@mcp.tool()
def crime_hotspots(top_n: int = 10, category: str = "", date_from: str = "", date_to: str = "") -> dict:
    """Return the top crime hotspot locations, optionally filtered by category or date range."""
    return tc.crime_hotspots(top_n, category or None, date_from or None, date_to or None)


@mcp.tool()
def crime_trends(group_by: str = "month", category: str = "", location: str = "") -> dict:
    """Return crime trend time-series data grouped by month or year, optionally filtered."""
    return tc.crime_trends(group_by, category or None, location or None)


@mcp.tool()
def forecast_hotspots(months_ahead: int = 3, top_n: int = 5) -> dict:
    """Forecast which locations are likely to see rising crime counts in the coming months (trend extrapolation)."""
    return tc.forecast_hotspots(months_ahead, top_n)


@mcp.tool()
def socio_demographic_insights(location: str = "") -> dict:
    """Return socio-economic indicators (unemployment, literacy, poverty) correlated with crime rate."""
    return tc.socio_demographic_insights(location or None)


@mcp.tool()
def offender_demographics() -> dict:
    """Return aggregate offender demographic distributions (gender, age, income, education)."""
    return tc.offender_demographics()


@mcp.tool()
def similar_cases(fir_id: int, top_n: int = 5) -> dict:
    """Find past cases similar to a given FIR based on category, modus operandi, and location."""
    return tc.similar_cases(fir_id, top_n)


@mcp.tool()
def case_summary(fir_id: int) -> dict:
    """Generate an automated natural-language case summary for a given FIR."""
    return tc.case_summary(fir_id)


@mcp.tool()
def investigative_leads(fir_id: int) -> dict:
    """Generate investigative lead recommendations for a given FIR (linked cases, high-risk offenders, gang links)."""
    return tc.investigative_leads(fir_id)


@mcp.tool()
def financial_link_analysis(person_id: int = 0, name: str = "") -> dict:
    """Analyze financial transactions linked to a person, flagging suspicious activity and top counterparties."""
    return tc.financial_link_analysis(person_id or None, name or None)


@mcp.tool()
def flagged_transactions_overview(top_n: int = 20) -> dict:
    """Return the largest/most suspicious flagged financial transactions across the whole database."""
    return tc.flagged_transactions_overview(top_n)


if __name__ == "__main__":
    mcp.run()
