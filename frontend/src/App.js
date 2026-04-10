import { useState, useEffect } from "react";
import "./App.css";
import FunnelOverview from "./components/FunnelOverview";
import RegionChannel from "./components/RegionChannel";
import LeadScoring from "./components/LeadScoring";
import AgentPanel from "./components/AgentPanel";
import Explainability from "./components/Explainability";
import FlowDiagram from "./components/FlowDiagram";

const API = process.env.REACT_APP_BACKEND_URL || "";

const TABS = [
  { key: "funnel", label: "Funnel Overview", icon: "chart-bar" },
  { key: "channels", label: "Channel & Region", icon: "globe" },
  { key: "propensity", label: "Live Scoring", icon: "crosshairs" },
  { key: "agents", label: "Agent Activity", icon: "robot" },
  { key: "explainability", label: "Model Insights", icon: "brain" },
  { key: "flow", label: "Architecture", icon: "project-diagram" },
];

/* Inline SVG logo — Tensormatics geometric mark */
function TensorLogo() {
  return (
    <svg className="header-logo" viewBox="0 0 40 40" fill="none" xmlns="http://www.w3.org/2000/svg">
      <rect width="40" height="40" rx="8" fill="rgba(255,255,255,0.12)" />
      <path d="M12 12L20 8L28 12V20L20 24L12 20V12Z" stroke="#9FC5E8" strokeWidth="1.5" fill="none" />
      <path d="M12 20L20 24L28 20V28L20 32L12 28V20Z" stroke="#D97706" strokeWidth="1.5" fill="none" />
      <circle cx="20" cy="20" r="3" fill="#9FC5E8" />
      <circle cx="12" cy="12" r="1.5" fill="#D97706" />
      <circle cx="28" cy="12" r="1.5" fill="#D97706" />
      <circle cx="12" cy="28" r="1.5" fill="#9FC5E8" />
      <circle cx="28" cy="28" r="1.5" fill="#9FC5E8" />
    </svg>
  );
}

export default function App() {
  const [tab, setTab] = useState("funnel");
  const [kpis, setKpis] = useState(null);

  useEffect(() => {
    fetch(`${API}/api/scores/kpis`).then(r => r.json()).then(setKpis).catch(() => {});
  }, []);

  return (
    <div>
      {/* Header with KPI Strip */}
      <header className="app-header" data-testid="app-header">
        <div className="header-top">
          <TensorLogo />
          <div style={{ flex: 1 }}>
            <div className="header-eyebrow">ISB AMPBA Capstone 2026</div>
            <div className="header-title">Tensormatics Agentic GTM Engine</div>
            <div className="header-tagline">Predictive scoring, automated routing, and explainable AI for go-to-market</div>
          </div>
          <div className="header-status" data-testid="live-status">
            <span className="dot" />
            SYSTEM LIVE
          </div>
        </div>

        {kpis && !kpis.error && (
          <div className="kpi-strip" data-testid="kpi-strip">
            <div className="kpi">
              <div className="kpi-label">Total MQLs</div>
              <div className="kpi-value">{kpis.total_mqls}</div>
              <div className="kpi-sub">Across all origins</div>
            </div>
            <div className="kpi">
              <div className="kpi-label">SAL Acceptance</div>
              <div className="kpi-value">{kpis.sal_rate}%</div>
              <div className="kpi-sub">{kpis.sal_count} accepted</div>
            </div>
            <div className="kpi">
              <div className="kpi-label">SQL Rate</div>
              <div className="kpi-value">{kpis.sql_rate}%</div>
              <div className="kpi-sub">{kpis.sql_count} qualified</div>
            </div>
            <div className="kpi">
              <div className="kpi-label">Win Rate (SQL)</div>
              <div className="kpi-value">{kpis.win_rate_sql}%</div>
              <div className="kpi-sub">{kpis.won_count} paid</div>
            </div>
            <div className="kpi">
              <div className="kpi-label">MQL to Won</div>
              <div className="kpi-value">{kpis.mql_to_won}%</div>
              <div className="kpi-sub">Overall efficiency</div>
            </div>
            {kpis.median_cycle_days && (
              <div className="kpi">
                <div className="kpi-label">Median Cycle</div>
                <div className="kpi-value">{kpis.median_cycle_days}d</div>
                <div className="kpi-sub">Meeting to paid</div>
              </div>
            )}
            <div className="kpi">
              <div className="kpi-label">Auto-accept SAL</div>
              <div className="kpi-value">{kpis.auto_accept_sal}</div>
              <div className="kpi-sub">Model 1 high band</div>
            </div>
            <div className="kpi">
              <div className="kpi-label">Exec Sponsorship</div>
              <div className="kpi-value">{kpis.exec_sponsorship}</div>
              <div className="kpi-sub">Model 3 high band</div>
            </div>
            <div className="kpi">
              <div className="kpi-label">Auto-nurture</div>
              <div className="kpi-value">{kpis.auto_nurture}</div>
              <div className="kpi-sub">Model 1 low band</div>
            </div>
          </div>
        )}
      </header>

      {/* Navigation */}
      <nav className="nav-bar" data-testid="nav-bar">
        {TABS.map(t => (
          <button
            key={t.key}
            data-testid={`tab-${t.key}`}
            className={tab === t.key ? "active" : ""}
            onClick={() => setTab(t.key)}
          >
            {t.label}
          </button>
        ))}
      </nav>

      {/* Main Content */}
      <main className="main-content">
        {tab === "funnel" && <FunnelOverview api={API} />}
        {tab === "channels" && <RegionChannel api={API} />}
        {tab === "propensity" && <LeadScoring api={API} />}
        {tab === "agents" && <AgentPanel api={API} />}
        {tab === "explainability" && <Explainability api={API} />}
        {tab === "flow" && <FlowDiagram />}
      </main>
    </div>
  );
}
