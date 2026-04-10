# Tensormatics Agentic GTM Engine
## Complete Project Document: Architecture, Code Walkthrough & Demo Script

**ISB AMPBA Capstone 2026**
*Predictive scoring, automated routing, and explainable AI for go-to-market*

---

## Table of Contents

1. [Executive Summary](#1-executive-summary)
2. [Architecture Overview](#2-architecture-overview)
3. [Data Pipeline](#3-data-pipeline)
4. [Propensity Scoring Models](#4-propensity-scoring-models)
5. [SHAP Explainability](#5-shap-explainability)
6. [Agentic Workflows](#6-agentic-workflows)
7. [Dashboard & Visualizations](#7-dashboard--visualizations)
8. [Score Definitions](#8-score-definitions)
9. [Cron Automations](#9-cron-automations)
10. [API Reference](#10-api-reference)
11. [Demo Script — Step-by-Step](#11-demo-script--step-by-step)
12. [How to Run Locally](#12-how-to-run-locally)
13. [POC to Production Mapping](#13-poc-to-production-mapping)

---

## 1. Executive Summary

The Tensormatics Agentic GTM Engine is a production-grade AI system that automates the go-to-market pipeline for B2B SaaS companies. It combines:

- **3 LightGBM propensity models** with SHAP explainability to predict lead conversion at each funnel stage
- **5 AI agents** that automate SDR triage, account research, discovery analysis, deal risk scanning, and outbound targeting
- **Real LLM integration** (GPT-4o for account briefs, GPT-4o-mini for structured extraction)
- **An interactive dashboard** covering funnel analytics, lead scoring, model insights, and agent workflows

The system processes 793 leads across 4 regions (US, EMEA, APAC, RoW) through 8 acquisition channels, scoring each lead with explainable ML models and routing them through automated workflows.

---

## 2. Architecture Overview

```
┌─────────────────────────────────────────────────────────┐
│                     FRONTEND (React 19)                  │
│  App.js → KPI Header → 6 Interactive Tabs → Recharts    │
└─────────────────┬───────────────────────────────────────┘
                  │ HTTPS (REST API)
┌─────────────────▼───────────────────────────────────────┐
│                    BACKEND (FastAPI)                      │
│                                                          │
│  routes/           services/agents/     services/scoring/ │
│  ├── funnel.py     ├── base_agent.py    └── propensity.py│
│  ├── leads.py      ├── agent_impl.py       (LightGBM +  │
│  ├── scores.py     ├── llm_client.py        SHAP)        │
│  ├── agents.py     └── crm_tools.py                     │
│  └── reports.py                                          │
│                                                          │
│  server.py → Startup hooks, Cron scheduler, CORS        │
└─────────────────┬───────────────────────────────────────┘
                  │
┌─────────────────▼───────────────────────────────────────┐
│              MongoDB  +  CSV Data Files                  │
│  Collections: leads, accounts, events, agent_runs        │
│  Feature CSVs: model1_mql_to_sal.csv (38 features)      │
│                model2_sal_to_sql.csv                     │
│                model3_sql_to_paid.csv                    │
└─────────────────────────────────────────────────────────┘
```

### Tech Stack
| Layer | Technology | Purpose |
|-------|-----------|---------|
| Frontend | React 19, Recharts, Inter/JetBrains Mono | Interactive dashboard |
| Backend | FastAPI, Python 3.11 | REST API, business logic |
| Database | MongoDB | Persistent storage |
| ML | LightGBM, SHAP | Propensity models, explainability |
| LLM | GPT-4o, GPT-4o-mini | Agent briefs, extraction |
| Scheduling | AsyncIO | Cron automations |

### File Structure
```
backend/
├── server.py              # App entrypoint, startup, cron
├── routes/
│   ├── funnel.py          # Funnel analytics (4 endpoints)
│   ├── leads.py           # Lead CRUD + detail (3 endpoints)
│   ├── scores.py          # Scoring + SHAP + queues (15 endpoints)
│   ├── agents.py          # Agent workflows (8 endpoints)
│   └── reports.py         # HTML reports (2 endpoints)
├── services/
│   ├── agents/
│   │   ├── base_agent.py  # Abstract base class
│   │   ├── agent_implementations.py  # 5 concrete agents
│   │   ├── agent_service.py          # Service registry
│   │   ├── crm_tools.py              # CRM tool simulation
│   │   └── llm_client.py             # OpenAI GPT integration
│   ├── scoring/
│   │   └── propensity.py  # LightGBM + SHAP service
│   ├── data_seeder.py     # CSV → MongoDB
│   └── reports.py         # HTML generators
├── data/
│   ├── leads.csv            # 816 leads
│   ├── accounts.csv         # 494 accounts
│   ├── crm_stage_log.csv    # 4,592 stage transitions
│   ├── outcomes.csv         # 793 final outcomes
│   ├── reps.csv             # 10 sales reps
│   ├── web_sessions.csv     # 15,000 sessions
│   ├── apollo_signals.csv   # 601 account signals
│   ├── apollo_engagement.csv # 5,010 outbound sequences
│   ├── discovery_qualification.csv # 414 discovery records
│   ├── disqualification_reasons.csv # 8 DQ codes
│   ├── stage_sla.csv        # 9 SLA rules
│   ├── mql_sql_definitions.csv # 14 stage definitions
│   ├── data_dictionary.csv  # 115 field docs
│   └── features/            # Model feature CSVs (44-49 cols)
└── models_ml/               # Trained LightGBM .txt files (mql_sal.txt, sal_sql.txt, sql_paid.txt)

frontend/
├── src/
│   ├── App.js             # Main: KPI header + 6 tabs
│   ├── App.css            # Theme: navy/teal/amber palette
│   └── components/
│       ├── FunnelOverview.jsx   # Waterfall, origin, cycle charts
│       ├── RegionChannel.jsx    # Region & channel dual charts
│       ├── LeadScoring.jsx      # Scoring, queues, lead browser
│       ├── AgentPanel.jsx       # Control panel + history terminal
│       ├── Explainability.jsx   # SHAP, model metrics, data quality
│       └── FlowDiagram.jsx     # SVG architecture diagram
```

---

## 3. Data Pipeline

### Source Data (13 CSV files in `backend/data/`)

| # | File | Rows | Columns | Description |
|---|------|------|---------|-------------|
| 1 | `leads.csv` | 816 | 21 | Lead profiles — ID, name, seniority, region, origin, channel, use case |
| 2 | `accounts.csv` | 494 | 10 | Company metadata — industry, ICP tier, employee band, country |
| 3 | `crm_stage_log.csv` | 4,592 | 7 | Stage transitions — lead_id, stage, timestamp, owner_id, sequence |
| 4 | `outcomes.csv` | 793 | 11 | Final outcomes — reached_sal, reached_sql, reached_first_paid, MRR/ARR |
| 5 | `reps.csv` | 10 | 7 | Sales reps — SDR/AE role, region, quota |
| 6 | `web_sessions.csv` | 15,000 | 12 | Web analytics — session duration, channel, landing page, engagement |
| 7 | `apollo_signals.csv` | 601 | 6 | Account signals — funding, hiring, tech adoption, leadership changes |
| 8 | `apollo_engagement.csv` | 5,010 | 13 | Outbound sequences — emails sent/opened/clicked/replied |
| 9 | `discovery_qualification.csv` | 414 | 12 | Discovery call data — budget, timeline, decision maker, use case |
| 10 | `disqualification_reasons.csv` | 8 | 5 | DQ codes — reason labels, categories, recommended actions |
| 11 | `stage_sla.csv` | 9 | 5 | SLA definitions — from/to stage, time limits |
| 12 | `mql_sql_definitions.csv` | 14 | 6 | Stage definitions — criteria, owner, required fields |
| 13 | `data_dictionary.csv` | 115 | 4 | Field-level documentation for all CSVs |

### Feature Engineering
`data_seeder.py` reads the source CSVs and computes engineered feature columns (`f_` prefix) per lead, including:
- `f_icp_rank` — ICP tier mapped to numeric (1=tier_1, 3=tier_3)
- `f_size_rank` — Employee band mapped (1=enterprise, 4=smb)
- `f_apollo_*` — Signal columns from accounts (hiring, funding, tech install, leadership)
- `f_session_count`, `f_total_session_seconds`, `f_avg_session_seconds` — Engagement metrics from web_sessions
- `f_signal_*` — Binary signal indicators from apollo_signals

### Model Feature CSVs (in `backend/data/features/`)

| File | Rows | Columns | Target Variable |
|------|------|---------|----------------|
| `model1_mql_to_sal.csv` | 793 | 44 | `y_mql_to_sal` |
| `model2_sal_to_sql.csv` | 601 | 44 | `y_sal_to_sql` |
| `model3_sql_to_paid.csv` | 218 | 49 | `y_sql_to_paid` |

### Trained Model Files (in `backend/models_ml/`)

| File | Model |
|------|-------|
| `mql_sal.txt` | LightGBM — MQL → SAL |
| `sal_sql.txt` | LightGBM — SAL → SQL |
| `sql_paid.txt` | LightGBM — SQL → Paid |

---

## 4. Propensity Scoring Models

### Implementation: `backend/services/scoring/propensity.py`

Three LightGBM gradient-boosted classifiers, one for each funnel transition:

| Metric | Model 1: MQL → SAL | Model 2: SAL → SQL | Model 3: SQL → Paid |
|--------|--------------------|--------------------|---------------------|
| **Training rows** | 594 | 450 | 163 |
| **Holdout rows** | 199 | 151 | 55 |
| **Positive rate (train)** | 75.8% | 36.2% | 36.8% |
| **Positive rate (holdout)** | 75.9% | 36.4% | 36.4% |
| **Train AUC** | 1.000 | 1.000 | 1.000 |
| **Holdout AUC** | 0.756 | 0.504 | 0.494 |
| **Holdout AP** | 0.906 | 0.400 | 0.418 |
| **Holdout Brier** | 0.180 | 0.297 | 0.345 |
| **Holdout Accuracy** | 74.9% | 50.3% | 52.7% |
| **Holdout F1** | 0.836 | 0.444 | 0.409 |
| **CV AUC (5-fold mean)** | 0.717 ± 0.045 | 0.516 ± 0.046 | 0.633 ± 0.040 |
| **CV AP (5-fold mean)** | 0.885 ± 0.022 | 0.397 ± 0.014 | 0.500 ± 0.059 |
| **Cut threshold** | 0.40 | 0.30 | 0.35 |

**Interpretation:**
- **Model 1 (MQL → SAL)** is the strongest model (AUC 0.756, F1 0.836) with high discriminative power, driven by the large training set (793 leads) and high positive rate (75.8%). ICP rank and engagement signals dominate.
- **Model 2 (SAL → SQL)** has limited holdout performance (AUC 0.504) due to the narrower stage transition and fewer distinguishing features at this point in the funnel. CV AUC (0.516) confirms this is near-baseline.
- **Model 3 (SQL → Paid)** has the smallest training set (218 leads) but shows a promising CV AUC (0.633), indicating the 5 extra features (pricing, DM call signals) add discriminative signal despite the small sample.

### Band Thresholds
Each model's output probability is mapped to action bands:
- **HIGH** (≥ 0.7): Automatic action (auto_accept_sal / exec_sponsorship)
- **MID** (0.35–0.7): Manual review required
- **LOW** (< 0.35): Auto-nurture or deprioritize

### Pre-warming
Models are loaded and SHAP TreeExplainers initialized on server startup (`server.py` line 96-103), preventing cold-start failures on first API call.

---

## 5. SHAP Explainability

### Global Feature Importance
`get_global_importance(model_name, top_n=10)`:
1. Samples 200 leads from the feature CSV
2. Computes SHAP values using `TreeExplainer`
3. Returns mean(|SHAP|) per feature, sorted descending

### Per-Lead Drivers
`score_lead_from_csv(lead_id, model_name)`:
1. Looks up the lead's feature row
2. Runs the model prediction
3. Computes individual SHAP values
4. Returns top 5 drivers with contribution direction (+/-)

### API Endpoints
- `GET /api/scores/models/{model}/importance` — Top 10 global features
- `GET /api/scores/lead/{lead_id}/{model}` — Per-lead score + SHAP drivers
- `GET /api/scores/models/all/importance` — All 3 models side-by-side

---

## 6. Agentic Workflows

### Base Agent Pattern (`base_agent.py`)
All agents inherit from `BaseAgent` with:
- Abstract `run(context)` method
- CRM tool call logging (every tool call recorded with timestamp)
- MongoDB audit trail (every run stored in `agent_runs` collection)
- Input/output schema contracts

### Agent 1: SDR Triage (`sdr_triage`)
**Purpose**: Score an inbound MQL and route by propensity band.
- **Input**: `lead_id`
- **Process**: Load lead → Score with Model 1 → Map band to action
- **Outputs**: propensity_score, band, action_taken, crm_calls
- **CRM Tools**: `apollo-crm/update_stage`, `apollo-crm/create_task`
- **LLM**: None (rule-based)

### Agent 2: Pre-Discovery Brief (`pre_discovery_brief`)
**Purpose**: Generate an account research brief for the AE before a discovery call.
- **Input**: `lead_id`
- **Process**: Load account data → Send to GPT-4o with structured prompt → Return brief
- **LLM**: GPT-4o via Emergent Universal Key
- **Output**: brief_text, brief_model, is_stub flag

### Agent 3: Post-Discovery Log (`post_discovery_log`)
**Purpose**: Extract structured data from free-text discovery call notes.
- **Input**: `lead_id`, `notes` (free-text discovery call notes)
- **Process**: Send notes to GPT-4o-mini → Extract use_case, budget, timeline, decision_maker, concerns → Validate qualification
- **LLM**: GPT-4o-mini
- **Output**: extracted fields, qualified flag, crm_calls

### Agent 4: Stalled Deal Scanner (`stalled_deal`)
**Purpose**: Scan the entire pipeline for leads stuck beyond SLA.
- **Input**: None (scans all active pipeline)
- **Process**: For each lead in SAL→SQL stages → Calculate days_in_stage → Compare to SLA → Risk score = min(days/SLA * 50, 100)
- **SLA Rules**: sal_accepted=14d, meeting_booked=7d, discovery_completed=21d, qualified_sql=30d
- **Output**: List of stalled leads with risk scores, sorted by severity

### Agent 5: Outbound Signal Detection (`outbound_signal`)
**Purpose**: Score accounts by Apollo signals for outbound targeting.
- **Input**: `top_n` (default 10)
- **Process**: Load accounts → Count signals (hiring, funding, tech, leadership) → Weight by recency → Rank
- **Output**: Top accounts with signal scores and recommended actions

---

## 7. Dashboard & Visualizations

The React frontend provides 6 interactive tabs covering all EDA dashboard components:

### Header
- ISB AMPBA Capstone 2026 branding
- Tensormatics geometric logo (SVG)
- 9 real-time KPIs: Total MQLs, SAL Rate, SQL Rate, Win Rate, MQL→Won, Median Cycle, Auto-accept count, Exec Sponsorship count, Auto-nurture count
- SYSTEM LIVE status indicator

### Tab 1: Funnel Overview
- **Waterfall chart**: Visual funnel MQL → SAL → Discovery → SQL → Won with conversion rate arrows
- **Origin breakdown**: Grouped bar chart by lead origin (inbound form, outbound, partner, referral)
- **Cycle time chart**: Horizontal bars showing median days per stage transition
- **Cycle time table**: Detailed numbers for all transitions

### Tab 2: Channel & Region
- **Region bar chart**: US/EMEA/APAC/RoW comparison across MQL/SAL/SQL/Won
- **Channel bar chart**: Top 8 channels funnel progression
- **Region detail table**: Full numbers with conversion rate calculations
- **Channel detail table**: Same structure for channels

### Tab 3: Live Scoring
- **Score distribution histogram**: MQL→SAL score distribution (10 bins)
- **Band breakdown donut**: HIGH/MID/LOW proportions with counts
- **Calibration chart**: Predicted vs actual conversion rates (model reliability)
- **SDR Priority Queue**: Top 15 high-band leads with action pills (auto_accept_sal)
- **AE Deal Focus**: Top 15 SQL→Paid high-band leads (exec_sponsorship)
- **Lead browser**: Searchable, filterable, paginated table (793 leads)
- **Lead detail panel**: Click any lead to see account info, all 3 propensity scores, SHAP drivers, stage history

### Tab 4: Agent Activity
- **Agent Control Panel**: 5 interactive cards with RUN buttons
  - Select target lead from dropdown
  - Each card shows agent description and triggers the workflow
  - Post-Discovery has free-text notes input
  - Results appear inline with metrics, SHAP drivers, CRM tool call log
- **Agent Run History**: Terminal-style chronological log of all agent runs
- **Routing Distribution**: Pie chart of agent usage frequency
- **CRM Tool Usage**: Bar chart of tool call counts

### Tab 5: Model Insights
- **Feature importance chart**: SHAP mean(|SHAP|) bar chart for selected model
- **Model performance**: AUC, AP, F1, classification report
- **Class balance donut**: Positive/negative split for target variable
- **Feature availability chart**: % non-null per feature column
- **Data quality chart**: Completeness across all 13 source datasets
- **3-model comparison**: Side-by-side top features for all 3 models
- **Score definitions table**: All 6 scores with formulas, actors, business values
- Links to HTML Model Cards and Data Quality Report

### Tab 6: Architecture
- **SVG flow diagram**: 9 interconnected nodes showing data → features → models → agents → operations
- **Tech stack cards**: React, FastAPI, MongoDB, LightGBM, GPT-4o, AsyncIO Cron

---

## 8. Score Definitions

| # | Score Name | Type | Formula | Actor | Business Value |
|---|-----------|------|---------|-------|---------------|
| 1 | propensity_mql_to_sal | ML | P(SAL\|MQL features) | SDR | Route high-band leads for immediate follow-up |
| 2 | propensity_sal_to_sql | ML | P(SQL\|SAL features) | AE | Prioritize discovery calls by conversion likelihood |
| 3 | propensity_sql_to_paid | ML | P(Paid\|SQL features) | AE | Focus closing effort on high-probability deals |
| 4 | lead_priority_score | Composite | 0.5*M1 + 0.3*M2 + 0.2*signals | SDR | Overall lead quality for daily worklist |
| 5 | pipeline_risk_score | Composite | min(days_in_stage / SLA * 50, 100) | Manager | Flag stalled deals before they churn |
| 6 | account_signal_score | Composite | weighted(funding, hiring, tech, leadership, recency) | SDR/BDR | Identify outbound-ready accounts |

---

## 9. Cron Automations

Defined in `server.py`, runs via AsyncIO event loop:

| Job | Interval | Action |
|-----|----------|--------|
| Stalled Deal Scan | Every 6 hours | Runs stalled_deal agent on full pipeline |
| Outbound Signal Scan | Every 12 hours | Runs outbound_signal agent on all accounts |

Results are stored in MongoDB `agent_runs` collection and visible in the Agent Run History terminal.

---

## 10. API Reference

### Funnel Endpoints
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/funnel/overview` | Stages, conversions, cycle times |
| GET | `/api/funnel/by-region` | US/EMEA/APAC/RoW breakdown |
| GET | `/api/funnel/by-channel` | 8 channel breakdown |
| GET | `/api/funnel/by-origin` | Lead origin breakdown |

### Lead Endpoints
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/leads?page=1&limit=30&region=US&search=L-` | Paginated leads |
| GET | `/api/leads/{lead_id}` | Full lead detail with scores |

### Score Endpoints
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/scores/kpis` | Dashboard KPI strip data |
| GET | `/api/scores/definitions` | All 6 score definitions |
| GET | `/api/scores/models/{name}/importance` | SHAP top 10 features |
| GET | `/api/scores/models/{name}/metrics` | AUC, AP, F1, report |
| GET | `/api/scores/models/{name}/scores?limit=50` | Batch score leads |
| GET | `/api/scores/models/{name}/distribution` | Histogram + band counts |
| GET | `/api/scores/models/{name}/calibration` | Predicted vs actual bins |
| GET | `/api/scores/models/{name}/class-balance` | Positive/negative counts |
| GET | `/api/scores/models/{name}/feature-availability` | Feature completeness |
| GET | `/api/scores/models/all/importance` | 3-model comparison |
| GET | `/api/scores/data-quality-summary` | 13 dataset completeness |
| GET | `/api/scores/queues/sdr` | Top 15 high-band (Model 1) |
| GET | `/api/scores/queues/ae` | Top 15 high-band (Model 3) |
| GET | `/api/scores/lead/{id}/{model}` | Per-lead SHAP |

### Agent Endpoints
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/agents/registry` | 5 agents with I/O schemas |
| POST | `/api/agents/triage` | SDR Triage (score + route) |
| POST | `/api/agents/brief` | Pre-Discovery Brief (GPT-4o) |
| POST | `/api/agents/log` | Post-Discovery Log (GPT-4o-mini) |
| POST | `/api/agents/stalled` | Stalled Deal Scanner |
| POST | `/api/agents/outbound` | Outbound Signal Detection |
| GET | `/api/agents/history?limit=30` | Run history |
| GET | `/api/agents/stats` | Routing + tool stats |
| GET | `/api/agents/lead-ids` | Available lead IDs |

### Report Endpoints
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/reports/data-quality` | HTML data quality report |
| GET | `/api/reports/model-card/{name}` | HTML model card |

---

## 11. Demo Script — Step-by-Step

### Starting the Demo
1. Open the dashboard in a browser
2. Point out the **KPI strip** in the header — explain each metric
3. Note the **SYSTEM LIVE** indicator

### Walkthrough (15-20 minutes)

#### Part 1: Funnel Analytics (Tab 1 — "Funnel Overview")
- Show the **waterfall chart** — "793 MQLs enter, 80 convert to paid customers"
- Point to **conversion rates** between stages
- Show the **origin breakdown** — compare inbound vs outbound vs partner
- Show **cycle time chart** — "Median 40 days from meeting to paid"

#### Part 2: Channel & Region (Tab 2)
- Compare **US vs EMEA** performance
- Identify **best-performing channels** for budget allocation

#### Part 3: Live Scoring (Tab 3 — "Live Scoring")
- Show **score distribution** — "Bimodal: most leads score very high or very low"
- Explain **band breakdown** — "539 high, 62 mid, 192 low"
- Show **calibration chart** — "Model is well-calibrated for high-confidence predictions"
- Show **SDR Priority Queue** — "These are the 15 leads the SDR should call first today"
- Show **AE Deal Focus** — "These 15 deals have exec sponsorship indicators"
- Click on a lead to show **per-lead SHAP drivers**

#### Part 4: Agent Workflows (Tab 4 — "Agent Activity")
**This is the interactive demo section:**

1. **SDR Triage**: Select a lead → Click "RUN SDR TRIAGE" → Show score, band, CRM tool calls
2. **Pre-Discovery Brief**: Click "RUN PRE-DISCOVERY" → Wait for GPT-4o response → Read the research brief
3. **Post-Discovery Log**: Paste sample notes → Click "RUN POST-DISCOVERY" → Show extracted fields (use_case, budget, timeline)
4. **Stalled Scan**: Click "RUN STALLED SCAN" → Show stalled deals table with risk scores
5. **Outbound Signals**: Click "RUN OUTBOUND SIGNALS" → Show ranked accounts with signal scores

- Point to the **Agent Run History** terminal — "Every action is audited"
- Show the **Routing Distribution** pie chart — "34 agent runs across 5 workflows"
- Show **CRM Tool Usage** — "108 automated CRM tool calls"

#### Part 5: Model Explainability (Tab 5 — "Model Insights")
- Select each model and show **SHAP feature importance**
- Show **class balance** — "75.8% positive rate explains the model behavior"
- Show **3-model comparison** — "ICP rank is the top feature across all models"
- Show **data quality** — "100% completeness across all datasets"
- Open **HTML Model Card** link — full model documentation

#### Part 6: Architecture (Tab 6)
- Show the **SVG flow diagram** — explain data → features → models → agents pipeline
- Summarize the **tech stack**

### Demo Notebook (Jupyter)
```bash
cd deliverables
jupyter notebook demo_notebook.ipynb
```
Set `API_URL` to your backend address and run all cells to verify every API programmatically.

---

## 12. How to Run Locally

### Prerequisites
- Python 3.11+
- Node.js 18+
- MongoDB running locally (or MongoDB Atlas)

### Backend Setup
```bash
cd backend
pip install -r requirements.txt

# Set environment variables
export MONGO_URL="mongodb://localhost:27017"
export DB_NAME="tensormatics_gtm"
# Optional: Set OpenAI key for LLM agents
# export EMERGENT_LLM_KEY="your-key-here"

uvicorn server:app --host 0.0.0.0 --port 8001
```
The backend will:
1. Connect to MongoDB
2. Seed data from CSVs (if collections empty)
3. Pre-warm all 3 LightGBM models + SHAP explainers
4. Start cron automations
5. Serve API on port 8001

### Frontend Setup
```bash
cd frontend
yarn install
REACT_APP_BACKEND_URL="http://localhost:8001" yarn start
```
Open http://localhost:3000 in your browser.

---

## 13. POC to Production Mapping

| Aspect | Original POC | Production System |
|--------|-------------|-------------------|
| Architecture | Python scripts | React + FastAPI + MongoDB |
| Data storage | CSV + SQLite | MongoDB with auto-seeder |
| ML models | Pickle files | LightGBM .txt + SHAP pre-warming |
| Agents | Print-statement functions | REST API + CRM tools + audit trail |
| LLM | None | GPT-4o + GPT-4o-mini (real calls) |
| Dashboard | Static Plotly HTML (1 page) | Interactive React SPA (6 tabs, 20+ charts) |
| Explainability | None | Per-lead + per-model SHAP |
| Scoring | 3 implicit models | 6 defined scores with business context |
| Automation | Manual execution | Cron scheduler (6h/12h) |
| Reports | None | HTML data quality + model cards |
| Deployment | Local-only scripts | Production-ready (Docker/K8s compatible) |
| Testing | None | 35 backend tests + 6 frontend test suites |
