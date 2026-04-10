import { useState, useEffect } from "react";
import {
  BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, Legend,
} from "recharts";

export default function FunnelOverview({ api }) {
  const [data, setData] = useState(null);
  const [origins, setOrigins] = useState(null);

  useEffect(() => {
    fetch(`${api}/api/funnel/overview`).then(r => r.json()).then(setData);
    fetch(`${api}/api/funnel/by-origin`).then(r => r.json()).then(setOrigins).catch(() => {});
  }, [api]);

  if (!data) return <div className="loading" data-testid="funnel-loading">Loading funnel data...</div>;

  const maxCount = data.stages[0]?.count || 1;
  const cycleChartData = data.cycle_times.filter(ct => ct.median_days !== null).map(ct => ({ name: ct.transition, days: ct.median_days }));

  return (
    <div data-testid="funnel-overview">
      <div className="section-header">
        <div className="panel-subtitle">Full Journey</div>
        <div className="panel-title" style={{ color: "var(--navy)" }}>Funnel Overview &mdash; MQL to First Paid</div>
      </div>

      {/* KPI Metrics */}
      <div className="metrics-grid" data-testid="funnel-metrics">
        <div className="metric-card">
          <div className="metric-label">Total Leads</div>
          <div className="metric-value" data-testid="metric-total-leads">{data.total_leads}</div>
        </div>
        <div className="metric-card">
          <div className="metric-label">MQL &rarr; Paid</div>
          <div className="metric-value" style={{ color: "var(--ocean)" }}>
            {data.stages.length >= 2
              ? `${((data.stages[data.stages.length - 1].count / data.stages[0].count) * 100).toFixed(1)}%`
              : "N/A"}
          </div>
          <div className="metric-sub">end-to-end conversion</div>
        </div>
        {data.conversions.filter((_, i) => i < 3).map(c => (
          <div className="metric-card" key={c.from + c.to}>
            <div className="metric-label">{c.from} &rarr; {c.to}</div>
            <div className="metric-value" style={{ color: "var(--ocean)" }}>{c.pct}</div>
          </div>
        ))}
      </div>

      {/* FUNNEL SHAPE — Trapezoid visualization */}
      <div className="panel" data-testid="funnel-chart">
        <div className="panel-subtitle">Conversion Funnel</div>
        <div style={{ maxWidth: 750, margin: "0 auto", padding: "16px 0" }}>
          {data.stages.map((stage, i) => {
            const widthPct = Math.max((stage.count / maxCount) * 100, 12);
            const pctOfTop = ((stage.count / maxCount) * 100).toFixed(1);
            const conversion = i > 0 ? data.conversions[i - 1] : null;

            return (
              <div key={stage.key} data-testid={`funnel-bar-${stage.key}`}>
                {/* Conversion rate between stages */}
                {conversion && (
                  <div style={{
                    textAlign: "center",
                    padding: "3px 0",
                    fontSize: 11,
                    fontFamily: "'JetBrains Mono', monospace",
                    color: "var(--amber)",
                    fontWeight: 600,
                  }}>
                    {conversion.pct}
                  </div>
                )}
                {/* Funnel bar */}
                <div style={{ display: "flex", alignItems: "center", justifyContent: "center", marginBottom: 0 }}>
                  <div
                    style={{
                      width: `${widthPct}%`,
                      minWidth: 120,
                      background: `linear-gradient(90deg, var(--ocean) 0%, var(--navy) 100%)`,
                      opacity: 0.9 - (i * 0.05),
                      padding: "10px 16px",
                      display: "flex",
                      justifyContent: "space-between",
                      alignItems: "center",
                      borderRadius: 4,
                      transition: "width 0.4s ease",
                    }}
                  >
                    <span style={{ color: "white", fontWeight: 600, fontSize: 13 }}>{stage.stage}</span>
                    <span style={{ color: "white", fontFamily: "'JetBrains Mono', monospace", fontWeight: 700, fontSize: 15 }}>
                      {stage.count}
                    </span>
                  </div>
                  <span style={{
                    marginLeft: 12,
                    fontFamily: "'JetBrains Mono', monospace",
                    fontSize: 11,
                    color: "var(--text-muted)",
                    minWidth: 45,
                  }}>
                    {pctOfTop}%
                  </span>
                </div>
              </div>
            );
          })}
        </div>
      </div>

      {/* Conversion Rates Table */}
      <div className="panel" data-testid="conversion-table">
        <div className="panel-subtitle">Stage-by-Stage Conversion</div>
        <table className="data-table">
          <thead>
            <tr><th>From</th><th>To</th><th className="num">Rate</th></tr>
          </thead>
          <tbody>
            {data.conversions.map(c => (
              <tr key={c.from + c.to}>
                <td>{c.from}</td>
                <td>{c.to}</td>
                <td className="num" style={{ fontWeight: 700 }}>{c.pct}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div className="grid-2">
        {/* Origin Breakdown */}
        {origins && origins.length > 0 && (
          <div className="panel" data-testid="funnel-origin-chart">
            <div className="panel-subtitle">Funnel by Lead Origin</div>
            <ResponsiveContainer width="100%" height={280}>
              <BarChart data={origins} barGap={2}>
                <XAxis dataKey="origin" tick={{ fontSize: 11, fontFamily: "'JetBrains Mono', monospace" }} />
                <YAxis tick={{ fontSize: 11, fontFamily: "'JetBrains Mono', monospace" }} />
                <Tooltip contentStyle={{ background: "#fff", border: "1px solid #E2E8F0", borderRadius: 6, fontFamily: "'Inter', sans-serif", fontSize: 12, boxShadow: "0 4px 12px rgba(0,0,0,0.08)" }} />
                <Legend wrapperStyle={{ fontSize: 11, fontFamily: "'Inter', sans-serif" }} />
                <Bar dataKey="mql" fill="#065A82" name="MQL" radius={[3,3,0,0]} />
                <Bar dataKey="sal_accepted" fill="#21295C" name="SAL" radius={[3,3,0,0]} />
                <Bar dataKey="qualified_sql" fill="#0F766E" name="SQL" radius={[3,3,0,0]} />
                <Bar dataKey="first_paid" fill="#D97706" name="Won" radius={[3,3,0,0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        )}

        {/* Cycle Time Chart */}
        <div className="panel" data-testid="cycle-time-chart">
          <div className="panel-subtitle">Median Cycle Times (Days)</div>
          {cycleChartData.length > 0 ? (
            <ResponsiveContainer width="100%" height={280}>
              <BarChart data={cycleChartData} layout="vertical" margin={{ left: 150 }}>
                <XAxis type="number" tick={{ fontSize: 11, fontFamily: "'JetBrains Mono', monospace" }} />
                <YAxis type="category" dataKey="name" tick={{ fontSize: 10, fontFamily: "'JetBrains Mono', monospace" }} width={150} />
                <Tooltip contentStyle={{ background: "#fff", border: "1px solid #E2E8F0", borderRadius: 6, fontFamily: "'Inter', sans-serif", fontSize: 12, boxShadow: "0 4px 12px rgba(0,0,0,0.08)" }} />
                <Bar dataKey="days" fill="#D97706" radius={[0,3,3,0]} />
              </BarChart>
            </ResponsiveContainer>
          ) : <div className="loading">No cycle time data</div>}
        </div>
      </div>
    </div>
  );
}
