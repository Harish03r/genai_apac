import { useEffect, useState } from "react";
import { api } from "../api";
import { t } from "../i18n";

export default function AuditPanel({ lang, role }) {
  const [logs, setLogs] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => {
    (async () => {
      try {
        const res = await api.audit(role);
        if (res.error) { setError(res.error); return; }
        setLogs(res.logs);
      } catch (e) {
        setError("Backend unreachable.");
      }
    })();
  }, [role]);

  return (
    <div className="card">
      <h3>{t(lang, "auditTitle")}</h3>
      {error && <div className="empty-state">{error === "Access restricted to Supervisor/Analyst roles." ? t(lang, "noAccess") : error}</div>}
      {logs && (
        <table>
          <thead><tr><th>Timestamp (UTC)</th><th>Role</th><th>User</th><th>Action</th><th>Query</th></tr></thead>
          <tbody>
            {logs.map((l) => (
              <tr key={l.log_id}>
                <td>{l.ts}</td><td>{l.user_role}</td><td>{l.user_name}</td><td>{l.action}</td><td>{l.query_text}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      <p style={{ fontSize: 11, color: "var(--text-dim)", marginTop: 10 }}>
        Every conversational query is logged with role, user, resolved intent, and denied/allowed status,
        satisfying secure role-based access + traceability requirements.
      </p>
    </div>
  );
}
