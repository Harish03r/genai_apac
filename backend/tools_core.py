"""
tools_core.py
Core crime-intelligence tool implementations shared by:
  1. the MCP server (mcp_server/server.py)  -> exposes these as real MCP tools
  2. the FastAPI agent gateway (api.py)      -> calls these directly for low-latency chat responses

Every function returns a plain JSON-serializable dict/list and, where relevant,
an "evidence" list of the underlying rows used -- this is what powers the
"Explainable AI" requirement (every answer is traceable to source records).
"""
import sqlite3
import os
import math
from collections import defaultdict, Counter
from statistics import mean

DB_PATH = os.environ.get("CRIME_DB_PATH", os.path.join(os.path.dirname(__file__), "data", "crime.db"))


def _conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def _rows_to_dicts(rows):
    return [dict(r) for r in rows]


# ---------------------------------------------------------------------------
# 1. FIR retrieval
# ---------------------------------------------------------------------------
def search_firs(keyword=None, location=None, category=None, status=None,
                 date_from=None, date_to=None, limit=25):
    """Search FIRs by free-text keyword, location name, crime category, status, date range."""
    conn = _conn()
    q = """
        SELECT f.fir_id, f.fir_number, f.date_filed, l.name AS location, l.district,
               c.name AS category, c.legal_section, f.status, f.investigating_officer,
               f.description, f.modus_operandi
        FROM firs f
        JOIN locations l ON f.location_id = l.location_id
        JOIN crime_categories c ON f.category_id = c.category_id
        WHERE 1=1
    """
    params = []
    if keyword:
        q += " AND (f.description LIKE ? OR c.name LIKE ? OR f.modus_operandi LIKE ?)"
        kw = f"%{keyword}%"
        params += [kw, kw, kw]
    if location:
        q += " AND (l.name LIKE ? OR l.district LIKE ?)"
        params += [f"%{location}%", f"%{location}%"]
    if category:
        q += " AND c.name LIKE ?"
        params.append(f"%{category}%")
    if status:
        q += " AND f.status LIKE ?"
        params.append(f"%{status}%")
    if date_from:
        q += " AND f.date_filed >= ?"
        params.append(date_from)
    if date_to:
        q += " AND f.date_filed <= ?"
        params.append(date_to)
    q += " ORDER BY f.date_filed DESC LIMIT ?"
    params.append(limit)
    rows = _rows_to_dicts(conn.execute(q, params).fetchall())
    conn.close()
    return {"count": len(rows), "results": rows}


def get_fir_detail(fir_id=None, fir_number=None):
    conn = _conn()
    if fir_number and not fir_id:
        row = conn.execute("SELECT fir_id FROM firs WHERE fir_number = ?", (fir_number,)).fetchone()
        if row:
            fir_id = row["fir_id"]
    if not fir_id:
        conn.close()
        return {"error": "fir_id or fir_number required / not found"}
    fir = conn.execute("""
        SELECT f.*, l.name AS location_name, l.district, c.name AS category, c.legal_section
        FROM firs f JOIN locations l ON f.location_id=l.location_id
        JOIN crime_categories c ON f.category_id=c.category_id
        WHERE f.fir_id = ?""", (fir_id,)).fetchone()
    if not fir:
        conn.close()
        return {"error": f"FIR {fir_id} not found"}
    offenders = _rows_to_dicts(conn.execute("""
        SELECT o.offender_id, p.person_id, p.name, p.age, p.gender, fo.role,
               o.risk_score, o.risk_band, o.total_priors, o.gang_affiliation
        FROM fir_offenders fo
        JOIN offenders o ON fo.offender_id = o.offender_id
        JOIN persons p ON o.person_id = p.person_id
        WHERE fo.fir_id = ?""", (fir_id,)).fetchall())
    victims = _rows_to_dicts(conn.execute("""
        SELECT v.victim_id, p.person_id, p.name, p.age, p.gender
        FROM fir_victims fv
        JOIN victims v ON fv.victim_id = v.victim_id
        JOIN persons p ON v.person_id = p.person_id
        WHERE fv.fir_id = ?""", (fir_id,)).fetchall())
    timeline = _rows_to_dicts(conn.execute("""
        SELECT event_date, event_description, officer FROM investigation_timeline
        WHERE fir_id = ? ORDER BY event_date""", (fir_id,)).fetchall())
    txns = _rows_to_dicts(conn.execute("""
        SELECT * FROM financial_transactions WHERE related_fir_id = ?""", (fir_id,)).fetchall())
    conn.close()
    return {"fir": dict(fir), "offenders": offenders, "victims": victims,
            "timeline": timeline, "financial_transactions": txns}


# ---------------------------------------------------------------------------
# 2. Offender profiling & risk scoring
# ---------------------------------------------------------------------------
def get_offender_profile(offender_id=None, name=None):
    conn = _conn()
    if name and not offender_id:
        row = conn.execute("""
            SELECT o.offender_id FROM offenders o JOIN persons p ON o.person_id=p.person_id
            WHERE p.name LIKE ? LIMIT 1""", (f"%{name}%",)).fetchone()
        if row:
            offender_id = row["offender_id"]
    if not offender_id:
        conn.close()
        return {"error": "offender not found"}
    off = conn.execute("""
        SELECT o.*, p.name, p.age, p.gender, p.occupation, p.education_level,
               p.income_level, l.name AS home_location
        FROM offenders o JOIN persons p ON o.person_id = p.person_id
        JOIN locations l ON p.location_id = l.location_id
        WHERE o.offender_id = ?""", (offender_id,)).fetchone()
    if not off:
        conn.close()
        return {"error": f"offender {offender_id} not found"}
    cases = _rows_to_dicts(conn.execute("""
        SELECT f.fir_id, f.fir_number, f.date_filed, c.name AS category, f.status,
               l.name AS location, fo.role
        FROM fir_offenders fo JOIN firs f ON fo.fir_id = f.fir_id
        JOIN crime_categories c ON f.category_id = c.category_id
        JOIN locations l ON f.location_id = l.location_id
        WHERE fo.offender_id = ? ORDER BY f.date_filed""", (offender_id,)).fetchall())
    mo_counter = Counter()
    cat_counter = Counter()
    for c in cases:
        cat_counter[c["category"]] += 1
    behavior_pattern = cat_counter.most_common(3)
    conn.close()
    return {
        "profile": dict(off),
        "case_history": cases,
        "behavioral_pattern": [{"category": k, "count": v} for k, v in behavior_pattern],
        "explanation": (
            f"Risk score {off['risk_score']} ({off['risk_band']}) is derived from "
            f"{off['total_priors']} prior case(s), gang affiliation "
            f"'{off['gang_affiliation']}', and repeat-offender status."
        ),
    }


def offender_risk_ranking(top_n=10, location=None, min_band=None):
    conn = _conn()
    q = """
        SELECT o.offender_id, p.name, p.age, p.gender, l.name AS location,
               o.total_priors, o.gang_affiliation, o.risk_score, o.risk_band
        FROM offenders o JOIN persons p ON o.person_id = p.person_id
        JOIN locations l ON p.location_id = l.location_id
        WHERE 1=1
    """
    params = []
    if location:
        q += " AND l.name LIKE ?"
        params.append(f"%{location}%")
    if min_band:
        q += " AND o.risk_band = ?"
        params.append(min_band)
    q += " ORDER BY o.risk_score DESC LIMIT ?"
    params.append(top_n)
    rows = _rows_to_dicts(conn.execute(q, params).fetchall())
    conn.close()
    return {"count": len(rows), "results": rows}


# ---------------------------------------------------------------------------
# 3. Criminal network analysis
# ---------------------------------------------------------------------------
def get_criminal_network(person_id=None, name=None, depth=1):
    conn = _conn()
    if name and not person_id:
        row = conn.execute("SELECT person_id FROM persons WHERE name LIKE ? LIMIT 1",
                            (f"%{name}%",)).fetchone()
        if row:
            person_id = row["person_id"]
    if not person_id:
        conn.close()
        return {"error": "person not found"}

    visited = {person_id}
    frontier = {person_id}
    edges = []
    for _ in range(max(1, depth)):
        if not frontier:
            break
        placeholders = ",".join("?" * len(frontier))
        rows = conn.execute(f"""
            SELECT * FROM network_edges
            WHERE person_id_a IN ({placeholders}) OR person_id_b IN ({placeholders})
        """, list(frontier) * 2).fetchall()
        next_frontier = set()
        for r in rows:
            edges.append(dict(r))
            next_frontier.add(r["person_id_a"])
            next_frontier.add(r["person_id_b"])
        frontier = next_frontier - visited
        visited |= next_frontier

    node_ids = list(visited)
    nodes = []
    if node_ids:
        placeholders = ",".join("?" * len(node_ids))
        prows = conn.execute(f"""
            SELECT p.person_id, p.name, p.age, p.gender,
                   o.offender_id, o.risk_band, o.gang_affiliation,
                   v.victim_id
            FROM persons p
            LEFT JOIN offenders o ON o.person_id = p.person_id
            LEFT JOIN victims v ON v.person_id = p.person_id
            WHERE p.person_id IN ({placeholders})
        """, node_ids).fetchall()
        for r in prows:
            r = dict(r)
            role = "offender" if r["offender_id"] else ("victim" if r["victim_id"] else "associate")
            nodes.append({
                "person_id": r["person_id"], "name": r["name"], "age": r["age"],
                "gender": r["gender"], "role": role,
                "risk_band": r["risk_band"], "gang_affiliation": r["gang_affiliation"],
                "is_center": r["person_id"] == person_id,
            })
    conn.close()
    # de-dupe edges
    seen = set()
    uniq_edges = []
    for e in edges:
        key = tuple(sorted([e["person_id_a"], e["person_id_b"]])) + (e["relation_type"],)
        if key not in seen:
            seen.add(key)
            uniq_edges.append(e)
    return {"center_person_id": person_id, "nodes": nodes, "edges": uniq_edges}


def detect_organized_groups(min_size=3):
    """Connected-component detection over the network_edges graph to surface
    organized crime groups / repeat-offender clusters."""
    conn = _conn()
    # Only cluster on offender-offender links (co-accused / gang affiliation).
    # Shared-victim edges are deliberately excluded here: two unrelated
    # offenders who happen to have victimized people in overlapping social
    # circles are not an "organized group" -- including those edges would
    # bridge unrelated cases into one meaningless giant component.
    edges = _rows_to_dicts(conn.execute("""
        SELECT person_id_a, person_id_b, relation_type FROM network_edges
        WHERE relation_type = 'co-accused' OR relation_type LIKE 'gang:%'
    """).fetchall())
    adj = defaultdict(set)
    for e in edges:
        adj[e["person_id_a"]].add(e["person_id_b"])
        adj[e["person_id_b"]].add(e["person_id_a"])

    visited = set()
    clusters = []
    for node in adj:
        if node in visited:
            continue
        stack = [node]
        comp = set()
        while stack:
            n = stack.pop()
            if n in comp:
                continue
            comp.add(n)
            stack.extend(adj[n] - comp)
        visited |= comp
        if len(comp) >= min_size:
            clusters.append(comp)

    results = []
    for comp in sorted(clusters, key=len, reverse=True)[:15]:
        placeholders = ",".join("?" * len(comp))
        members = _rows_to_dicts(conn.execute(f"""
            SELECT p.person_id, p.name, o.risk_band, o.gang_affiliation, o.total_priors
            FROM persons p LEFT JOIN offenders o ON o.person_id = p.person_id
            WHERE p.person_id IN ({placeholders})""", list(comp)).fetchall())
        gangs = Counter(m["gang_affiliation"] for m in members if m["gang_affiliation"] and m["gang_affiliation"] != "None")
        results.append({
            "size": len(comp),
            "members": members,
            "dominant_gang_label": gangs.most_common(1)[0][0] if gangs else "Unlabeled cluster",
        })
    conn.close()
    return {"cluster_count": len(results), "clusters": results}


# ---------------------------------------------------------------------------
# 4. Crime pattern / trend analytics
# ---------------------------------------------------------------------------
def crime_hotspots(top_n=10, category=None, date_from=None, date_to=None):
    conn = _conn()
    q = """
        SELECT l.location_id, l.name, l.district, l.area_type, l.latitude, l.longitude,
               COUNT(*) AS crime_count
        FROM firs f JOIN locations l ON f.location_id = l.location_id
        JOIN crime_categories c ON f.category_id = c.category_id
        WHERE 1=1
    """
    params = []
    if category:
        q += " AND c.name LIKE ?"
        params.append(f"%{category}%")
    if date_from:
        q += " AND f.date_filed >= ?"
        params.append(date_from)
    if date_to:
        q += " AND f.date_filed <= ?"
        params.append(date_to)
    q += " GROUP BY l.location_id ORDER BY crime_count DESC LIMIT ?"
    params.append(top_n)
    rows = _rows_to_dicts(conn.execute(q, params).fetchall())
    conn.close()
    return {"count": len(rows), "hotspots": rows}


def crime_trends(group_by="month", category=None, location=None):
    conn = _conn()
    date_expr = "substr(f.date_filed,1,7)" if group_by == "month" else "substr(f.date_filed,1,4)"
    q = f"""
        SELECT {date_expr} AS period, c.name AS category, COUNT(*) AS count
        FROM firs f JOIN crime_categories c ON f.category_id = c.category_id
        JOIN locations l ON f.location_id = l.location_id
        WHERE 1=1
    """
    params = []
    if category:
        q += " AND c.name LIKE ?"
        params.append(f"%{category}%")
    if location:
        q += " AND l.name LIKE ?"
        params.append(f"%{location}%")
    q += " GROUP BY period, c.name ORDER BY period"
    rows = _rows_to_dicts(conn.execute(q, params).fetchall())
    conn.close()
    # pivot into {period: total}
    totals = defaultdict(int)
    for r in rows:
        totals[r["period"]] += r["count"]
    series = [{"period": k, "count": v} for k, v in sorted(totals.items())]
    return {"series": series, "breakdown": rows}


def forecast_hotspots(months_ahead=3, top_n=5):
    """Simple linear-trend extrapolation per location over monthly crime counts."""
    conn = _conn()
    rows = _rows_to_dicts(conn.execute("""
        SELECT l.location_id, l.name, substr(f.date_filed,1,7) AS month, COUNT(*) AS count
        FROM firs f JOIN locations l ON f.location_id = l.location_id
        GROUP BY l.location_id, month
        ORDER BY l.location_id, month
    """).fetchall())
    conn.close()
    by_loc = defaultdict(list)
    for r in rows:
        by_loc[r["location_id"]].append(r)

    forecasts = []
    for loc_id, series in by_loc.items():
        if len(series) < 3:
            continue
        counts = [s["count"] for s in series[-6:]]  # last 6 months
        n = len(counts)
        xs = list(range(n))
        x_mean = mean(xs)
        y_mean = mean(counts)
        denom = sum((x - x_mean) ** 2 for x in xs) or 1
        slope = sum((xs[i] - x_mean) * (counts[i] - y_mean) for i in range(n)) / denom
        intercept = y_mean - slope * x_mean
        projected = max(0, round(intercept + slope * (n - 1 + months_ahead), 1))
        current = counts[-1]
        trend = "rising" if slope > 0.15 else ("falling" if slope < -0.15 else "stable")
        forecasts.append({
            "location_id": loc_id, "name": series[-1]["name"],
            "recent_monthly_count": current,
            "projected_count_in_%d_months" % months_ahead: projected,
            "trend": trend, "slope": round(slope, 2),
        })
    forecasts.sort(key=lambda x: x["projected_count_in_%d_months" % months_ahead], reverse=True)
    return {"months_ahead": months_ahead, "forecasts": forecasts[:top_n],
            "method": "Linear regression trend extrapolation over trailing 6 months of FIR counts per location (heuristic baseline; replace with Vertex AI Forecasting/BQML in production)."}


# ---------------------------------------------------------------------------
# 5. Sociological / socio-demographic insights
# ---------------------------------------------------------------------------
def socio_demographic_insights(location=None):
    conn = _conn()
    q = """
        SELECT l.name, l.area_type, l.district, s.year, s.crime_rate_per_1000,
               s.unemployment_rate, s.literacy_rate, s.poverty_index
        FROM socio_economic_indicators s JOIN locations l ON s.location_id = l.location_id
        WHERE 1=1
    """
    params = []
    if location:
        q += " AND l.name LIKE ?"
        params.append(f"%{location}%")
    q += " ORDER BY l.name, s.year"
    rows = _rows_to_dicts(conn.execute(q, params).fetchall())
    conn.close()

    # crude correlation of crime rate vs unemployment / poverty / literacy across all rows
    def _corr(xs, ys):
        n = len(xs)
        if n < 2:
            return 0
        mx, my = mean(xs), mean(ys)
        cov = sum((xs[i] - mx) * (ys[i] - my) for i in range(n))
        sx = math.sqrt(sum((x - mx) ** 2 for x in xs))
        sy = math.sqrt(sum((y - my) ** 2 for y in ys))
        return round(cov / (sx * sy), 2) if sx and sy else 0

    crime = [r["crime_rate_per_1000"] for r in rows]
    unemp = [r["unemployment_rate"] for r in rows]
    lit = [r["literacy_rate"] for r in rows]
    pov = [r["poverty_index"] for r in rows]
    correlations = {
        "crime_vs_unemployment": _corr(crime, unemp) if rows else 0,
        "crime_vs_literacy": _corr(crime, lit) if rows else 0,
        "crime_vs_poverty_index": _corr(crime, pov) if rows else 0,
    }
    return {"records": rows, "correlations": correlations,
            "interpretation": "Positive correlation with unemployment/poverty and negative with literacy would indicate socio-economic stress as a crime risk factor in this dataset."}


def offender_demographics():
    conn = _conn()
    rows = _rows_to_dicts(conn.execute("""
        SELECT p.gender, p.age, p.occupation, p.education_level, p.income_level,
               o.risk_band
        FROM offenders o JOIN persons p ON o.person_id = p.person_id
    """).fetchall())
    conn.close()
    gender_counts = Counter(r["gender"] for r in rows)
    income_counts = Counter(r["income_level"] for r in rows)
    education_counts = Counter(r["education_level"] for r in rows)
    age_buckets = Counter()
    for r in rows:
        age = r["age"]
        bucket = f"{(age // 10) * 10}-{(age // 10) * 10 + 9}"
        age_buckets[bucket] += 1
    return {
        "gender_distribution": dict(gender_counts),
        "income_level_distribution": dict(income_counts),
        "education_distribution": dict(education_counts),
        "age_distribution": dict(sorted(age_buckets.items())),
    }


# ---------------------------------------------------------------------------
# 6. Investigator decision support
# ---------------------------------------------------------------------------
def similar_cases(fir_id, top_n=5):
    conn = _conn()
    base = conn.execute("SELECT * FROM firs WHERE fir_id = ?", (fir_id,)).fetchone()
    if not base:
        conn.close()
        return {"error": "FIR not found"}
    candidates = _rows_to_dicts(conn.execute("""
        SELECT f.fir_id, f.fir_number, f.date_filed, f.modus_operandi, f.status,
               c.name AS category, l.name AS location, l.location_id, f.category_id
        FROM firs f JOIN crime_categories c ON f.category_id = c.category_id
        JOIN locations l ON f.location_id = l.location_id
        WHERE f.fir_id != ?
    """, (fir_id,)).fetchall())
    conn.close()
    scored = []
    for cand in candidates:
        score = 0
        if cand["category_id"] == base["category_id"]:
            score += 2
        if cand["modus_operandi"] == base["modus_operandi"]:
            score += 2
        if cand["location_id"] == base["location_id"]:
            score += 1
        if score > 0:
            cand = dict(cand)
            cand["similarity_score"] = score
            scored.append(cand)
    scored.sort(key=lambda x: x["similarity_score"], reverse=True)
    return {"base_fir_id": fir_id, "similar_cases": scored[:top_n]}


def case_summary(fir_id):
    detail = get_fir_detail(fir_id=fir_id)
    if "error" in detail:
        return detail
    fir = detail["fir"]
    offenders = detail["offenders"]
    victims = detail["victims"]
    timeline = detail["timeline"]
    lead_offender = offenders[0]["name"] if offenders else "Unidentified"
    narrative = (
        f"{fir['fir_number']} was registered on {fir['date_filed']} at {fir['location_name']} "
        f"({fir['district']}) under category '{fir['category']}' ({fir['legal_section']}). "
        f"Modus operandi: {fir['modus_operandi']}. "
        f"{len(offenders)} accused identified (lead: {lead_offender}), {len(victims)} victim(s) recorded. "
        f"Current status: {fir['status']}. Investigating officer: {fir['investigating_officer']}. "
        f"{len(timeline)} timeline event(s) logged."
    )
    return {"fir_id": fir_id, "narrative": narrative, "detail": detail}


def investigative_leads(fir_id):
    detail = get_fir_detail(fir_id=fir_id)
    if "error" in detail:
        return detail
    sims = similar_cases(fir_id, top_n=5)["similar_cases"]
    leads = []
    unresolved_similar = [s for s in sims if s["status"] == "Under Investigation"]
    if unresolved_similar:
        leads.append({
            "type": "Linked unresolved cases",
            "detail": f"{len(unresolved_similar)} open case(s) share the same category/MO/location and may be linked.",
            "evidence_fir_ids": [s["fir_id"] for s in unresolved_similar],
        })
    for off in detail["offenders"]:
        if off["risk_band"] == "High":
            leads.append({
                "type": "High-risk repeat offender",
                "detail": f"{off['name']} (offender_id={off['offender_id']}) has risk_score={off['risk_score']} "
                          f"and {off['total_priors']} prior case(s) - prioritize for interrogation/surveillance.",
                "evidence_offender_id": off["offender_id"],
            })
        if off["gang_affiliation"] and off["gang_affiliation"] != "None":
            leads.append({
                "type": "Organized crime linkage",
                "detail": f"{off['name']} is affiliated with '{off['gang_affiliation']}'. Recommend cross-checking "
                          f"the group's network for co-offenders in unresolved cases.",
                "evidence_offender_id": off["offender_id"],
            })
    if not leads:
        leads.append({"type": "No strong leads", "detail": "No high-risk offenders or linked cases detected from available data."})
    return {"fir_id": fir_id, "leads": leads}


# ---------------------------------------------------------------------------
# 7. Financial crime & transaction link analysis
# ---------------------------------------------------------------------------
def financial_link_analysis(person_id=None, name=None):
    conn = _conn()
    if name and not person_id:
        row = conn.execute("SELECT person_id FROM persons WHERE name LIKE ? LIMIT 1", (f"%{name}%",)).fetchone()
        if row:
            person_id = row["person_id"]
    if not person_id:
        conn.close()
        return {"error": "person not found"}
    txns = _rows_to_dicts(conn.execute("""
        SELECT t.*, pf.name AS from_name, pt.name AS to_name
        FROM financial_transactions t
        JOIN persons pf ON t.from_person_id = pf.person_id
        JOIN persons pt ON t.to_person_id = pt.person_id
        WHERE t.from_person_id = ? OR t.to_person_id = ?
        ORDER BY t.txn_date
    """, (person_id, person_id)).fetchall())
    conn.close()
    flagged = [t for t in txns if t["flagged_suspicious"]]
    total_amount = sum(t["amount"] for t in txns)
    counterparties = Counter()
    for t in txns:
        other = t["to_name"] if t["from_person_id"] == person_id else t["from_name"]
        counterparties[other] += 1
    return {
        "person_id": person_id,
        "transaction_count": len(txns),
        "flagged_count": len(flagged),
        "total_amount": round(total_amount, 2),
        "transactions": txns,
        "flagged_transactions": flagged,
        "top_counterparties": counterparties.most_common(5),
    }


def flagged_transactions_overview(top_n=20):
    conn = _conn()
    rows = _rows_to_dicts(conn.execute("""
        SELECT t.*, pf.name AS from_name, pt.name AS to_name
        FROM financial_transactions t
        JOIN persons pf ON t.from_person_id = pf.person_id
        JOIN persons pt ON t.to_person_id = pt.person_id
        WHERE t.flagged_suspicious = 1
        ORDER BY t.amount DESC LIMIT ?
    """, (top_n,)).fetchall())
    conn.close()
    return {"count": len(rows), "flagged_transactions": rows}


# ---------------------------------------------------------------------------
# Registry: name -> callable  (used by both the MCP server and the agent router)
# ---------------------------------------------------------------------------
TOOL_REGISTRY = {
    "search_firs": search_firs,
    "get_fir_detail": get_fir_detail,
    "get_offender_profile": get_offender_profile,
    "offender_risk_ranking": offender_risk_ranking,
    "get_criminal_network": get_criminal_network,
    "detect_organized_groups": detect_organized_groups,
    "crime_hotspots": crime_hotspots,
    "crime_trends": crime_trends,
    "forecast_hotspots": forecast_hotspots,
    "socio_demographic_insights": socio_demographic_insights,
    "offender_demographics": offender_demographics,
    "similar_cases": similar_cases,
    "case_summary": case_summary,
    "investigative_leads": investigative_leads,
    "financial_link_analysis": financial_link_analysis,
    "flagged_transactions_overview": flagged_transactions_overview,
}
