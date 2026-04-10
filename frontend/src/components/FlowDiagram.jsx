export default function FlowDiagram() {
  const nodes = [
    { id: "ingest", label: "Data Ingestion", desc: "CSV files \u2192 MongoDB seeder", x: 80, y: 40, color: "#21295C" },
    { id: "features", label: "Feature Engineering", desc: "13 f_ columns per lead", x: 350, y: 40, color: "#065A82" },
    { id: "propensity", label: "Propensity Models (3x)", desc: "LightGBM + SHAP", x: 640, y: 40, color: "#0F766E" },

    { id: "sdr_triage", label: "SDR Triage Agent", desc: "Score \u2192 Route by band", x: 80, y: 180, color: "#D97706" },
    { id: "pre_disc", label: "Pre-Discovery Brief", desc: "GPT-4o account brief", x: 350, y: 180, color: "#D97706" },
    { id: "post_disc", label: "Post-Discovery Log", desc: "GPT-4o-mini extraction", x: 640, y: 180, color: "#D97706" },

    { id: "stalled", label: "Stalled Deal Scanner", desc: "SLA-based risk scoring", x: 80, y: 320, color: "#DC2626" },
    { id: "outbound", label: "Outbound Signal Agent", desc: "Apollo signal targeting", x: 350, y: 320, color: "#7C3AED" },
    { id: "cron", label: "Cron Scheduler", desc: "6h stalled / 12h outbound", x: 640, y: 320, color: "#21295C" },
  ];

  const edges = [
    { from: "ingest", to: "features" },
    { from: "features", to: "propensity" },
    { from: "propensity", to: "sdr_triage" },
    { from: "sdr_triage", to: "pre_disc" },
    { from: "pre_disc", to: "post_disc" },
    { from: "propensity", to: "stalled" },
    { from: "propensity", to: "outbound" },
    { from: "cron", to: "stalled" },
    { from: "cron", to: "outbound" },
  ];

  const nodeMap = {};
  nodes.forEach(n => { nodeMap[n.id] = n; });

  return (
    <div data-testid="flow-diagram">
      <div className="section-header">
        <div className="panel-subtitle">System Design</div>
        <div className="panel-title" style={{ color: "var(--navy)" }}>Agent Architecture</div>
      </div>

      <div className="panel" style={{ overflow: "auto" }}>
        <svg width="900" height="420" viewBox="0 0 900 420" style={{ display: "block", margin: "0 auto" }}>
          <defs>
            <marker id="arrow" markerWidth="8" markerHeight="6" refX="8" refY="3" orient="auto">
              <path d="M0,0 L8,3 L0,6" fill="#94A3B8" />
            </marker>
          </defs>

          {/* Edges */}
          {edges.map((e, i) => {
            const from = nodeMap[e.from];
            const to = nodeMap[e.to];
            const x1 = from.x + 110;
            const y1 = from.y + 35;
            const x2 = to.x;
            const y2 = to.y + 35;
            return (
              <line key={i} x1={x1} y1={y1} x2={x2} y2={y2}
                stroke="#CBD5E1" strokeWidth="1.5" strokeDasharray="6,4" markerEnd="url(#arrow)" />
            );
          })}

          {/* Nodes */}
          {nodes.map(n => (
            <g key={n.id} data-testid={`flow-node-${n.id}`}>
              <rect x={n.x} y={n.y} width={220} height={70} rx={8}
                fill={n.color} fillOpacity={0.08} stroke={n.color} strokeWidth={1.5} />
              <rect x={n.x} y={n.y} width={4} height={70} rx={2} fill={n.color} />
              <text x={n.x + 16} y={n.y + 28} fontSize={13} fontWeight={700} fill={n.color} fontFamily="'Inter', sans-serif">
                {n.label}
              </text>
              <text x={n.x + 16} y={n.y + 48} fontSize={10} fill="#475569" fontFamily="'JetBrains Mono', monospace">
                {n.desc}
              </text>
            </g>
          ))}

          {/* Layer Labels */}
          <text x={15} y={65} fontSize={10} fill="#94A3B8" fontFamily="'JetBrains Mono', monospace" transform="rotate(-90, 15, 65)">DATA</text>
          <text x={15} y={205} fontSize={10} fill="#94A3B8" fontFamily="'JetBrains Mono', monospace" transform="rotate(-90, 15, 205)">INBOUND</text>
          <text x={15} y={345} fontSize={10} fill="#94A3B8" fontFamily="'JetBrains Mono', monospace" transform="rotate(-90, 15, 345)">OPS</text>
        </svg>
      </div>

      {/* Tech Stack */}
      <div className="panel">
        <div className="panel-subtitle">Technology Stack</div>
        <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(200px, 1fr))", gap: 10 }}>
          {[
            { label: "Frontend", value: "React 19 + Recharts + Tailwind CSS" },
            { label: "Backend", value: "FastAPI + Python 3.11" },
            { label: "Database", value: "MongoDB (persistent)" },
            { label: "ML Models", value: "LightGBM + SHAP (3 models)" },
            { label: "LLM", value: "GPT-4o / GPT-4o-mini via Emergent Key" },
            { label: "Scheduling", value: "AsyncIO Cron (6h/12h)" },
          ].map(s => (
            <div key={s.label} className="metric-card" style={{ padding: 12 }}>
              <div className="metric-label">{s.label}</div>
              <div style={{ fontSize: 12, fontWeight: 600, color: "var(--navy)" }}>{s.value}</div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
