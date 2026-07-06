"""
Synthetic Crime Intelligence Dataset Generator
Generates a realistic (fully synthetic, anonymized) crime database for the
Conversational Crime Intelligence Platform prototype.

NOTE: All data is randomly generated. No real persons, cases, or locations
are represented. Location names, department names, etc. are generic.
"""
import sqlite3
import random
import json
import os
from datetime import datetime, timedelta

from faker import Faker

fake = Faker()
Faker.seed(42)
random.seed(42)

DB_PATH = os.path.join(os.path.dirname(__file__), "crime.db")

CRIME_CATEGORIES = [
    ("Theft", "Sec.379", "Property", 2),
    ("Burglary", "Sec.457/380", "Property", 3),
    ("Robbery", "Sec.392", "Property", 4),
    ("Chain Snatching", "Sec.379-A", "Property", 3),
    ("Vehicle Theft", "Sec.379", "Property", 2),
    ("Assault", "Sec.323/324", "Violent", 3),
    ("Grievous Hurt", "Sec.325", "Violent", 4),
    ("Homicide", "Sec.302", "Violent", 5),
    ("Kidnapping", "Sec.363", "Violent", 5),
    ("Domestic Violence", "Sec.498-A", "Violent", 3),
    ("Cyber Fraud", "Sec.420/66-D", "Cyber/Financial", 3),
    ("Online Banking Fraud", "Sec.420", "Cyber/Financial", 4),
    ("Financial Fraud", "Sec.420", "Cyber/Financial", 4),
    ("Money Laundering", "PMLA", "Cyber/Financial", 5),
    ("Extortion", "Sec.384", "Organized Crime", 4),
    ("Drug Trafficking", "NDPS Act", "Organized Crime", 5),
    ("Human Trafficking", "Sec.370", "Organized Crime", 5),
    ("Illegal Gambling", "Public Gambling Act", "Organized Crime", 2),
    ("Public Nuisance", "Sec.268", "Misc", 1),
    ("Rioting", "Sec.147/148", "Public Order", 3),
]

MODUS_OPERANDI = [
    "Used stolen vehicle to flee scene", "Impersonated delivery personnel",
    "Exploited unlocked entry point", "Used social engineering over phone call",
    "Coordinated group operation with lookout", "Used fake KYC documents",
    "Targeted ATM/banking customers", "Used online marketplace listing as bait",
    "Night-time break-in via rear access", "Used forged identity documents",
    "Targeted lone commuters on public transport", "Used shell companies for fund transfer",
    "Approached victim via social media", "Used duplicate SIM card fraud",
    "Operated from rented safe house", "Used repeat victim targeting pattern",
]

LOCATION_TYPES = ["Urban Residential", "Urban Commercial", "Slum/Informal Settlement",
                   "Industrial Zone", "Rural/Peri-urban", "Transit Hub/Station",
                   "Market Area", "IT Corridor"]

OCCUPATIONS = ["Unemployed", "Daily Wage Labourer", "Auto/Cab Driver", "Shopkeeper",
               "IT Professional", "Student", "Domestic Worker", "Factory Worker",
               "Government Employee", "Self-Employed/Business", "Farmer", "Migrant Worker"]

EDUCATION_LEVELS = ["No formal education", "Primary", "Secondary", "Higher Secondary",
                    "Graduate", "Post-Graduate"]

INCOME_LEVELS = ["Below Poverty Line", "Low Income", "Lower-Middle Income",
                 "Middle Income", "Upper-Middle Income", "High Income"]

INVESTIGATION_STATUSES = ["Under Investigation", "Chargesheet Filed", "Convicted",
                           "Acquitted", "Closed - Untraced", "Closed - False Complaint"]

GANGS = ["Silver Line Group", "Riverside Crew", "Northside Syndicate", "None",
         "None", "None", "None", "None", "Eastgate Network", "Metro Fraud Ring"]


def create_schema(conn):
    c = conn.cursor()
    c.executescript("""
    DROP TABLE IF EXISTS locations;
    DROP TABLE IF EXISTS persons;
    DROP TABLE IF EXISTS offenders;
    DROP TABLE IF EXISTS victims;
    DROP TABLE IF EXISTS crime_categories;
    DROP TABLE IF EXISTS firs;
    DROP TABLE IF EXISTS fir_offenders;
    DROP TABLE IF EXISTS fir_victims;
    DROP TABLE IF EXISTS financial_transactions;
    DROP TABLE IF EXISTS network_edges;
    DROP TABLE IF EXISTS investigation_timeline;
    DROP TABLE IF EXISTS socio_economic_indicators;
    DROP TABLE IF EXISTS audit_log;

    CREATE TABLE locations (
        location_id INTEGER PRIMARY KEY,
        name TEXT, area_type TEXT, district TEXT,
        latitude REAL, longitude REAL,
        population INTEGER,
        unemployment_rate REAL,
        literacy_rate REAL,
        poverty_index REAL,
        migrant_population_pct REAL
    );

    CREATE TABLE persons (
        person_id INTEGER PRIMARY KEY,
        name TEXT, age INTEGER, gender TEXT,
        occupation TEXT, education_level TEXT, income_level TEXT,
        location_id INTEGER,
        phone TEXT,
        FOREIGN KEY(location_id) REFERENCES locations(location_id)
    );

    CREATE TABLE offenders (
        offender_id INTEGER PRIMARY KEY,
        person_id INTEGER,
        first_offense_date TEXT,
        total_priors INTEGER,
        is_repeat_offender INTEGER,
        gang_affiliation TEXT,
        risk_score REAL,
        risk_band TEXT,
        FOREIGN KEY(person_id) REFERENCES persons(person_id)
    );

    CREATE TABLE victims (
        victim_id INTEGER PRIMARY KEY,
        person_id INTEGER,
        FOREIGN KEY(person_id) REFERENCES persons(person_id)
    );

    CREATE TABLE crime_categories (
        category_id INTEGER PRIMARY KEY,
        name TEXT, legal_section TEXT, crime_group TEXT, severity INTEGER
    );

    CREATE TABLE firs (
        fir_id INTEGER PRIMARY KEY,
        fir_number TEXT,
        date_filed TEXT,
        location_id INTEGER,
        category_id INTEGER,
        description TEXT,
        modus_operandi TEXT,
        status TEXT,
        investigating_officer TEXT,
        FOREIGN KEY(location_id) REFERENCES locations(location_id),
        FOREIGN KEY(category_id) REFERENCES crime_categories(category_id)
    );

    CREATE TABLE fir_offenders (
        fir_id INTEGER, offender_id INTEGER, role TEXT
    );

    CREATE TABLE fir_victims (
        fir_id INTEGER, victim_id INTEGER
    );

    CREATE TABLE financial_transactions (
        txn_id INTEGER PRIMARY KEY,
        from_person_id INTEGER,
        to_person_id INTEGER,
        amount REAL,
        txn_date TEXT,
        txn_type TEXT,
        flagged_suspicious INTEGER,
        related_fir_id INTEGER
    );

    CREATE TABLE network_edges (
        edge_id INTEGER PRIMARY KEY,
        person_id_a INTEGER,
        person_id_b INTEGER,
        relation_type TEXT,
        strength REAL,
        related_fir_id INTEGER
    );

    CREATE TABLE investigation_timeline (
        event_id INTEGER PRIMARY KEY,
        fir_id INTEGER,
        event_date TEXT,
        event_description TEXT,
        officer TEXT
    );

    CREATE TABLE socio_economic_indicators (
        location_id INTEGER,
        year INTEGER,
        crime_rate_per_1000 REAL,
        unemployment_rate REAL,
        literacy_rate REAL,
        poverty_index REAL
    );

    CREATE TABLE audit_log (
        log_id INTEGER PRIMARY KEY,
        ts TEXT, user_role TEXT, user_name TEXT, action TEXT, query_text TEXT
    );
    """)
    conn.commit()


def gen_locations(conn, n=40):
    c = conn.cursor()
    districts = ["Central District", "North District", "South District", "East District",
                 "West District", "Riverside District", "Harbor District", "Hill District"]
    rows = []
    for i in range(1, n + 1):
        area_type = random.choice(LOCATION_TYPES)
        base_lat, base_lon = 12.97 + random.uniform(-0.3, 0.3), 77.59 + random.uniform(-0.3, 0.3)
        rows.append((
            i, f"{fake.city_suffix().strip() or 'Sector'} {fake.street_name()} Ward {i}",
            area_type, random.choice(districts),
            round(base_lat, 5), round(base_lon, 5),
            random.randint(8000, 250000),
            round(random.uniform(3, 28), 1),
            round(random.uniform(55, 97), 1),
            round(random.uniform(0.05, 0.75), 2),
            round(random.uniform(2, 45), 1),
        ))
    c.executemany("INSERT INTO locations VALUES (?,?,?,?,?,?,?,?,?,?,?)", rows)
    conn.commit()
    return [r[0] for r in rows]


def gen_persons(conn, location_ids, n=900):
    c = conn.cursor()
    rows = []
    for i in range(1, n + 1):
        gender = random.choice(["Male", "Male", "Male", "Female", "Female", "Other"])
        name = fake.name_male() if gender == "Male" else (fake.name_female() if gender == "Female" else fake.name())
        rows.append((
            i, name, random.randint(16, 70), gender,
            random.choice(OCCUPATIONS), random.choice(EDUCATION_LEVELS),
            random.choice(INCOME_LEVELS), random.choice(location_ids),
            fake.numerify("9#########"),
        ))
    c.executemany("INSERT INTO persons VALUES (?,?,?,?,?,?,?,?,?)", rows)
    conn.commit()
    return [r[0] for r in rows]


def gen_categories(conn):
    c = conn.cursor()
    rows = [(i + 1, *cat) for i, cat in enumerate(CRIME_CATEGORIES)]
    c.executemany("INSERT INTO crime_categories VALUES (?,?,?,?,?)", rows)
    conn.commit()
    return [r[0] for r in rows]


def gen_offenders_victims(conn, person_ids, n_offenders=260, n_victims=350):
    c = conn.cursor()
    offender_person_ids = random.sample(person_ids, n_offenders)
    remaining = [p for p in person_ids if p not in offender_person_ids]
    victim_person_ids = random.sample(remaining, min(n_victims, len(remaining)))

    offender_rows = []
    for i, pid in enumerate(offender_person_ids, start=1):
        first_offense = fake.date_between(start_date="-8y", end_date="-30d")
        priors = random.choices([0, 1, 2, 3, 4, 5, 8, 12], weights=[35, 25, 15, 10, 6, 4, 3, 2])[0]
        is_repeat = 1 if priors >= 2 else 0
        gang = random.choice(GANGS) if priors >= 3 else "None"
        # risk score: function of priors, gang affiliation, severity history (approx heuristic)
        risk = min(100, priors * 8 + (20 if gang != "None" else 0) + random.uniform(0, 15))
        band = "High" if risk >= 60 else ("Medium" if risk >= 30 else "Low")
        offender_rows.append((i, pid, first_offense.isoformat(), priors, is_repeat, gang,
                               round(risk, 1), band))
    c.executemany("INSERT INTO offenders VALUES (?,?,?,?,?,?,?,?)", offender_rows)

    victim_rows = [(i, pid) for i, pid in enumerate(victim_person_ids, start=1)]
    c.executemany("INSERT INTO victims VALUES (?,?)", victim_rows)
    conn.commit()
    return offender_rows, victim_rows


def gen_firs_and_links(conn, location_ids, category_ids, offender_rows, victim_rows, n_firs=500):
    c = conn.cursor()
    officers = [f"Officer {fake.last_name()}" for _ in range(25)]
    offender_ids = [r[0] for r in offender_rows]
    victim_ids = [r[0] for r in victim_rows]
    # map offender_id -> person_id, priors, gang for later network edges
    off_map = {r[0]: {"person_id": r[1], "priors": r[3], "gang": r[5]} for r in offender_rows}
    vic_map = {r[0]: r[1] for r in victim_rows}

    fir_rows = []
    fir_offender_rows = []
    fir_victim_rows = []
    timeline_rows = []
    txn_rows = []
    edge_rows = []
    edge_id = 1
    txn_id = 1
    event_id = 1

    start_date = datetime(2019, 1, 1)
    end_date = datetime(2026, 7, 6)
    span_days = (end_date - start_date).days

    # weight recent months/certain locations higher to create hotspots & seasonality
    hotspot_locations = random.sample(location_ids, 6)

    # Partition offenders into small persistent "crews" so that repeat
    # co-offending forms distinguishable clusters (organized-crime-like
    # subgraphs) instead of one giant randomly-connected component.
    shuffled_offenders = offender_ids[:]
    random.shuffle(shuffled_offenders)
    crew_size = 6
    crews = [shuffled_offenders[i:i + crew_size] for i in range(0, len(shuffled_offenders), crew_size)]
    crew_of = {}
    for crew in crews:
        for oid in crew:
            crew_of[oid] = crew

    for fid in range(1, n_firs + 1):
        if random.random() < 0.35:
            loc = random.choice(hotspot_locations)
        else:
            loc = random.choice(location_ids)
        cat = random.choices(category_ids, weights=[10, 8, 5, 6, 9, 8, 4, 1, 2, 5,
                                                      7, 6, 5, 1, 3, 2, 1, 3, 4, 3])[0]
        # seasonal bias: more property crime around festival months (Oct-Dec), sample day
        day_offset = random.randint(0, span_days)
        date_filed = start_date + timedelta(days=day_offset)
        if cat in (1, 2, 3, 4, 5):  # property crimes bumped in Oct-Dec
            if random.random() < 0.4:
                date_filed = date_filed.replace(month=random.choice([10, 11, 12]), day=min(date_filed.day, 28))
        status = random.choices(INVESTIGATION_STATUSES, weights=[30, 20, 12, 8, 20, 10])[0]

        n_offenders_in_case = random.choices([1, 2, 3, 4], weights=[55, 25, 12, 8])[0]
        primary = random.choice(offender_ids)
        if n_offenders_in_case == 1:
            case_offenders = [primary]
        else:
            crew = [o for o in crew_of.get(primary, [primary]) if o != primary]
            random.shuffle(crew)
            extra_needed = min(n_offenders_in_case - 1, len(offender_ids) - 1)
            co_offenders = crew[:extra_needed]
            if len(co_offenders) < extra_needed:
                pool = [o for o in offender_ids if o != primary and o not in co_offenders]
                co_offenders += random.sample(pool, extra_needed - len(co_offenders))
            case_offenders = [primary] + co_offenders
        n_victims_in_case = random.choices([1, 2], weights=[85, 15])[0]
        case_victims = random.sample(victim_ids, min(n_victims_in_case, len(victim_ids)))

        fir_number = f"FIR-{date_filed.year}-{fid:05d}"
        fir_rows.append((
            fid, fir_number, date_filed.date().isoformat(), loc, cat,
            f"{fake.sentence(nb_words=10)}",
            random.choice(MODUS_OPERANDI),
            status, random.choice(officers),
        ))

        for idx, oid in enumerate(case_offenders):
            role = "Primary" if idx == 0 else "Accomplice"
            fir_offender_rows.append((fid, oid, role))
        for vid in case_victims:
            fir_victim_rows.append((fid, vid))

        # timeline events
        events = ["FIR Registered", "Initial Investigation", "Evidence Collected",
                  "Suspect Identified", "Chargesheet Filed", "Case Disposed"]
        n_events = random.randint(2, 4) if status == "Under Investigation" else random.randint(3, 6)
        cursor_date = date_filed
        for e in range(n_events):
            cursor_date = cursor_date + timedelta(days=random.randint(2, 45))
            if cursor_date > end_date:
                break
            timeline_rows.append((event_id, fid, cursor_date.date().isoformat(),
                                   random.choice(events), random.choice(officers)))
            event_id += 1

        # network edges: co-accused links
        for a in range(len(case_offenders)):
            for b in range(a + 1, len(case_offenders)):
                pa, pb = off_map[case_offenders[a]]["person_id"], off_map[case_offenders[b]]["person_id"]
                edge_rows.append((edge_id, pa, pb, "co-accused", round(random.uniform(0.5, 1.0), 2), fid))
                edge_id += 1
        # offender-victim edge (case link, weaker)
        for oid in case_offenders:
            for vid in case_victims:
                pa, pb = off_map[oid]["person_id"], vic_map[vid]
                edge_rows.append((edge_id, pa, pb, "accused-victim", round(random.uniform(0.2, 0.6), 2), fid))
                edge_id += 1

        # financial transactions for financial/organized crime categories
        if cat in (11, 12, 13, 14, 15, 16, 17) and case_offenders:
            n_txn = random.randint(1, 4)
            all_people_in_case = [off_map[o]["person_id"] for o in case_offenders] + \
                                  [vic_map[v] for v in case_victims]
            for _ in range(n_txn):
                if len(all_people_in_case) < 2:
                    continue
                frm, to = random.sample(all_people_in_case, 2)
                amt = round(random.uniform(5000, 900000), 2)
                flagged = 1 if amt > 300000 or random.random() < 0.3 else 0
                txn_date = date_filed + timedelta(days=random.randint(-30, 10))
                txn_rows.append((txn_id, frm, to, amt, txn_date.date().isoformat(),
                                  random.choice(["NEFT", "UPI", "Cash Deposit", "Wire Transfer", "Crypto Exchange"]),
                                  flagged, fid))
                txn_id += 1

    # extra gang-affiliation network edges (not tied to a specific FIR) to enrich network graph
    gang_members = {}
    for oid, info in off_map.items():
        if info["gang"] != "None":
            gang_members.setdefault(info["gang"], []).append(info["person_id"])
    for gang, members in gang_members.items():
        for a in range(len(members)):
            for b in range(a + 1, len(members)):
                if random.random() < 0.5:
                    edge_rows.append((edge_id, members[a], members[b], f"gang:{gang}",
                                       round(random.uniform(0.6, 1.0), 2), None))
                    edge_id += 1

    c.executemany("INSERT INTO firs VALUES (?,?,?,?,?,?,?,?,?)", fir_rows)
    c.executemany("INSERT INTO fir_offenders VALUES (?,?,?)", fir_offender_rows)
    c.executemany("INSERT INTO fir_victims VALUES (?,?)", fir_victim_rows)
    c.executemany("INSERT INTO investigation_timeline VALUES (?,?,?,?,?)", timeline_rows)
    c.executemany("INSERT INTO financial_transactions VALUES (?,?,?,?,?,?,?,?)", txn_rows)
    c.executemany("INSERT INTO network_edges VALUES (?,?,?,?,?,?)", edge_rows)
    conn.commit()


def gen_socio_economic(conn, location_ids):
    c = conn.cursor()
    rows = []
    locs = {row[0]: row for row in c.execute("SELECT * FROM locations").fetchall()}
    for loc_id in location_ids:
        base_unemp = locs[loc_id][7]
        base_lit = locs[loc_id][8]
        base_pov = locs[loc_id][9]
        for year in range(2019, 2027):
            drift = (year - 2019) * random.uniform(-0.5, 0.5)
            crime_rate = round(max(0.5, random.uniform(2, 18) + base_pov * 10 - base_lit * 0.05 + drift), 2)
            rows.append((loc_id, year, crime_rate,
                         round(max(0, base_unemp + drift), 1),
                         round(min(100, base_lit - drift), 1),
                         round(max(0, base_pov + drift * 0.02), 2)))
    c.executemany("INSERT INTO socio_economic_indicators VALUES (?,?,?,?,?,?)", rows)
    conn.commit()


def main():
    if os.path.exists(DB_PATH):
        os.remove(DB_PATH)
    conn = sqlite3.connect(DB_PATH)
    create_schema(conn)
    location_ids = gen_locations(conn, n=40)
    person_ids = gen_persons(conn, location_ids, n=900)
    category_ids = gen_categories(conn)
    offender_rows, victim_rows = gen_offenders_victims(conn, person_ids, n_offenders=260, n_victims=350)
    gen_firs_and_links(conn, location_ids, category_ids, offender_rows, victim_rows, n_firs=500)
    gen_socio_economic(conn, location_ids)
    conn.close()
    print(f"Database generated at {DB_PATH}")

    # quick stats
    conn = sqlite3.connect(DB_PATH)
    for t in ["locations", "persons", "offenders", "victims", "crime_categories",
              "firs", "fir_offenders", "fir_victims", "financial_transactions",
              "network_edges", "investigation_timeline", "socio_economic_indicators"]:
        cnt = conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
        print(f"  {t}: {cnt} rows")
    conn.close()


if __name__ == "__main__":
    main()
