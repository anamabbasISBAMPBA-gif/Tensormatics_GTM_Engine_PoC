import { useState, useEffect } from "react";
import {
  BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer,
  PieChart, Pie, Cell, Legend, RadarChart, Radar, PolarGrid, PolarAngleAxis, PolarRadiusAxis,
} from "recharts";

const MODEL_COLORS = { "MQL \u2192 SAL": "#065A82", "SAL \u2192 SQL": "#D97706", "SQL \u2192 Paid": "#0F766E" };

export default function Explainability({ api }) {
  const [modelName, setModelName] = useState("mql_sal");
  const [importance, setImportance] = useState([]);
  const [metrics, setMetrics] = useState(null);
  const [definitions, setDefinitions] = useState([]);
  const [scores, setScores] = useState([]);
  const [loading, setLoading] = useState(false);
  const [allImportance, setAllImportance] = useState(null);
  const [classBalance, setClassBalance] = useState(null);
  const [dataQuality, setDataQuality] = useState(null);
  const [availability, setAvailability] = useState(null);
  const [allMetrics, setAllMetrics] = useState(null);

  useEffect(() => {
    fetch(`${api}/api/scores/definitions`).then(r => r.json()).then(setDefinitions);
    fetch(`${api}/api/scores/models/all/importance`).then(r => r.json()).then(setAllImportance);
    fetch(`${api}/api/scores/data-quality-summary`).then(r => r.json()).then(setDataQuality);
    fetch(`${api}/api/scores/models/all/metrics`).then(r => r.json()).then(setAllMetrics);
  }, [api]);

  useEffect(() => {
    setLoading(true);
    Promise.all([
      fetch(`${api}/api/scores/models/${modelName}/importance`).then(r => r.json()),
      fetch(`${api}/api/scores/models/${modelName}/metrics`).then(r => r.json()),
      fetch(`${api}/api/scores/models/${modelName}/scores?limit=25`).then(r => r.json()),
      fetch(`${api}/api/scores/models/${modelName}/class-balance`).then(r => r.json()),
      fetch(`${api}/api/scores/models/${modelName}/feature-availability`).then(r => r.json()),
    ]).then(([imp, met, sc, cb, av]) => {
      setImportance(imp);
      setMetrics(met);
      setScores(sc);
      setClassBalance(cb);
      setAvailability(av);
      setLoading(false);
    });
  }, [api, modelName]);

  const models = [
    { key: "mql_sal", label: "MQL \u2192 SAL" },
    { key: "sal_sql", label: "SAL \u2192 SQL" },
    { key: "sql_paid", label: "SQL \u2192 Paid" },
  ];

  const tooltipStyle = { background: "#fff", border: "1px solid #E2E8F0", borderRadius: 6, fontFamily: "'Inter', sans-serif", fontSize: 12, boxShadow: "0 4px 12px rgba(0,0,0,0.08)" };

  return (
    <div data-testid="explainability-panel">
      <div className="section-header">
        <div className="panel-subtitle">Model Explainability</div>
        <div className="panel-title" style={{ color: "var(--navy)" }}>Feature Signal, Model Readiness & Data Quality</div>
      </div>

      {/* === 3-MODEL PERFORMANCE COMPARISON === */}
      {allMetrics && Array.isArray(allMetrics) && allMetrics.length === 3 && (
        <div className="panel" style={{ marginBottom: 22 }} data-testid="model-comparison-panel">
          <div className="panel-subtitle">3-Model Performance Comparison</div>

          {/* Grouped Bar Chart */}
          <div className="grid-2" style={{ marginBottom: 16 }}>
            <div>
              <div style={{ fontFamily: "'JetBrains Mono', monospace", fontSize: 10, color: "var(--text-muted)", marginBottom: 8, letterSpacing: "0.1em" }}>
                KEY METRICS (HOLDOUT SET)
              </div>
              <ResponsiveContainer width="100%" height={260}>
                <BarChart data={allMetrics} barGap={4}>
                  <XAxis dataKey="model" tick={{ fontSize: 11, fontFamily: "'JetBrains Mono', monospace" }} />
                  <YAxis domain={[0, 1]} tick={{ fontSize: 10, fontFamily: "'JetBrains Mono', monospace" }} />
                  <Tooltip contentStyle={tooltipStyle} />
                  <Legend wrapperStyle={{ fontSize: 11 }} />
                  <Bar dataKey="holdout_auc" fill="#065A82" name="AUC" radius={[3,3,0,0]} />
                  <Bar dataKey="holdout_ap" fill="#D97706" name="Avg Precision" radius={[3,3,0,0]} />
                  <Bar dataKey="holdout_f1" fill="#0F766E" name="F1 Score" radius={[3,3,0,0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>

            <div>
              <div style={{ fontFamily: "'JetBrains Mono', monospace", fontSize: 10, color: "var(--text-muted)", marginBottom: 8, letterSpacing: "0.1em" }}>
                CROSS-VALIDATION (5-FOLD)
              </div>
              <ResponsiveContainer width="100%" height={260}>
                <BarChart data={allMetrics} barGap={4}>
                  <XAxis dataKey="model" tick={{ fontSize: 11, fontFamily: "'JetBrains Mono', monospace" }} />
                  <YAxis domain={[0, 1]} tick={{ fontSize: 10, fontFamily: "'JetBrains Mono', monospace" }} />
                  <Tooltip contentStyle={tooltipStyle} />
                  <Legend wrapperStyle={{ fontSize: 11 }} />
                  <Bar dataKey="cv_auc_mean" fill="#065A82" name="CV AUC" radius={[3,3,0,0]} />
                  <Bar dataKey="cv_ap_mean" fill="#D97706" name="CV AP" radius={[3,3,0,0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>

          {/* Comparison Table */}
          <table className="data-table">
            <thead>
              <tr>
                <th>Metric</th>
                {allMetrics.map(m => <th key={m.model_key} className="num">{m.model}</th>)}
              </tr>
            </thead>
            <tbody>
              {[
                { label: "Training Rows", key: "rows_train" },
                { label: "Holdout Rows", key: "rows_holdout" },
                { label: "Positive Rate", key: "positive_rate", fmt: v => `${(v * 100).toFixed(1)}%` },
                { label: "Holdout AUC", key: "holdout_auc", fmt: v => v.toFixed(4) },
                { label: "Holdout AP", key: "holdout_ap", fmt: v => v.toFixed(4) },
                { label: "Holdout F1", key: "holdout_f1", fmt: v => v.toFixed(4) },
                { label: "Holdout Brier", key: "holdout_brier", fmt: v => v.toFixed(4) },
                { label: "Holdout Accuracy", key: "holdout_accuracy", fmt: v => `${(v * 100).toFixed(1)}%` },
                { label: "CV AUC (5-fold)", key: "cv_auc_mean", fmt: (v, row) => `${v.toFixed(4)} \u00b1 ${row.cv_auc_std.toFixed(4)}` },
                { label: "CV AP (5-fold)", key: "cv_ap_mean", fmt: v => v.toFixed(4) },
              ].map(({ label, key, fmt }) => (
                <tr key={key}>
                  <td style={{ fontWeight: 600 }}>{label}</td>
                  {allMetrics.map(m => {
                    const val = m[key];
                    const best = Math.max(...allMetrics.map(x => x[key]));
                    const isBest = val === best && key !== "holdout_brier" && key !== "rows_train" && key !== "rows_holdout" && key !== "positive_rate";
                    return (
                      <td key={m.model_key} className="num" style={isBest ? { color: "var(--teal)", fontWeight: 700 } : {}}>
                        {fmt ? fmt(val, m) : val}
                      </td>
                    );
                  })}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {/* Model Selector */}
      <div style={{ display: "flex", gap: 8, marginBottom: 20, flexWrap: "wrap", alignItems: "center" }}>
        {models.map(m => (
          <button key={m.key} className={`btn ${modelName === m.key ? "btn-primary" : ""}`}
            data-testid={`btn-model-${m.key}`} onClick={() => setModelName(m.key)}>
            {m.label}
          </button>
        ))}
        <div style={{ marginLeft: "auto", display: "flex", gap: 8 }}>
          <a href={`${api}/api/reports/model-card/${modelName}`} target="_blank" rel="noreferrer" className="btn btn-sm" data-testid="btn-model-card">Model Card</a>
          <a href={`${api}/api/reports/data-quality`} target="_blank" rel="noreferrer" className="btn btn-sm" data-testid="btn-data-quality">Data Quality Report</a>
        </div>
      </div>

      {loading ? (
        <div className="loading">Computing SHAP values...</div>
      ) : (
        <>
          <div className="grid-2">
            {/* Feature Importance */}
            <div className="panel" data-testid="feature-importance-chart">
              <div className="panel-subtitle">Global Feature Importance (Mean |SHAP|)</div>
              {Array.isArray(importance) && importance.length > 0 && (
                <ResponsiveContainer width="100%" height={310}>
                  <BarChart data={[...importance].reverse()} layout="vertical" margin={{ left: 130 }}>
                    <XAxis type="number" tick={{ fontSize: 11, fontFamily: "'JetBrains Mono', monospace" }} />
                    <YAxis type="category" dataKey="feature" tick={{ fontSize: 10, fontFamily: "'JetBrains Mono', monospace" }} width={130} />
                    <Tooltip contentStyle={tooltipStyle} />
                    <Bar dataKey="importance" fill="#065A82" radius={[0,4,4,0]} />
                  </BarChart>
                </ResponsiveContainer>
              )}
            </div>

            {/* Model Metrics */}
            <div className="panel" data-testid="model-metrics-panel">
              <div className="panel-subtitle">Model Performance</div>
              {metrics && (
                <div>
                  <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 8 }}>
                    {Object.entries(metrics).filter(([k]) => typeof metrics[k] === "number").map(([k, v]) => (
                      <div key={k} className="metric-card" style={{ padding: 12 }}>
                        <div className="metric-label">{k.replace(/_/g, " ")}</div>
                        <div style={{ fontFamily: "'JetBrains Mono', monospace", fontSize: 17, fontWeight: 700, color: "var(--navy)" }}>
                          {typeof v === "number" ? v.toFixed(4) : String(v)}
                        </div>
                      </div>
                    ))}
                  </div>
                  {metrics.classification_report && (
                    <div style={{ marginTop: 12 }}>
                      <div className="panel-subtitle">Classification Report</div>
                      <pre style={{ fontFamily: "'JetBrains Mono', monospace", fontSize: 11, background: "var(--bg)", padding: 12, overflowX: "auto", border: "1px solid var(--border)", borderRadius: 6 }}>
                        {metrics.classification_report}
                      </pre>
                    </div>
                  )}
                </div>
              )}
            </div>
          </div>

          {/* Class Balance + Feature Availability (Model Readiness) */}
          <div className="grid-2" style={{ marginTop: 4 }}>
            {classBalance && classBalance.total > 0 && (
              <div className="panel" data-testid="class-balance-chart">
                <div className="panel-subtitle">Class Balance</div>
                <div style={{ display: "flex", alignItems: "center", gap: 20 }}>
                  <ResponsiveContainer width="50%" height={180}>
                    <PieChart>
                      <Pie data={[{ name: "Positive", value: classBalance.positive }, { name: "Negative", value: classBalance.negative }]}
                        cx="50%" cy="50%" outerRadius={65} innerRadius={30} dataKey="value"
                        label={({ name, percent }) => `${name} ${(percent * 100).toFixed(0)}%`} labelLine={false}>
                        <Cell fill="#0F766E" />
                        <Cell fill="#E2E8F0" />
                      </Pie>
                    </PieChart>
                  </ResponsiveContainer>
                  <div>
                    <div style={{ marginBottom: 10 }}>
                      <div className="metric-label">Positive (Converted)</div>
                      <div style={{ fontFamily: "'JetBrains Mono', monospace", fontWeight: 700, fontSize: 20, color: "#0F766E" }}>{classBalance.positive}</div>
                    </div>
                    <div style={{ marginBottom: 10 }}>
                      <div className="metric-label">Negative</div>
                      <div style={{ fontFamily: "'JetBrains Mono', monospace", fontWeight: 700, fontSize: 20 }}>{classBalance.negative}</div>
                    </div>
                    <div>
                      <div className="metric-label">Positive Rate</div>
                      <div style={{ fontFamily: "'JetBrains Mono', monospace", fontWeight: 700, fontSize: 20, color: "var(--ocean)" }}>{(classBalance.positive_rate * 100).toFixed(1)}%</div>
                    </div>
                  </div>
                </div>
              </div>
            )}

            {/* Feature Availability */}
            {Array.isArray(availability) && availability.length > 0 && (
              <div className="panel" data-testid="feature-availability-chart">
                <div className="panel-subtitle">Feature Availability</div>
                <ResponsiveContainer width="100%" height={180}>
                  <BarChart data={availability} layout="vertical" margin={{ left: 130 }}>
                    <XAxis type="number" domain={[0, 100]} tick={{ fontSize: 10, fontFamily: "'JetBrains Mono', monospace" }} />
                    <YAxis type="category" dataKey="feature" tick={{ fontSize: 9, fontFamily: "'JetBrains Mono', monospace" }} width={130} />
                    <Tooltip contentStyle={tooltipStyle} formatter={(v) => `${v}%`} />
                    <Bar dataKey="availability" fill="#D97706" radius={[0,3,3,0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            )}
          </div>

          {/* Data Quality */}
          {dataQuality && Array.isArray(dataQuality) && (
            <div className="panel" style={{ marginTop: 4 }} data-testid="data-quality-summary">
              <div className="panel-subtitle">Data Quality (Completeness)</div>
              <ResponsiveContainer width="100%" height={220}>
                <BarChart data={dataQuality} layout="vertical" margin={{ left: 120 }}>
                  <XAxis type="number" domain={[0, 100]} tick={{ fontSize: 10, fontFamily: "'JetBrains Mono', monospace" }} />
                  <YAxis type="category" dataKey="dataset" tick={{ fontSize: 9, fontFamily: "'JetBrains Mono', monospace" }} width={120} />
                  <Tooltip contentStyle={tooltipStyle} formatter={(v) => `${v}%`} />
                  <Bar dataKey="completeness" fill="#065A82" radius={[0,3,3,0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </>
      )}

      {/* All 3 Models Feature Signal Comparison */}
      {allImportance && !allImportance.error && (
        <div className="panel" style={{ marginTop: 4 }} data-testid="all-models-importance">
          <div className="panel-subtitle">Feature Signal Across All 3 Models</div>
          <div style={{ display: "grid", gridTemplateColumns: "repeat(3, 1fr)", gap: 20 }}>
            {Object.entries(allImportance).map(([model, features]) => (
              <div key={model}>
                <div style={{ fontFamily: "'JetBrains Mono', monospace", fontSize: 11, fontWeight: 700, marginBottom: 10, color: "var(--navy)" }}>
                  {model.replace(/_/g, " ").toUpperCase()}
                </div>
                {Array.isArray(features) && features.slice(0, 7).map((f, i) => (
                  <div key={f.feature} style={{ display: "flex", alignItems: "center", gap: 6, marginBottom: 5 }}>
                    <span style={{ fontFamily: "'JetBrains Mono', monospace", fontSize: 9, width: 110, textAlign: "right", color: "var(--text-secondary)" }}>{f.feature}</span>
                    <div style={{ flex: 1, height: 12, background: "var(--bg)", borderRadius: 3, overflow: "hidden" }}>
                      <div style={{ height: "100%", width: `${Math.min(f.importance * 30, 100)}%`, background: i === 0 ? "#D97706" : "#065A82", borderRadius: 3 }} />
                    </div>
                    <span style={{ fontFamily: "'JetBrains Mono', monospace", fontSize: 10, width: 40, fontWeight: 600, color: "var(--ocean)" }}>{f.importance.toFixed(2)}</span>
                  </div>
                ))}
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Lead Scores Table */}
      <div className="panel" style={{ marginTop: 4 }} data-testid="batch-scores-panel">
        <div className="panel-subtitle">Lead Scores &mdash; {models.find(m => m.key === modelName)?.label}</div>
        <table className="data-table">
          <thead><tr><th>Lead ID</th><th className="num">Score</th><th>Band</th><th>Recommended Action</th></tr></thead>
          <tbody>
            {Array.isArray(scores) && scores.map(s => (
              <tr key={s.lead_id} data-testid={`score-row-${s.lead_id}`}>
                <td style={{ fontFamily: "'JetBrains Mono', monospace", fontSize: 11 }}>{s.lead_id}</td>
                <td className="num">
                  <div style={{ display: "flex", alignItems: "center", gap: 8, justifyContent: "flex-end" }}>
                    <div className="score-bar-bg"><div className="score-bar-fill" style={{ width: `${s.score * 100}%` }} /></div>
                    <span style={{ fontFamily: "'JetBrains Mono', monospace", fontSize: 12 }}>{(s.score * 100).toFixed(1)}%</span>
                  </div>
                </td>
                <td><span className={`badge badge-${s.band}`}>{s.band}</span></td>
                <td><span className="action-pill">{s.action}</span></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {/* Score Definitions */}
      <div className="panel" style={{ marginTop: 4 }} data-testid="score-definitions-panel">
        <div className="panel-subtitle">Score Definitions</div>
        <table className="data-table">
          <thead><tr><th>Score</th><th>Type</th><th>Formula</th><th>Actor</th><th>Business Value</th></tr></thead>
          <tbody>
            {definitions.map(d => (
              <tr key={d.name} data-testid={`def-row-${d.name}`}>
                <td style={{ fontFamily: "'JetBrains Mono', monospace", fontSize: 11, fontWeight: 600 }}>{d.name}</td>
                <td><span className="badge badge-mid">{d.type}</span></td>
                <td style={{ fontFamily: "'JetBrains Mono', monospace", fontSize: 10, maxWidth: 280 }}>{d.formula}</td>
                <td>{d.actor}</td>
                <td style={{ fontSize: 12, maxWidth: 220 }}>{d.business_value}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
