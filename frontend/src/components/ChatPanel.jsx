import { useEffect, useRef, useState } from "react";
import { api } from "../api";
import { t } from "../i18n";
import jsPDF from "jspdf";

const SUGGESTIONS = [
  "Show me the top 5 crime hotspots this year",
  "Summarize FIR-2023-00120",
  "What is the criminal record of the top risk offender?",
  "Detect organized crime groups",
  "Show socio economic factors correlated with crime",
  "Forecast hotspots for the next 3 months",
];

export default function ChatPanel({ role, lang, sessionId, onPersonFocus }) {
  const [messages, setMessages] = useState([
    { role: "assistant", text: "Hello. I'm the Crime Intelligence Assistant. Ask me about FIRs, offenders, criminal networks, hotspots, trends, or financial links." },
  ]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [recording, setRecording] = useState(false);
  const recognitionRef = useRef(null);
  const scrollRef = useRef(null);

  useEffect(() => {
    scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight, behavior: "smooth" });
  }, [messages]);

  async function send(text) {
    const message = (text ?? input).trim();
    if (!message) return;
    setMessages((m) => [...m, { role: "user", text: message }]);
    setInput("");
    setLoading(true);
    try {
      const res = await api.chat({ session_id: sessionId, message, role, user_name: "sathish", lang });
      setMessages((m) => [...m, { role: "assistant", text: res.reply, denied: res.denied, tool_calls: res.tool_calls, intent: res.intent }]);
    } catch (err) {
      setMessages((m) => [...m, { role: "assistant", text: "Backend unreachable. Make sure the FastAPI server (backend/api.py) is running on http://localhost:8000.", denied: true }]);
    } finally {
      setLoading(false);
    }
  }

  function toggleVoice() {
    const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SpeechRecognition) {
      alert("Voice input is not supported in this browser. Try Chrome.");
      return;
    }
    if (recording) {
      recognitionRef.current?.stop();
      setRecording(false);
      return;
    }
    const recog = new SpeechRecognition();
    recog.lang = lang === "kn" ? "kn-IN" : "en-IN";
    recog.interimResults = false;
    recog.maxAlternatives = 1;
    recog.onresult = (e) => {
      const transcript = e.results[0][0].transcript;
      setInput(transcript);
      recog.stop();
    };
    recog.onend = () => setRecording(false);
    recog.onerror = () => setRecording(false);
    recognitionRef.current = recog;
    recog.start();
    setRecording(true);
  }

  function exportPdf() {
    const doc = new jsPDF();
    doc.setFontSize(14);
    doc.text("Crime Intelligence Conversation Log", 14, 16);
    doc.setFontSize(9);
    doc.text(`Session: ${sessionId}  |  Role: ${role}  |  Generated: ${new Date().toISOString()}`, 14, 22);
    let y = 32;
    doc.setFontSize(10);
    messages.forEach((m) => {
      const prefix = m.role === "user" ? "You: " : "Assistant: ";
      const lines = doc.splitTextToSize(prefix + m.text, 180);
      if (y + lines.length * 5 > 285) { doc.addPage(); y = 20; }
      doc.text(lines, 14, y);
      y += lines.length * 5 + 4;
    });
    doc.save(`crime-intel-conversation-${sessionId}.pdf`);
  }

  return (
    <div className="chat-layout">
      <div className="chat-window">
        <div className="chat-messages" ref={scrollRef}>
          {messages.map((m, i) => (
            <div key={i} className={`msg ${m.role}${m.denied ? " denied" : ""}`}>
              {m.text}
              {m.tool_calls && m.tool_calls.length > 0 && (
                <div className="tool-trace">
                  <strong>{t(lang, "explainability")}:</strong>{" "}
                  {m.tool_calls.map((tc) => tc.tool).join(", ")}
                </div>
              )}
            </div>
          ))}
          {loading && <div className="msg assistant">…</div>}
        </div>
        <div className="chat-input-row">
          <button className={"icon-btn" + (recording ? " recording" : "")} onClick={toggleVoice} title={t(lang, "voiceInput")}>
            🎤
          </button>
          <input
            type="text"
            placeholder={t(lang, "chatPlaceholder")}
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={(e) => { if (e.key === "Enter") send(); }}
          />
          <button onClick={() => send()} disabled={loading}>{t(lang, "send")}</button>
          <button className="secondary" onClick={exportPdf}>{t(lang, "exportPdf")}</button>
        </div>
      </div>

      <div className="side-panel">
        <div className="card">
          <h3>Try asking</h3>
          {SUGGESTIONS.map((s) => (
            <div key={s} className="chip" style={{ cursor: "pointer", display: "block", marginBottom: 6 }} onClick={() => send(s)}>
              {s}
            </div>
          ))}
        </div>
        <div className="card">
          <h3>How this agent works</h3>
          <p style={{ fontSize: 12.5, color: "var(--text-dim)", lineHeight: 1.6 }}>
            Each message is routed by an agentic orchestrator to one or more tools from a shared
            registry (also exposed as a real MCP server in <code>backend/mcp_server/server.py</code>).
            Session context is remembered, so you can ask follow-ups like "show his network" after
            asking about an offender. If an <code>ANTHROPIC_API_KEY</code> is set on the backend, a
            genuine Claude tool-calling agent takes over automatically.
          </p>
        </div>
      </div>
    </div>
  );
}
