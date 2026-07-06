import { useState } from "react";
import { t } from "./i18n";
import ChatPanel from "./components/ChatPanel";
import NetworkGraph from "./components/NetworkGraph";
import AnalyticsDashboard from "./components/AnalyticsDashboard";
import OffendersPanel from "./components/OffendersPanel";
import AuditPanel from "./components/AuditPanel";

const ROLES = ["Investigator", "Analyst", "Supervisor", "Policymaker"];
const TABS = [
  { key: "chat", labelKey: "tabChat" },
  { key: "network", labelKey: "tabNetwork" },
  { key: "analytics", labelKey: "tabAnalytics" },
  { key: "offenders", labelKey: "tabOffenders" },
  { key: "audit", labelKey: "tabAudit" },
];

export default function App() {
  const [role, setRole] = useState("Investigator");
  const [lang, setLang] = useState("en");
  const [tab, setTab] = useState("chat");
  const [sessionId] = useState(() => "session-" + Math.random().toString(36).slice(2, 10));
  const [focusPerson, setFocusPerson] = useState(null);

  return (
    <div className="app-shell">
      <div className="topbar">
        <h1>
          {t(lang, "appTitle")}
          <span className="badge">Agentic AI + MCP Prototype</span>
        </h1>
        <div className="topbar-controls">
          <label>
            {t(lang, "role")}:{" "}
            <select value={role} onChange={(e) => setRole(e.target.value)}>
              {ROLES.map((r) => (
                <option key={r} value={r}>{r}</option>
              ))}
            </select>
          </label>
          <label>
            {t(lang, "language")}:{" "}
            <select value={lang} onChange={(e) => setLang(e.target.value)}>
              <option value="en">English</option>
              <option value="kn">ಕನ್ನಡ (Kannada)</option>
            </select>
          </label>
        </div>
      </div>

      <div className="tabs">
        {TABS.map((tb) => (
          <button
            key={tb.key}
            className={"tab-btn" + (tab === tb.key ? " active" : "")}
            onClick={() => setTab(tb.key)}
          >
            {t(lang, tb.labelKey)}
          </button>
        ))}
      </div>

      <div className="tab-content">
        {tab === "chat" && (
          <ChatPanel
            role={role}
            lang={lang}
            sessionId={sessionId}
            onPersonFocus={(p) => { setFocusPerson(p); setTab("network"); }}
          />
        )}
        {tab === "network" && <NetworkGraph lang={lang} initialFocus={focusPerson} />}
        {tab === "analytics" && <AnalyticsDashboard lang={lang} />}
        {tab === "offenders" && <OffendersPanel lang={lang} onSelectPerson={(p) => { setFocusPerson(p); setTab("network"); }} />}
        {tab === "audit" && <AuditPanel lang={lang} role={role} />}
      </div>

      <div className="footer-note">
        Synthetic demo data only. Session: {sessionId} · Role: {role} ·
        {" "}Explainable AI: every answer below is traceable to the underlying tool call + database rows.
      </div>
    </div>
  );
}
