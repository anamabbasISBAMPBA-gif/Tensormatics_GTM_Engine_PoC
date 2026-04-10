# Tensormatics Agentic GTM Engine

**ISB AMPBA Capstone 2026** — Predictive scoring, automated routing, and explainable AI for go-to-market.

## What Is This?

A production-grade AI system that automates the B2B go-to-market pipeline:

- **3 ML Models**: LightGBM propensity scoring (MQL→SAL, SAL→SQL, SQL→Paid) with SHAP explainability
- **5 AI Agents**: SDR triage, pre-discovery briefs (GPT-4o), post-discovery extraction (GPT-4o-mini), stalled deal scanning, outbound signal detection
- **Interactive Dashboard**: 6 tabs, 20+ charts, real-time agent execution
- **Cron Automations**: Scheduled pipeline scans every 6h/12h

## Quick Start

### Backend
```bash
cd backend
pip install -r requirements.txt
export MONGO_URL="mongodb://localhost:27017"
export DB_NAME="tensormatics_gtm"
uvicorn server:app --host 0.0.0.0 --port 8001
```

### Frontend
```bash
cd frontend
yarn install
REACT_APP_BACKEND_URL="http://localhost:8001" yarn start
```

Open http://localhost:3000

## Dashboard Tabs

| Tab | What It Shows |
|-----|--------------|
| Funnel Overview | Waterfall chart, origin breakdown, cycle times |
| Channel & Region | US/EMEA/APAC/RoW comparison, channel performance |
| Live Scoring | Score distribution, SDR queue, AE deal focus, calibration |
| Agent Activity | Control panel (run agents live), history terminal, routing stats |
| Model Insights | SHAP importance, class balance, data quality, 3-model comparison |
| Architecture | System flow diagram, tech stack |

## Documentation

- **`deliverables/Tensormatics_Project_Document.md`** — Complete project document (architecture, code walkthrough, demo script)
- **`deliverables/demo_notebook.ipynb`** — Jupyter notebook demonstrating all APIs

## Tech Stack

React 19 · FastAPI · MongoDB · LightGBM · SHAP · GPT-4o · Recharts · AsyncIO Cron

## Architecture

```
frontend/ → React SPA (6 tabs, 20+ Recharts visualizations)
    ↓ REST API
backend/  → FastAPI (30+ endpoints)
    ├── routes/    → funnel, leads, scores, agents, reports
    ├── services/  → agents (5), scoring (LightGBM+SHAP), data seeder
    ├── data/      → CSV source files + feature CSVs
    └── models_ml/ → Trained LightGBM models
    ↓
MongoDB   → leads, accounts, events, agent_runs
```
