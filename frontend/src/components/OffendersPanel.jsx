import { useEffect, useState } from "react";
import { api } from "../api";
import { t } from "../i18n";

export default function OffendersPanel({ lang, onSelectPerson }) {
  const [rows, setRows] = useState([]);
  const [selected, setSelected] = useState(null);
  const [location, setLocation] = useState("");
  const [error, setError] = useState(null);

  async function load() {
    try {
      const res = await api.topOffenders(15, location || undefined);
      setRows(res.results);
    } catch (e) {
      setError("Backend unreachable.");
    }
  }

  useEffect(() => { load(); }, []); // eslint-disable-line

  async function selectOffender(o) {
    const detail = await api.offenderDetail(o.offender_id);
    setSelected(detail);
  }

  return (
    <div className="grid grid-2">
      <div className="card">
        <h3>{t(lang, "riskRanking")}</h3>
        <div className="search-row">
          <input placeholder="Filter by location..." value={location} onChange={(e) => setLocation(e.target.value)} onKeyDown={(e) => e.key === "Enter" && load()} />
          <button onClick={load}>Filter</button>
        </div>
        {error && <div style={{ color: "var(--danger)" }}>{error}</div>}
        <table>
          <thead><tr><th>Name</th><th>Age</th><th>Priors</th><th>Gang</th><th>Risk</th></tr></thead>
          <tbody>
            {rows.map((o) => (
              <tr key={o.offender_id} className="clickable" onClick={() => selectOffender(o)}>
                <td>{o.name}</td>
                <td>{o.age}</td>
                <td>{o.total_priors}</td>
                <td>{o.gang_affiliation}</td>
                <td><span className={"chip " + o.risk_band.toLowerCase()}>{o.risk_band} ({o.risk_score})</span></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div className="card">
        <h3>Offender Detail</h3>
        {!selected ? (
          <div className="empty-state">Click a row to view full profile, case history, and behavioral pattern.</div>
        ) : selected.error ? (
          <div className="empty-state">{selected.error}</div>
        ) : (
          <div>
            <p style={{ fontSize: 14, fontWeight: 600 }}>{selected.profile.name}</p>
            <p style={{ fontSize: 12.5, color: "var(--text-dim)" }}>
              Age {selected.profile.age} · {selected.profile.gender} · {selected.profile.occupation} · {selected.profile.education_level} · {selected.profile.income_level}
            </p>
            <p style={{ fontSize: 12.5 }}>{selected.explanation}</p>
            <button onClick={() => onSelectPerson({ name: selected.profile.name })} style={{ marginBottom: 10 }}>
              View Criminal Network →
            </button>
            <h4 style={{ fontSize: 12, color: "var(--text-dim)", textTransform: "uppercase" }}>Case History</h4>
            <table>
              <thead><tr><th>FIR</th><th>Date</th><th>Category</th><th>Role</th><th>Status</th></tr></thead>
              <tbody>
                {selected.case_history.map((c) => (
                  <tr key={c.fir_id}><td>{c.fir_number}</td><td>{c.date_filed}</td><td>{c.category}</td><td>{c.role}</td><td>{c.status}</td></tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
