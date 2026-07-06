import { useEffect, useRef, useState } from "react";
import ForceGraph2D from "react-force-graph-2d";
import { api } from "../api";
import { t } from "../i18n";

const ROLE_COLOR = {
  offender: "#ef4444",
  victim: "#22d3ee",
  associate: "#93a2c3",
};
const RISK_COLOR = { High: "#ef4444", Medium: "#f59e0b", Low: "#22c55e" };

export default function NetworkGraph({ lang, initialFocus }) {
  const [name, setName] = useState(initialFocus?.name || "");
  const [depth, setDepth] = useState(2);
  const [data, setData] = useState(null);
  const [groups, setGroups] = useState(null);
  const [mode, setMode] = useState("person"); // person | groups
  const [error, setError] = useState(null);
  const fgRef = useRef();

  async function loadPerson() {
    if (!name.trim()) return;
    setError(null);
    try {
      const res = await api.network({ name, depth });
      if (res.error) { setError(res.error); setData(null); return; }
      setData(res);
    } catch (e) {
      setError("Backend unreachable.");
    }
  }

  async function loadGroups() {
    setError(null);
    try {
      const res = await api.organizedGroups(3);
      setGroups(res);
    } catch (e) {
      setError("Backend unreachable.");
    }
  }

  useEffect(() => {
    if (initialFocus?.name) {
      setName(initialFocus.name);
    }
  }, [initialFocus]);

  useEffect(() => {
    if (name) loadPerson();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const graphData = (() => {
    if (mode === "groups" && groups) {
      const nodes = [];
      const links = [];
      groups.clusters.forEach((cluster, ci) => {
        cluster.members.forEach((m) => {
          nodes.push({
            id: `${ci}-${m.person_id}`, name: m.name, role: "offender",
            risk_band: m.risk_band, gang: m.gang_affiliation, cluster: ci,
          });
        });
        for (let i = 0; i < cluster.members.length; i++) {
          for (let j = i + 1; j < cluster.members.length; j++) {
            links.push({ source: `${ci}-${cluster.members[i].person_id}`, target: `${ci}-${cluster.members[j].person_id}` });
          }
        }
      });
      return { nodes, links };
    }
    if (mode === "person" && data) {
      const nodes = data.nodes.map((n) => ({ id: n.person_id, ...n }));
      const links = data.edges.map((e) => ({ source: e.person_id_a, target: e.person_id_b, relation: e.relation_type }));
      return { nodes, links };
    }
    return { nodes: [], links: [] };
  })();

  return (
    <div>
      <div className="card" style={{ marginBottom: 14 }}>
        <div className="search-row" style={{ alignItems: "center" }}>
          <button className={mode === "person" ? "" : "secondary"} onClick={() => setMode("person")}>Person Network</button>
          <button className={mode === "groups" ? "" : "secondary"} onClick={() => { setMode("groups"); loadGroups(); }}>Organized Groups</button>
          {mode === "person" && (
            <>
              <input placeholder={t(lang, "searchPerson")} value={name} onChange={(e) => setName(e.target.value)} onKeyDown={(e) => e.key === "Enter" && loadPerson()} />
              <label style={{ fontSize: 12, color: "var(--text-dim)" }}>
                {t(lang, "depth")}:{" "}
                <select value={depth} onChange={(e) => setDepth(Number(e.target.value))}>
                  <option value={1}>1</option>
                  <option value={2}>2</option>
                  <option value={3}>3</option>
                </select>
              </label>
              <button onClick={loadPerson}>{t(lang, "loadNetwork")}</button>
            </>
          )}
        </div>
        {error && <div style={{ color: "var(--danger)", fontSize: 12.5 }}>{error}</div>}
        <div className="legend-row">
          <span><span className="legend-dot" style={{ background: ROLE_COLOR.offender }} /> Offender</span>
          <span><span className="legend-dot" style={{ background: ROLE_COLOR.victim }} /> Victim</span>
          <span><span className="legend-dot" style={{ background: ROLE_COLOR.associate }} /> Associate</span>
        </div>
      </div>

      <div className="card" style={{ height: "62vh", padding: 0, overflow: "hidden" }}>
        {graphData.nodes.length === 0 ? (
          <div className="empty-state">
            {mode === "person"
              ? "Search a person's name (e.g. a known offender) to visualize their criminal network."
              : "Loading organized-crime clusters..."}
          </div>
        ) : (
          <ForceGraph2D
            ref={fgRef}
            graphData={graphData}
            nodeLabel={(n) => `${n.name}${n.risk_band ? ` (${n.risk_band} risk)` : ""}${n.gang && n.gang !== "None" ? ` - ${n.gang}` : ""}`}
            nodeColor={(n) => (n.is_center ? "#ffffff" : (RISK_COLOR[n.risk_band] || ROLE_COLOR[n.role] || "#93a2c3"))}
            nodeRelSize={5}
            linkColor={() => "rgba(147,162,195,0.35)"}
            backgroundColor="#121a2e"
            width={undefined}
            height={undefined}
          />
        )}
      </div>
      {mode === "groups" && groups && (
        <div className="card" style={{ marginTop: 14 }}>
          <h3>Detected Clusters ({groups.cluster_count})</h3>
          <table>
            <thead><tr><th>Size</th><th>Dominant Label</th></tr></thead>
            <tbody>
              {groups.clusters.map((c, i) => (
                <tr key={i}><td>{c.size}</td><td>{c.dominant_gang_label}</td></tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
