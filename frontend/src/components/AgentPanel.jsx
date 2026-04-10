import { useState, useEffect, useRef } from "react";
import {
  BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer,
  PieChart, Pie, Cell,
} from "recharts";

const COLORS = ["#065A82", "#21295C", "#0F766E", "#D97706", "#7C3AED"];

export default function AgentPanel({ api }) {
  const [leadIds, setLeadIds] = useState([]);
  const [selectedLead, setSelectedLead] = useState("");
  const [notes, setNotes] = useState("");
  const [history, setHistory] = useState([]);
  const [running, setRunning] = useState(null);
  const [result, setResult] = useState(null);
  const [stats, setStats] = useState(null);
  const [activeResult, setActiveResult] = useState(null);
  const termRef = useRef(null);

  useEffect(() => {
    fetch(`${api}/api/agents/lead-ids`).then(r => r.json()).then(d => {
      setLeadIds(d.lead_ids || []);
      if (d.lead_ids?.length) setSelectedLead(d.lead_ids[0]);
    });
    loadHistory();
    fetch(`${api}/api/agents/stats`).then(r => r.json()).then(setStats);
  }, [api]);

  const loadHistory = () => {
    fetch(`${api}/api/agents/history?limit=30`).then(r => r.json()).then(setHistory);
  };

  useEffect(() => {
    if (termRef.current) termRef.current.scrollTop = termRef.current.scrollHeight;
  }, [history]);

  const runAgent = async (agent) => {
    setRunning(agent);
    setResult(null);
    setActiveResult(null);
    let body = agent === "stalled" ? {} :
      agent === "log" ? { lead_id: selectedLead, notes: notes || "Discovery call: Budget $50k, timeline 3 months, met with CTO. They need computer vision for quality inspection. Budget ~$50k year 1." } :
      agent === "outbound" ? { top_n: 10 } : { lead_id: selectedLead };
    try {
      const resp = await fetch(`${api}/api/agents/${agent}`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
      const data = await resp.json();
      setResult(data);
      setActiveResult(agent);
      loadHistory();
      fetch(`${api}/api/agents/stats`).then(r => r.json()).then(setStats);
    } catch (err) { setResult({ error: err.message }); setActiveResult(agent); }
    setRunning(null);
  };

  const agents = [
    { key: "triage", label: "SDR Triage", desc: "Score & route MQL lead by propensity band", needsLead: true, icon: "\u2192" },
    { key: "brief", label: "Pre-Discovery", desc: "Generate GPT-4o account research brief for AE", needsLead: true, icon: "\uD83D\uDCCB" },
    { key: "log", label: "Post-Discovery", desc: "Extract & validate discovery call notes with GPT-4o-mini", needsLead: true, needsNotes: true, icon: "\uD83D\uDCDD" },
    { key: "stalled", label: "Stalled Scan", desc: "Scan entire pipeline for SLA breaches & risk", needsLead: false, icon: "\u26A0" },
    { key: "outbound", label: "Outbound Signals", desc: "Apollo signal-based account targeting", needsLead: false, icon: "\uD83C\uDFAF" },
  ];

  const tooltipStyle = { background: "#fff", border: "1px solid #E2E8F0", borderRadius: 6, fontFamily: "'Inter', sans-serif", fontSize: 12, boxShadow: "0 4px 12px rgba(0,0,0,0.08)" };

  return (
    <div data-testid="agent-panel">
      <div className="section-header">
        <div className="panel-subtitle">Agentic Workflows</div>
        <div className="panel-title" style={{ color: "var(--navy)" }}>Agent Control Panel</div>
      </div>

      {/* Target Lead Selector */}
      <div className="panel" style={{ display: "flex", gap: 16, alignItems: "center", flexWrap: "wrap" }}>
        <label style={{ fontFamily: "'JetBrains Mono', monospace", fontSize: 12, letterSpacing: "0.08em", color: "var(--text-secondary)", fontWeight: 600 }}>
          TARGET LEAD:
        </label>
        <select className="select-input" data-testid="agent-lead-select" value={selectedLead} onChange={e => setSelectedLead(e.target.value)}
          style={{ minWidth: 220, fontSize: 13 }}>
          {leadIds.map(id => <option key={id} value={id}>{id}</option>)}
        </select>
        <span style={{ fontSize: 12, color: "var(--text-muted)" }}>{leadIds.length} leads available</span>
      </div>

      {/* Agent Control Cards — Primary Interactive Area */}
      <div data-testid="agent-controls"
        style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(230px, 1fr))", gap: 16, marginBottom: 22 }}>
        {agents.map(a => {
          const isActive = activeResult === a.key;
          const isRunning = running === a.key;
          return (
            <div key={a.key}
              className="panel"
              data-testid={`agent-card-${a.key}`}
              style={{
                borderTop: isActive ? "3px solid var(--ocean)" : "3px solid transparent",
                transition: "border-color 0.2s, box-shadow 0.2s",
                cursor: "default",
                marginBottom: 0,
              }}>
              <div style={{ display: "flex", alignItems: "center", gap: 8, marginBottom: 6 }}>
                <span style={{ fontSize: 18 }}>{a.icon}</span>
                <span style={{ fontSize: 14, fontWeight: 700, color: "var(--navy)" }}>{a.label}</span>
              </div>
              <div style={{ fontSize: 12, color: "var(--text-secondary)", marginBottom: 14, lineHeight: 1.5 }}>{a.desc}</div>
              {a.needsNotes && (
                <textarea
                  className="text-area"
                  data-testid="discovery-notes-input"
                  placeholder="Paste discovery call notes..."
                  value={notes}
                  onChange={e => setNotes(e.target.value)}
                  style={{ marginBottom: 10, minHeight: 60, fontSize: 12 }}
                />
              )}
              <button
                className={`btn ${isRunning ? "" : "btn-primary"}`}
                data-testid={`btn-trigger-agent-${a.key}`}
                disabled={running !== null || (a.needsLead && !selectedLead)}
                onClick={() => runAgent(a.key)}
                style={{ width: "100%", padding: "10px 16px", fontSize: 12, fontWeight: 700, letterSpacing: "0.05em" }}>
                {isRunning ? "RUNNING..." : `RUN ${a.label.toUpperCase()}`}
              </button>
            </div>
          );
        })}
      </div>

      {/* Agent Result — Inline Below Controls */}
      {result && (
        <div className="panel" data-testid="agent-result" style={{ borderLeft: "4px solid var(--ocean)" }}>
          <div className="panel-subtitle">Latest Result</div>
          {result.error ? (
            <div style={{ color: "var(--critical)", fontFamily: "'JetBrains Mono', monospace", padding: 12 }}>{result.error}</div>
          ) : (
            <div>
              {/* Metrics Row */}
              <div style={{ display: "flex", gap: 12, flexWrap: "wrap", marginBottom: 14 }}>
                {result.agent && (
                  <div className="metric-card" style={{ padding: 10 }}>
                    <div className="metric-label">Agent</div>
                    <div style={{ fontFamily: "'JetBrains Mono', monospace", fontWeight: 700, color: "var(--navy)" }}>{result.agent}</div>
                  </div>
                )}
                {result.status && (
                  <div className="metric-card" style={{ padding: 10 }}>
                    <div className="metric-label">Status</div>
                    <div style={{ fontFamily: "'JetBrains Mono', monospace", fontWeight: 700, color: result.status === "error" ? "var(--critical)" : "var(--success)" }}>{result.status}</div>
                  </div>
                )}
                {result.propensity_score !== undefined && (
                  <div className="metric-card" style={{ padding: 10 }}>
                    <div className="metric-label">Propensity</div>
                    <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
                      <span style={{ fontFamily: "'JetBrains Mono', monospace", fontWeight: 700, fontSize: 20, color: "var(--ocean)" }}>
                        {(result.propensity_score * 100).toFixed(1)}%
                      </span>
                      <span className={`badge badge-${result.band}`}>{result.band}</span>
                    </div>
                  </div>
                )}
                {result.action_taken && (
                  <div className="metric-card" style={{ padding: 10 }}>
                    <div className="metric-label">Action</div>
                    <span className="action-pill">{result.action_taken}</span>
                  </div>
                )}
                {result.alerts !== undefined && (
                  <div className="metric-card" style={{ padding: 10 }}>
                    <div className="metric-label">Stalled Alerts</div>
                    <div style={{ fontFamily: "'JetBrains Mono', monospace", fontWeight: 700, fontSize: 22, color: result.alerts > 0 ? "var(--amber)" : "var(--success)" }}>
                      {result.alerts}
                    </div>
                  </div>
                )}
                {result.accounts_scanned !== undefined && (
                  <div className="metric-card" style={{ padding: 10 }}>
                    <div className="metric-label">Accounts Scanned</div>
                    <div style={{ fontFamily: "'JetBrains Mono', monospace", fontWeight: 700, fontSize: 20, color: "var(--navy)" }}>{result.accounts_scanned}</div>
                  </div>
                )}
                {result.high_signal !== undefined && (
                  <div className="metric-card" style={{ padding: 10 }}>
                    <div className="metric-label">High Signal</div>
                    <div style={{ fontFamily: "'JetBrains Mono', monospace", fontWeight: 700, fontSize: 20, color: "var(--teal)" }}>{result.high_signal}</div>
                  </div>
                )}
              </div>

              {/* Brief Text */}
              {result.brief_text && (
                <div style={{ background: "var(--surface-alt)", padding: 16, fontSize: 13, lineHeight: 1.7, whiteSpace: "pre-wrap", marginBottom: 14, border: "1px solid var(--border)", borderRadius: 6 }}
                  data-testid="brief-text-output">
                  {result.brief_text}
                </div>
              )}

              {/* Extracted Fields */}
              {result.extracted && (
                <div style={{ marginBottom: 14 }}>
                  <div className="panel-subtitle">Extracted Fields</div>
                  <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(160px, 1fr))", gap: 8 }}>
                    {Object.entries(result.extracted).map(([k, v]) => (
                      <div key={k} className="metric-card" style={{ padding: 10 }}>
                        <div className="metric-label">{k.replace(/_/g, " ")}</div>
                        <div style={{ fontFamily: "'JetBrains Mono', monospace", fontSize: 12, fontWeight: 600 }}>
                          {typeof v === "boolean" ? (v ? "Yes" : "No") : String(v || "\u2014")}
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {/* SHAP Drivers */}
              {result.top_drivers && result.top_drivers.length > 0 && (
                <div style={{ marginBottom: 14 }}>
                  <div className="panel-subtitle">SHAP Drivers</div>
                  {result.top_drivers.map((d, i) => (
                    <div key={i} className="shap-bar-wrap">
                      <span className="shap-feature">{d.feature}</span>
                      <div className="shap-bar-container">
                        <div className={`shap-bar ${d.contribution >= 0 ? "positive" : "negative"}`}
                          style={{ width: `${Math.min(Math.abs(d.contribution) * 30, 100)}%`, left: d.contribution >= 0 ? "50%" : `${50 - Math.min(Math.abs(d.contribution) * 30, 50)}%` }} />
                      </div>
                      <span className="shap-value">{d.contribution > 0 ? "+" : ""}{d.contribution.toFixed(3)}</span>
                    </div>
                  ))}
                </div>
              )}

              {/* Stalled Deals Table */}
              {result.stalled_leads && result.stalled_leads.length > 0 && (
                <div><div className="panel-subtitle">Stalled Deals ({result.stalled_leads.length})</div>
                  <table className="data-table"><thead><tr><th>Lead</th><th>Stage</th><th className="num">Days</th><th className="num">SLA</th><th className="num">Risk</th><th>Action</th></tr></thead>
                    <tbody>{result.stalled_leads.slice(0, 15).map(s => (
                      <tr key={s.lead_id}><td style={{ fontFamily: "'JetBrains Mono', monospace", fontSize: 11 }}>{s.lead_id}</td>
                        <td><span className="badge badge-mid">{s.stage}</span></td><td className="num">{s.days_in_stage.toFixed(0)}d</td><td className="num">{s.sla_days}d</td>
                        <td className="num"><span className={`badge badge-${s.band}`}>{s.risk_score}%</span></td><td><span className="action-pill coral">{s.action}</span></td></tr>
                    ))}</tbody></table></div>
              )}

              {/* Outbound Targets */}
              {result.targets && result.targets.length > 0 && (
                <div data-testid="outbound-targets"><div className="panel-subtitle">Outbound Signal Targets ({result.targets.length})</div>
                  <table className="data-table"><thead><tr><th>Company</th><th>Industry</th><th className="num">Score</th><th>Band</th><th>Signals</th><th>Action</th></tr></thead>
                    <tbody>{result.targets.slice(0, 15).map(t => (
                      <tr key={t.account_id}><td style={{ fontWeight: 600 }}>{t.company_name}</td><td>{t.industry || "\u2014"}</td>
                        <td className="num">{t.account_signal_score}</td><td><span className={`badge badge-${t.band}`}>{t.band}</span></td>
                        <td style={{ fontSize: 10, fontFamily: "'JetBrains Mono', monospace" }}>{t.top_signals}</td><td><span className="action-pill">{t.action}</span></td></tr>
                    ))}</tbody></table></div>
              )}

              {/* CRM Tool Calls */}
              {result.crm_calls && result.crm_calls.length > 0 && (
                <div style={{ marginTop: 14 }}><div className="panel-subtitle">CRM Tool Calls ({result.crm_calls.length})</div>
                  <div className="terminal" data-testid="crm-tool-log">
                    {result.crm_calls.map((c, i) => (
                      <div key={i} className="terminal-entry"><span className="t-time">[{c.timestamp?.split("T")[1]?.slice(0, 8) || "\u2014"}] </span>
                        <span className="t-crm">{c.tool}</span><span className="t-action"> {JSON.stringify(c.args)}</span></div>
                    ))}</div></div>
              )}
            </div>
          )}
        </div>
      )}

      {/* Agent Run History — Terminal */}
      <div className="panel" data-testid="agent-history-panel">
        <div className="panel-subtitle">Agent Run History</div>
        <div className="terminal" ref={termRef} data-testid="agent-history-terminal">
          {history.length === 0 && <div className="terminal-entry" style={{ color: "#64748B" }}>No agent runs yet. Trigger an agent above.</div>}
          {history.map((run, i) => (
            <div key={i} className="terminal-entry">
              <span className="t-time">[{run.timestamp?.split("T")[0]}] </span>
              <span className="t-agent">{run.agent}</span>
              <span> lead=</span><span className="t-action">{run.lead_id}</span>
              {run.result?.status && <span className="t-score"> status={run.result.status}</span>}
              {run.result?.propensity_score !== undefined && <span className="t-score"> score={run.result.propensity_score.toFixed(3)}</span>}
              {run.result?.band && <span className="t-score"> band={run.result.band}</span>}
              {run.result?.alerts !== undefined && <span className="t-score"> alerts={run.result.alerts}</span>}
            </div>
          ))}
        </div>
      </div>

      {/* Routing & Tools Charts — Below History */}
      {stats && stats.total_runs > 0 && (
        <div className="grid-2">
          <div className="panel" data-testid="agent-routing-chart">
            <div className="panel-subtitle">Agent Routing Distribution</div>
            <div style={{ display: "flex", alignItems: "center" }}>
              <ResponsiveContainer width="55%" height={210}>
                <PieChart>
                  <Pie data={stats.routing} dataKey="count" nameKey="agent" cx="50%" cy="50%" outerRadius={75} innerRadius={30}
                    label={({ percent }) => `${(percent * 100).toFixed(0)}%`} labelLine={false}>
                    {stats.routing.map((_, i) => <Cell key={i} fill={COLORS[i % COLORS.length]} />)}
                  </Pie>
                  <Tooltip contentStyle={tooltipStyle} />
                </PieChart>
              </ResponsiveContainer>
              <div style={{ flex: 1 }}>
                <div className="metric-card" style={{ padding: 10, marginBottom: 10 }}>
                  <div className="metric-label">Total Runs</div>
                  <div style={{ fontFamily: "'JetBrains Mono', monospace", fontWeight: 700, fontSize: 22, color: "var(--navy)" }}>{stats.total_runs}</div>
                </div>
                {stats.routing.map((r, i) => (
                  <div key={r.agent} style={{ display: "flex", alignItems: "center", gap: 8, marginBottom: 4 }}>
                    <div style={{ width: 12, height: 12, borderRadius: 3, background: COLORS[i % COLORS.length], flexShrink: 0 }} />
                    <span style={{ fontSize: 11, color: "var(--text-secondary)", flex: 1 }}>{r.agent.replace(/_/g, " ")}</span>
                    <span style={{ fontFamily: "'JetBrains Mono', monospace", fontSize: 12, fontWeight: 700 }}>{r.count}</span>
                  </div>
                ))}
              </div>
            </div>
          </div>

          <div className="panel" data-testid="agent-tools-chart">
            <div className="panel-subtitle">CRM Tool Usage</div>
            {stats.tools.length > 0 ? (
              <ResponsiveContainer width="100%" height={210}>
                <BarChart data={stats.tools} layout="vertical" margin={{ left: 150 }}>
                  <XAxis type="number" tick={{ fontSize: 11, fontFamily: "'JetBrains Mono', monospace" }} />
                  <YAxis type="category" dataKey="tool" tick={{ fontSize: 9, fontFamily: "'JetBrains Mono', monospace" }} width={150} />
                  <Tooltip contentStyle={tooltipStyle} />
                  <Bar dataKey="count" fill="#D97706" radius={[0,4,4,0]} />
                </BarChart>
              </ResponsiveContainer>
            ) : <div className="loading" style={{ padding: 20 }}>No tool calls recorded yet.</div>}
          </div>
        </div>
      )}
    </div>
  );
}
