"""
Lightweight natural-language understanding utilities used by the rule-based
fallback agent. Extracts structured entities (FIR references, person names,
locations, crime categories, date ranges, numbers) from free text so the
router can call the right tool(s) without requiring an external LLM.
"""
import re
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import tools_core as tc

FIR_RE = re.compile(r"FIR-\d{4}-\d{5}", re.IGNORECASE)
CASE_NUM_RE = re.compile(r"\b(?:fir|case)\s*(?:id|no\.?|number)?\s*#?\s*(\d+)\b", re.IGNORECASE)
NUMBER_RE = re.compile(r"\btop\s+(\d+)\b|\b(\d+)\s+(?:results|cases|offenders|locations)\b", re.IGNORECASE)
YEAR_RE = re.compile(r"\b(20\d{2})\b")

CATEGORY_KEYWORDS = [
    "Theft", "Burglary", "Robbery", "Chain Snatching", "Vehicle Theft", "Assault",
    "Grievous Hurt", "Homicide", "Kidnapping", "Domestic Violence", "Cyber Fraud",
    "Online Banking Fraud", "Financial Fraud", "Money Laundering", "Extortion",
    "Drug Trafficking", "Human Trafficking", "Illegal Gambling", "Public Nuisance", "Rioting",
]


def extract_fir_number(text):
    m = FIR_RE.search(text)
    return m.group(0).upper() if m else None


def extract_fir_id(text):
    m = CASE_NUM_RE.search(text)
    if m:
        return int(m.group(1))
    return None


def extract_top_n(text, default=10):
    m = NUMBER_RE.search(text)
    if m:
        return int(m.group(1) or m.group(2))
    return default


def extract_year_range(text):
    years = YEAR_RE.findall(text)
    if not years:
        if re.search(r"\blast year\b", text, re.IGNORECASE):
            import datetime
            y = datetime.date.today().year - 1
            return f"{y}-01-01", f"{y}-12-31"
        if re.search(r"\bthis year\b", text, re.IGNORECASE):
            import datetime
            y = datetime.date.today().year
            return f"{y}-01-01", f"{y}-12-31"
        return None, None
    y = years[0]
    return f"{y}-01-01", f"{y}-12-31"


def extract_category(text):
    text_l = text.lower()
    for cat in CATEGORY_KEYWORDS:
        if cat.lower() in text_l:
            return cat
    # common synonyms
    synonyms = {
        "murder": "Homicide", "kill": "Homicide", "steal": "Theft", "stolen": "Theft",
        "fraud": "Financial Fraud", "cyber": "Cyber Fraud", "scam": "Financial Fraud",
        "drug": "Drug Trafficking", "narcotics": "Drug Trafficking",
        "kidnap": "Kidnapping", "abduct": "Kidnapping",
        "gambling": "Illegal Gambling", "extort": "Extortion",
        "riot": "Rioting", "domestic": "Domestic Violence",
    }
    for k, v in synonyms.items():
        if k in text_l:
            return v
    return None


def extract_person_name(text, conn=None):
    """Try to find a known person name mentioned in the text via substring match."""
    own_conn = conn is None
    if own_conn:
        conn = tc._conn()
    # naive: look for capitalized word sequences of length 2 (First Last)
    candidates = re.findall(r"\b([A-Z][a-z]+(?:\s[A-Z][a-z]+)?)\b", text)
    found = None
    for cand in candidates:
        row = conn.execute("SELECT person_id, name FROM persons WHERE name LIKE ? LIMIT 1",
                            (f"%{cand}%",)).fetchone()
        if row:
            found = dict(row)
            break
    if own_conn:
        conn.close()
    return found


def extract_location(text, conn=None):
    own_conn = conn is None
    if own_conn:
        conn = tc._conn()
    rows = conn.execute("SELECT location_id, name, district FROM locations").fetchall()
    found = None
    text_l = text.lower()
    for r in rows:
        if r["district"].lower() in text_l or r["name"].lower() in text_l:
            found = dict(r)
            break
    if own_conn:
        conn.close()
    return found


def extract_status(text):
    text_l = text.lower()
    mapping = {
        "under investigation": "Under Investigation",
        "chargesheet": "Chargesheet Filed",
        "convicted": "Convicted",
        "acquitted": "Acquitted",
        "closed": "Closed",
        "untraced": "Closed - Untraced",
        "pending": "Under Investigation",
        "solved": "Convicted",
    }
    for k, v in mapping.items():
        if k in text_l:
            return v
    return None
