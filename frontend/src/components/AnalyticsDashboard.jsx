import { useEffect, useState } from "react";
import {
  BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer,
  LineChart, Line, PieChart, Pie, Cell, Legend,
} from "recharts";
import { api } from "../api";
import { t } from "../i18n";

const COLORS = ["#3b82f6", "#22d3ee", "#f59e0b", "#ef4444", "#22c55e", "#a78bfa", "#f472b6", "#84cc16"];

export default function AnalyticsDashboard({ lang }) {
  const [overview, setOverview] = useState(null);
  const [forecast, setForecast] = useState(null);
  const [socio, setSocio] = useState(null);
  const [demo, setDemo] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => {
    (async () => {
      try {
        const [ov, fc, sc, dm] = await Promise.all([
          api.dashboardOverview(), api.forecast(3, 6), api.socio(), api.offenderDemographics(),
        ]);
        setOverview(ov); setForecast(fc); setSocio(sc); setDemo(dm);
      } catch (e) {
        setError("Could not reach backend at http://localhost:8000. Start it with: uvicorn api:app --port 8000");
      }
    })();
  }, []);

  if (error) return <div className="empty-state">{error}</div>;
  if (!overview) return <div className="empty-state">Loading analytics…</div>;

  const genderData = Object.entries(demo?.gender_distribution || {}).map(([k, v]) => ({ name: k, value: v }));
  const incomeData = Object.entries(demo?.income_level_distribution || {}).map(([k, v]) => ({ name: k, value: v }));
  const ageData = Object.entries(demo?.age_distribution || {}).map(([k, v]) => ({ name: k, value: v }));

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
      <div className="grid grid-4">
        <div className="card stat-card"><div className="stat-value">{overview.total_firs}</div><div className="stat-label">{t(lang, "totalFirs")}</div></div>
        <div className="card stat-card"><div className="stat-value">{overview.open_cases}</div><div className="stat-label">{t(lang, "openCases")}</div></div>
        <div className="card stat-card"><div className="stat-value">{overview.total_offenders}</div><div className="stat-label">{t(lang, "totalOffenders")}</div></div>
        <div className="card stat-card"><div className="stat-value">{overview.flagged_transactions}</div><div className="stat-label">{t(lang, "flaggedTxns")}</div></div>
      </div>

      <div className="grid grid-2">
        <div className="card">
          <h3>{t(lang, "byCategory")}</h3>
          <ResponsiveContainer width="100%" height={260}>
            <BarChart data={overview.by_category} layout="vertical" margin={{ left: 40 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#253453" />
              <XAxis type="number" stroke="#93a2c3" fontSize={11} />
              <YAxis type="category" dataKey="category" stroke="#93a2c3" fontSize={10} width={110} />
              <Tooltip contentStyle={{ background: "#182338", border: "1px solid #253453" }} />
              <Bar dataKey="count" fill="#3b82f6" radius={[0, 4, 4, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>

        <div className="card">
          <h3>{t(lang, "monthlyTrend")}</h3>
          <ResponsiveContainer width="100%" height={260}>
            <LineChart data={overview.monthly_trend}>
              <CartesianGrid strokeDasharray="3 3" stroke="#253453" />
              <XAxis dataKey="period" stroke="#93a2c3" fontSize={9} interval={4} />
              <YAxis stroke="#93a2c3" fontSize={11} />
              <Tooltip contentStyle={{ background: "#182338", border: "1px solid #253453" }} />
              <Line type="monotone" dataKey="count" stroke="#22d3ee" strokeWidth={2} dot={false} />
            </LineChart>
          </ResponsiveContainer>
        </div>
      </div>

      <div className="grid grid-2">
        <div className="card">
          <h3>{t(lang, "hotspotsTitle")}</h3>
          <table>
            <thead><tr><th>Location</th><th>District</th><th>Area Type</th><th>Count</th></tr></thead>
            <tbody>
              {overview.top_hotspots.map((h) => (
                <tr key={h.location_id}><td>{h.name}</td><td>{h.district}</td><td>{h.area_type}</td><td>{h.crime_count}</td></tr>
              ))}
            </tbody>
          </table>
        </div>

        <div className="card">
          <h3>{t(lang, "forecastTitle")}</h3>
          <table>
            <thead><tr><th>Location</th><th>Recent/mo</th><th>Projected</th><th>Trend</th></tr></thead>
            <tbody>
              {forecast?.forecasts.map((f) => (
                <tr key={f.location_id}>
                  <td>{f.name}</td>
                  <td>{f.recent_monthly_count}</td>
                  <td>{f["projected_count_in_3_months"]}</td>
                  <td>
                    <span className={"chip " + (f.trend === "rising" ? "high" : f.trend === "falling" ? "low" : "medium")}>
                      {f.trend}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          <p style={{ fontSize: 11, color: "var(--text-dim)", marginTop: 8 }}>{forecast?.method}</p>
        </div>
      </div>

      <div className="card">
        <h3>Socio-Demographic Correlations</h3>
        {socio && (
          <div style={{ display: "flex", gap: 24, fontSize: 13 }}>
            <div>Crime vs Unemployment: <strong>{socio.correlations.crime_vs_unemployment}</strong></div>
            <div>Crime vs Literacy: <strong>{socio.correlations.crime_vs_literacy}</strong></div>
            <div>Crime vs Poverty Index: <strong>{socio.correlations.crime_vs_poverty_index}</strong></div>
          </div>
        )}
        <p style={{ fontSize: 12, color: "var(--text-dim)", marginTop: 8 }}>{socio?.interpretation}</p>
      </div>

      <div className="grid grid-4">
        <div className="card" style={{ gridColumn: "span 1" }}>
          <h3>{t(lang, "offenderDemographics")} - Gender</h3>
          <ResponsiveContainer width="100%" height={200}>
            <PieChart>
              <Pie data={genderData} dataKey="value" nameKey="name" outerRadius={70} label>
                {genderData.map((_, i) => <Cell key={i} fill={COLORS[i % COLORS.length]} />)}
              </Pie>
              <Tooltip contentStyle={{ background: "#182338", border: "1px solid #253453" }} />
            </PieChart>
          </ResponsiveContainer>
        </div>
        <div className="card" style={{ gridColumn: "span 2" }}>
          <h3>Income Level Distribution</h3>
          <ResponsiveContainer width="100%" height={200}>
            <BarChart data={incomeData}>
              <CartesianGrid strokeDasharray="3 3" stroke="#253453" />
              <XAxis dataKey="name" stroke="#93a2c3" fontSize={9} />
              <YAxis stroke="#93a2c3" fontSize={11} />
              <Tooltip contentStyle={{ background: "#182338", border: "1px solid #253453" }} />
              <Bar dataKey="value" fill="#f59e0b" radius={[4, 4, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
        <div className="card" style={{ gridColumn: "span 1" }}>
          <h3>Age Distribution</h3>
          <ResponsiveContainer width="100%" height={200}>
            <BarChart data={ageData}>
              <CartesianGrid strokeDasharray="3 3" stroke="#253453" />
              <XAxis dataKey="name" stroke="#93a2c3" fontSize={9} />
              <YAxis stroke="#93a2c3" fontSize={11} />
              <Tooltip contentStyle={{ background: "#182338", border: "1px solid #253453" }} />
              <Bar dataKey="value" fill="#a78bfa" radius={[4, 4, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>
    </div>
  );
}
