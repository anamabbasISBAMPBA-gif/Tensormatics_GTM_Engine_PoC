import { useState, useEffect } from "react";
import {
  BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer,
  PieChart, Pie, Cell, LineChart, Line, Legend,
} from "recharts";

export default function LeadScoring({ api }) {
  const [leads, setLeads] = useState([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState("");
  const [regionFilter, setRegionFilter] = useState("");
  const [selectedLead, setSelectedLead] = useState(null);
  const [detail, setDetail] = useState(null);
  const [distribution, setDistribution] = useState(null);
  const [calibration, setCalibration] = useState(null);
  const [sdrQueue, setSdrQueue] = useState(null);
  const [aeQueue, setAeQueue] = useState(null);
  const limit = 30;

  useEffect(() => {
    let url = `${api}/api/leads?page=${page}&limit=${limit}`;
    if (regionFilter) url += `&region=${regionFilter}`;
    if (search) url += `&search=${search}`;
    fetch(url).then(r => r.json()).then(d => { setLeads(d.leads); setTotal(d.total); });
  }, [api, page, regionFilter, search]);

  useEffect(() => {
    fetch(`${api}/api/scores/models/mql_sal/distribution`).then(r => r.json()).then(setDistribution);
    fetch(`${api}/api/scores/models/mql_sal/calibration`).then(r => r.json()).then(setCalibration);
    fetch(`${api}/api/scores/queues/sdr`).then(r => r.json()).then(setSdrQueue);
    fetch(`${api}/api/scores/queues/ae`).then(r => r.json()).then(setAeQueue);
  }, [api]);

  const loadDetail = (leadId) => {
    if (selectedLead === leadId) { setSelectedLead(null); setDetail(null); return; }
    setSelectedLead(leadId);
    fetch(`${api}/api/leads/${leadId}`).then(r => r.json()).then(setDetail);
  };

  const totalPages = Math.ceil(total / limit);
  const tooltipStyle = { background: "#fff", border: "1px solid #E2E8F0", borderRadius: 6, fontFamily: "'Inter', sans-serif", fontSize: 12, boxShadow: "0 4px 12px rgba(0,0,0,0.08)" };

  return (
    <div data-testid="lead-scoring-panel">
      <div className="section-header">
        <div className="panel-subtitle">Live Propensity Scoring</div>
        <div className="panel-title" style={{ color: "var(--navy)" }}>Lead Intelligence & Prioritization</div>
      </div>

      {/* Score Distribution & Band Breakdown */}
      {distribution && (
        <div className="grid-2" style={{ marginBottom: 22 }}>
          <div className="panel" data-testid="score-distribution-chart">
            <div className="panel-subtitle">Score Distribution (MQL&rarr;SAL)</div>
            {distribution.histogram && distribution.histogram.length > 0 && (
              <ResponsiveContainer width="100%" height={240}>
                <BarChart data={distribution.histogram}>
                  <XAxis dataKey="bin" tick={{ fontSize: 9, fontFamily: "'JetBrains Mono', monospace" }} angle={-30} textAnchor="end" height={50} />
                  <YAxis tick={{ fontSize: 11, fontFamily: "'JetBrains Mono', monospace" }} />
                  <Tooltip contentStyle={tooltipStyle} />
                  <Bar dataKey="count" fill="#065A82" radius={[3,3,0,0]} />
                </BarChart>
              </ResponsiveContainer>
            )}
          </div>

          <div className="panel" data-testid="band-breakdown-chart">
            <div className="panel-subtitle">Band Breakdown</div>
            {distribution.bands && (
              <div style={{ display: "flex", alignItems: "center", gap: 20 }}>
                <ResponsiveContainer width="55%" height={210}>
                  <PieChart>
                    <Pie
                      data={[
                        { name: "HIGH", value: distribution.bands.high || 0 },
                        { name: "MID", value: distribution.bands.mid || 0 },
                        { name: "LOW", value: distribution.bands.low || 0 },
                      ]}
                      cx="50%" cy="50%" outerRadius={75} innerRadius={35} dataKey="value"
                      label={({ name, percent }) => `${name} ${(percent * 100).toFixed(0)}%`}
                      labelLine={false}
                    >
                      <Cell fill="#0F766E" />
                      <Cell fill="#065A82" />
                      <Cell fill="#E2E8F0" />
                    </Pie>
                  </PieChart>
                </ResponsiveContainer>
                <div>
                  <div className="metric-card" style={{ padding: 10, marginBottom: 8 }}>
                    <div className="metric-label">Total Scored</div>
                    <div style={{ fontFamily: "'JetBrains Mono', monospace", fontWeight: 700, fontSize: 22, color: "var(--navy)" }}>{distribution.total}</div>
                  </div>
                  {Object.entries(distribution.bands).map(([band, count]) => (
                    <div key={band} style={{ display: "flex", alignItems: "center", gap: 8, marginBottom: 6 }}>
                      <span className={`badge badge-${band}`}>{band}</span>
                      <span style={{ fontFamily: "'JetBrains Mono', monospace", fontSize: 14, fontWeight: 700 }}>{count}</span>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        </div>
      )}

      {/* Calibration Chart */}
      {calibration && calibration.bins && calibration.bins.length > 0 && (
        <div className="panel" data-testid="calibration-chart" style={{ marginBottom: 22 }}>
          <div className="panel-subtitle">Model Calibration (Predicted vs Actual)</div>
          <ResponsiveContainer width="100%" height={240}>
            <LineChart data={calibration.bins}>
              <XAxis dataKey="predicted_mean" tick={{ fontSize: 11, fontFamily: "'JetBrains Mono', monospace" }} label={{ value: "Predicted", position: "insideBottom", offset: -5, fontSize: 11 }} />
              <YAxis tick={{ fontSize: 11, fontFamily: "'JetBrains Mono', monospace" }} label={{ value: "Actual", angle: -90, position: "insideLeft", fontSize: 11 }} />
              <Tooltip contentStyle={tooltipStyle} />
              <Legend wrapperStyle={{ fontSize: 11 }} />
              <Line type="monotone" dataKey="actual_rate" stroke="#065A82" strokeWidth={2.5} dot={{ r: 5, fill: "#065A82" }} name="Actual Rate" />
              <Line type="monotone" dataKey="predicted_mean" stroke="#D97706" strokeWidth={1.5} strokeDasharray="6 4" dot={false} name="Perfect Calibration" />
            </LineChart>
          </ResponsiveContainer>
        </div>
      )}

      {/* SDR Priority Queue & AE Deal Focus */}
      <div className="grid-2" style={{ marginBottom: 22 }}>
        {sdrQueue && sdrQueue.queue && sdrQueue.queue.length > 0 && (
          <div className="panel" data-testid="sdr-priority-queue">
            <div className="panel-subtitle">SDR Priority Queue</div>
            <div className="panel-title" style={{ fontSize: 14 }}>Top {sdrQueue.queue.length} of {sdrQueue.total_high} high-band leads</div>
            <table className="data-table">
              <thead>
                <tr>
                  <th>Lead ID</th><th>Region</th><th>Origin</th><th className="num">Score</th><th>Action</th>
                </tr>
              </thead>
              <tbody>
                {sdrQueue.queue.map(s => (
                  <tr key={s.lead_id}>
                    <td style={{ fontFamily: "'JetBrains Mono', monospace", fontSize: 11 }}>{s.lead_id}</td>
                    <td><span className="badge badge-mid">{s.region || "\u2014"}</span></td>
                    <td style={{ fontSize: 12 }}>{s.origin || "\u2014"}</td>
                    <td className="num">{(s.score * 100).toFixed(1)}%</td>
                    <td><span className="action-pill">{s.action}</span></td>
                  </tr>
                ))}
              </tbody>
            </table>
            <p className="queue-note">Top {sdrQueue.queue.length} of {sdrQueue.total_high} leads currently in the high band.</p>
          </div>
        )}

        {aeQueue && aeQueue.queue && aeQueue.queue.length > 0 && (
          <div className="panel" data-testid="ae-deal-focus">
            <div className="panel-subtitle">AE Deal Focus</div>
            <div className="panel-title" style={{ fontSize: 14 }}>Top {aeQueue.queue.length} of {aeQueue.total_high} high-band deals</div>
            <table className="data-table">
              <thead>
                <tr>
                  <th>Lead ID</th><th>Region</th><th>Origin</th><th className="num">Score</th><th>Action</th>
                </tr>
              </thead>
              <tbody>
                {aeQueue.queue.map(s => (
                  <tr key={s.lead_id}>
                    <td style={{ fontFamily: "'JetBrains Mono', monospace", fontSize: 11 }}>{s.lead_id}</td>
                    <td><span className="badge badge-mid">{s.region || "\u2014"}</span></td>
                    <td style={{ fontSize: 12 }}>{s.origin || "\u2014"}</td>
                    <td className="num">{(s.score * 100).toFixed(1)}%</td>
                    <td><span className="action-pill violet">{s.action}</span></td>
                  </tr>
                ))}
              </tbody>
            </table>
            <p className="queue-note">Top {aeQueue.queue.length} of {aeQueue.total_high} leads currently in the high band.</p>
          </div>
        )}
      </div>

      {/* Search & Filter */}
      <div className="panel" style={{ display: "flex", gap: 12, alignItems: "center", flexWrap: "wrap" }}>
        <input
          className="text-area"
          data-testid="lead-search-input"
          style={{ minHeight: "auto", flex: 1, minWidth: 200, padding: "8px 12px" }}
          placeholder="Search lead ID..."
          value={search}
          onChange={e => { setSearch(e.target.value); setPage(1); }}
        />
        <select className="select-input" data-testid="region-filter" value={regionFilter}
          onChange={e => { setRegionFilter(e.target.value); setPage(1); }}>
          <option value="">All Regions</option>
          <option value="US">US</option>
          <option value="EMEA">EMEA</option>
          <option value="APAC">APAC</option>
          <option value="RoW">RoW</option>
        </select>
        <span style={{ fontFamily: "'JetBrains Mono', monospace", fontSize: 12, color: "var(--text-secondary)" }}>
          {total} leads
        </span>
      </div>

      {/* Lead Table */}
      <div className="panel" data-testid="leads-table-panel">
        <table className="data-table">
          <thead>
            <tr>
              <th>Lead ID</th><th>Region</th><th>Origin</th>
              <th>ICP Tier</th><th>Seniority</th><th>Outcome</th><th className="num">Stages</th>
            </tr>
          </thead>
          <tbody>
            {leads.map(l => (
              <tr key={l.lead_id} data-testid={`lead-row-${l.lead_id}`} onClick={() => loadDetail(l.lead_id)} style={{ cursor: "pointer" }}>
                <td style={{ fontFamily: "'JetBrains Mono', monospace", fontSize: 11 }}>{l.lead_id}</td>
                <td><span className="badge badge-mid">{l.region}</span></td>
                <td>{l.lead_origin}</td>
                <td>{l.icp_tier || "\u2014"}</td>
                <td>{l.seniority}</td>
                <td>
                  <span className={`badge ${l.reached_first_paid ? "badge-high" : l.reached_sql ? "badge-mid" : "badge-low"}`}>
                    {l.reached_first_paid ? "WON" : l.reached_sql ? "SQL" : l.reached_sal ? "SAL" : "MQL"}
                  </span>
                </td>
                <td className="num">{[l.reached_sal, l.reached_sql, l.reached_first_paid].filter(Boolean).length + 1}</td>
              </tr>
            ))}
          </tbody>
        </table>

        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginTop: 14 }}>
          <button className="btn btn-sm" data-testid="prev-page-btn" disabled={page <= 1} onClick={() => setPage(p => p - 1)}>Prev</button>
          <span style={{ fontFamily: "'JetBrains Mono', monospace", fontSize: 12 }}>Page {page} / {totalPages}</span>
          <button className="btn btn-sm" data-testid="next-page-btn" disabled={page >= totalPages} onClick={() => setPage(p => p + 1)}>Next</button>
        </div>
      </div>

      {/* Lead Detail */}
      {selectedLead && detail && (
        <div className="panel" data-testid="lead-detail-panel" style={{ borderLeft: "4px solid var(--ocean)" }}>
          <div className="panel-subtitle">Lead Detail</div>
          <div className="panel-title">{selectedLead}</div>

          {detail.account && (
            <div style={{ marginBottom: 16 }}>
              <div className="panel-subtitle" style={{ marginTop: 8 }}>Account</div>
              <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(180px, 1fr))", gap: 8 }}>
                {["company_name", "industry", "icp_tier", "employee_band", "hq_country"].map(k => (
                  <div key={k} className="metric-card" style={{ padding: 10 }}>
                    <div className="metric-label">{k.replace(/_/g, " ")}</div>
                    <div style={{ fontFamily: "'JetBrains Mono', monospace", fontSize: 13, fontWeight: 600 }}>{detail.account[k] || "\u2014"}</div>
                  </div>
                ))}
              </div>
            </div>
          )}

          {Object.keys(detail.propensity_scores || {}).length > 0 && (
            <div>
              <div className="panel-subtitle" style={{ marginTop: 8 }}>Propensity Scores</div>
              <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(240px, 1fr))", gap: 12 }}>
                {Object.entries(detail.propensity_scores).map(([model, s]) => (
                  <div key={model} className="metric-card">
                    <div className="metric-label">{model.replace(/_/g, " ")}</div>
                    <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
                      <div className="metric-value" style={{ fontSize: 22 }}>{(s.score * 100).toFixed(1)}%</div>
                      <span className={`badge badge-${s.band}`}>{s.band}</span>
                    </div>
                    <div className="metric-sub">{s.action}</div>
                    {s.top_drivers && s.top_drivers.length > 0 && (
                      <div style={{ marginTop: 8 }}>
                        <div style={{ fontSize: 10, fontFamily: "'JetBrains Mono', monospace", color: "var(--text-muted)", marginBottom: 4 }}>SHAP Drivers</div>
                        {s.top_drivers.slice(0, 3).map((d, i) => (
                          <div key={i} className="shap-bar-wrap">
                            <span className="shap-feature" style={{ width: 120, fontSize: 10 }}>{d.feature}</span>
                            <div className="shap-bar-container" style={{ height: 10 }}>
                              <div className={`shap-bar ${d.contribution >= 0 ? "positive" : "negative"}`}
                                style={{ width: `${Math.min(Math.abs(d.contribution) * 40, 100)}%`, left: d.contribution >= 0 ? "50%" : `${50 - Math.min(Math.abs(d.contribution) * 40, 50)}%` }} />
                            </div>
                            <span className="shap-value" style={{ width: 50, fontSize: 10 }}>{d.contribution > 0 ? "+" : ""}{d.contribution.toFixed(3)}</span>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
