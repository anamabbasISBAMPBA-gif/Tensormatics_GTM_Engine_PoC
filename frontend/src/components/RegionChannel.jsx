import { useState, useEffect } from "react";
import {
  BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, Legend,
} from "recharts";

export default function RegionChannel({ api }) {
  const [regions, setRegions] = useState([]);
  const [channels, setChannels] = useState([]);

  useEffect(() => {
    fetch(`${api}/api/funnel/by-region`).then(r => r.json()).then(setRegions);
    fetch(`${api}/api/funnel/by-channel`).then(r => r.json()).then(setChannels);
  }, [api]);

  if (!regions.length) return <div className="loading" data-testid="region-loading">Loading region data...</div>;

  return (
    <div data-testid="region-channel-panel">
      <div className="section-header">
        <div className="panel-subtitle">Performance Analysis</div>
        <div className="panel-title" style={{ color: "var(--navy)" }}>Channel & Region</div>
      </div>

      <div className="grid-2">
        {/* Region Chart */}
        <div className="panel" data-testid="region-chart">
          <div className="panel-subtitle">Region Performance</div>
          <ResponsiveContainer width="100%" height={280}>
            <BarChart data={regions} barGap={2}>
              <XAxis dataKey="region" tick={{ fontSize: 12, fontFamily: "'JetBrains Mono', monospace" }} />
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

        {/* Channel Chart */}
        <div className="panel" data-testid="channel-chart">
          <div className="panel-subtitle">Channel Performance</div>
          <ResponsiveContainer width="100%" height={280}>
            <BarChart data={channels.slice(0, 8)} barGap={2}>
              <XAxis dataKey="channel" tick={{ fontSize: 9, fontFamily: "'JetBrains Mono', monospace" }} angle={-20} textAnchor="end" height={60} />
              <YAxis tick={{ fontSize: 11, fontFamily: "'JetBrains Mono', monospace" }} />
              <Tooltip contentStyle={{ background: "#fff", border: "1px solid #E2E8F0", borderRadius: 6, fontFamily: "'Inter', sans-serif", fontSize: 12, boxShadow: "0 4px 12px rgba(0,0,0,0.08)" }} />
              <Legend wrapperStyle={{ fontSize: 11, fontFamily: "'Inter', sans-serif" }} />
              <Bar dataKey="mql" fill="#065A82" name="MQL" radius={[3,3,0,0]} />
              <Bar dataKey="qualified_sql" fill="#0F766E" name="SQL" radius={[3,3,0,0]} />
              <Bar dataKey="first_paid" fill="#D97706" name="Won" radius={[3,3,0,0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>

      {/* Region Table */}
      <div className="panel" data-testid="region-table">
        <div className="panel-subtitle">Region Detail</div>
        <table className="data-table">
          <thead>
            <tr>
              <th>Region</th><th className="num">MQL</th><th className="num">SAL</th>
              <th className="num">SQL</th><th className="num">Won</th>
              <th className="num">MQL&rarr;SQL</th><th className="num">MQL&rarr;Won</th>
            </tr>
          </thead>
          <tbody>
            {regions.map(r => (
              <tr key={r.region}>
                <td><span className="badge badge-mid">{r.region}</span></td>
                <td className="num">{r.mql}</td>
                <td className="num">{r.sal_accepted}</td>
                <td className="num">{r.qualified_sql}</td>
                <td className="num">{r.first_paid}</td>
                <td className="num" style={{ fontWeight: 700 }}>{(r.mql_to_sql * 100).toFixed(1)}%</td>
                <td className="num" style={{ fontWeight: 700 }}>{(r.mql_to_won * 100).toFixed(1)}%</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {/* Channel Table */}
      <div className="panel" data-testid="channel-table">
        <div className="panel-subtitle">Channel Detail</div>
        <table className="data-table">
          <thead>
            <tr>
              <th>Channel</th><th className="num">MQL</th><th className="num">SAL</th>
              <th className="num">SQL</th><th className="num">Won</th>
              <th className="num">MQL&rarr;SQL</th><th className="num">MQL&rarr;Won</th>
            </tr>
          </thead>
          <tbody>
            {channels.map(c => (
              <tr key={c.channel}>
                <td style={{ fontWeight: 500 }}>{c.channel}</td>
                <td className="num">{c.mql}</td>
                <td className="num">{c.sal_accepted}</td>
                <td className="num">{c.qualified_sql}</td>
                <td className="num">{c.first_paid}</td>
                <td className="num" style={{ fontWeight: 700 }}>{(c.mql_to_sql * 100).toFixed(1)}%</td>
                <td className="num" style={{ fontWeight: 700 }}>{(c.mql_to_won * 100).toFixed(1)}%</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
