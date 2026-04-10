"""
Agent Execution Service: runs agents and persists results to MongoDB.
Wraps the LangGraph-based agents with proper API-layer abstraction.
"""
import json
import logging
import uuid
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
from motor.motor_asyncio import AsyncIOMotorDatabase

from services.agents.llm_client import llm_complete, LLMResponse
from services.agents.crm_tools import (
    update_crm_stage, create_sdr_task, create_ae_task,
    trigger_sequence, attach_brief_to_lead,
)
from services.scoring.propensity import propensity_service

logger = logging.getLogger(__name__)
DATA_DIR = Path(__file__).parent.parent.parent / "data"
FEATURE_DIR = DATA_DIR / "features"


def _load_reps():
    reps = pd.read_csv(DATA_DIR / "reps.csv")
    return reps


def _pick_sdr(reps_df, region):
    sdrs = reps_df[(reps_df["rep_region"] == region) & (reps_df["role"] == "SDR")]
    if len(sdrs) == 0:
        sdrs = reps_df[reps_df["role"] == "SDR"]
    return sdrs.iloc[0]["rep_id"] if len(sdrs) else "REP-UNKNOWN"


def _pick_ae(reps_df, region):
    aes = reps_df[(reps_df["rep_region"] == region) & (reps_df["role"].isin(["AE", "Senior AE"]))]
    if len(aes) == 0:
        aes = reps_df[reps_df["role"].isin(["AE", "Senior AE"])]
    return aes.iloc[0]["rep_id"] if len(aes) else "REP-UNKNOWN"


async def _save_run(db: AsyncIOMotorDatabase, agent_name: str, lead_id: str, result: dict):
    """Persist agent run to MongoDB for history."""
    run = {
        "run_id": str(uuid.uuid4()),
        "agent": agent_name,
        "lead_id": lead_id,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "result": result,
    }
    await db.agent_runs.insert_one(run)
    return run["run_id"]


# ===========================================================================
# SDR TRIAGE AGENT
# ===========================================================================
async def run_sdr_triage(db: AsyncIOMotorDatabase, lead_id: str) -> dict:
    """SDR Triage: enrich -> score (MQL->SAL) -> route by band."""
    reps = _load_reps()

    # Enrich
    try:
        result = propensity_service.score_lead_from_csv(lead_id, "mql_sal")
    except (ValueError, FileNotFoundError) as e:
        error_result = {"lead_id": lead_id, "status": "error", "error": str(e)}
        await _save_run(db, "sdr_triage", lead_id, error_result)
        return error_result

    # Load lead metadata
    m1 = pd.read_csv(FEATURE_DIR / "model1_mql_to_sal.csv")
    row = m1[m1["lead_id"] == lead_id].iloc[0]
    region = row.get("region", "US")
    lead_origin = row.get("lead_origin", "unknown")

    crm_log = []
    band = result.band

    if band == "high":
        sdr = _pick_sdr(reps, region)
        update_crm_stage(crm_log, lead_id, "sal_accepted",
                         f"auto_accept: propensity={result.score:.3f}", sdr)
        action = "auto_accept_sal"
        status = "auto_accepted"
    elif band == "mid":
        sdr = _pick_sdr(reps, region)
        create_sdr_task(crm_log, sdr, lead_id, "manual_review", "+1h", {
            "propensity_score": result.score,
            "top_drivers": [{"feature": d.feature, "contribution": round(d.contribution, 3)}
                            for d in result.top_drivers[:3]],
        })
        action = "manual_review_1hr"
        status = "queued_for_sdr"
    else:
        trigger_sequence(crm_log, lead_id, "SEQ-AUTONURTURE-001")
        action = "auto_nurture"
        status = "auto_nurtured"

    output = {
        "lead_id": lead_id,
        "agent": "sdr_triage",
        "region": region,
        "lead_origin": lead_origin,
        "propensity_score": round(result.score, 4),
        "band": band,
        "recommended_action": result.recommended_action,
        "action_taken": action,
        "status": status,
        "top_drivers": [{"feature": d.feature, "value": round(d.value, 2),
                         "contribution": round(d.contribution, 4)}
                        for d in result.top_drivers],
        "confidence": round(result.confidence, 4),
        "crm_calls": crm_log,
    }
    await _save_run(db, "sdr_triage", lead_id, output)
    return output


# ===========================================================================
# PRE-DISCOVERY BRIEF AGENT
# ===========================================================================
BRIEF_SYSTEM = """You are a senior sales engineer at Tensormatics, a B2B SaaS company
selling the Labellerr data annotation platform. Write pre-discovery briefs for AEs.

5-section format:
1. Account snapshot (2-3 bullets)
2. Likely use case (1-2 sentences)
3. Talking points (3 ranked bullets)
4. Recent signals (engagement context)
5. Risks (1-2 blockers)

Be concrete, terse, skeptical. The AE has 5 minutes to read this."""


async def run_pre_discovery_brief(db: AsyncIOMotorDatabase, lead_id: str) -> dict:
    """Pre-Discovery Brief: enrich -> score (SAL->SQL) -> LLM brief -> attach."""
    reps = _load_reps()

    try:
        result = propensity_service.score_lead_from_csv(lead_id, "sal_sql")
    except Exception:
        try:
            result = propensity_service.score_lead_from_csv(lead_id, "mql_sal")
        except Exception as e:
            error_result = {"lead_id": lead_id, "status": "error", "error": str(e)}
            await _save_run(db, "pre_discovery_brief", lead_id, error_result)
            return error_result

    m1 = pd.read_csv(FEATURE_DIR / "model1_mql_to_sal.csv")
    row = m1[m1["lead_id"] == lead_id]
    if row.empty:
        return {"lead_id": lead_id, "status": "error", "error": "Lead not found"}
    row = row.iloc[0]
    region = row.get("region", "US")

    user_prompt = f"""Lead ID: {lead_id}
Region: {region}
Lead origin: {row.get('lead_origin', 'unknown')}
ICP tier rank: {int(row.get('f_icp_rank', 0))}/3
SQL propensity: {result.score:.2f} (band: {result.band})
Top SHAP drivers:
{chr(10).join(f"  - {d.feature}: contribution {d.contribution:+.2f}" for d in result.top_drivers[:3])}

Write the 5-section pre-discovery brief now."""

    llm_resp = await llm_complete(BRIEF_SYSTEM, user_prompt, task="reasoning", max_tokens=600)

    crm_log = []
    ae = _pick_ae(reps, region)
    attach_brief_to_lead(crm_log, lead_id, llm_resp.text)
    create_ae_task(crm_log, ae, lead_id, "discovery_prep", "+2h", {
        "propensity": result.score, "band": result.band,
        "brief_excerpt": llm_resp.text[:200],
    })

    output = {
        "lead_id": lead_id,
        "agent": "pre_discovery_brief",
        "region": region,
        "propensity_score": round(result.score, 4),
        "band": result.band,
        "brief_text": llm_resp.text,
        "brief_model": llm_resp.model,
        "is_stub": llm_resp.is_stub,
        "status": "brief_attached",
        "crm_calls": crm_log,
    }
    await _save_run(db, "pre_discovery_brief", lead_id, output)
    return output


# ===========================================================================
# POST-DISCOVERY LOG AGENT
# ===========================================================================
EXTRACT_SYSTEM = """You are a sales operations assistant at Tensormatics.
Extract structured qualification fields from raw discovery call notes.
Output ONLY a single JSON object:
{
  "budget_band": string,
  "timeline": string,
  "decision_maker_status": string,
  "use_case_category": string,
  "estimated_annual_volume": string,
  "qualified": boolean,
  "disqualification_reason": string|null,
  "sales_fit_score": number,
  "key_concerns": array,
  "next_step": string
}
Output JSON only, no commentary."""

BUDGET_RANK = {"< $2,500": 1, "$2,500 - $10,000": 2, "$10,000 - $50,000": 3,
               "$50,000 - $250,000": 4, "$250,000+": 5, "Not decided": 0}
TIMELINE_RANK = {"Immediate (<1 mo)": 5, "1-3 months": 4, "3-6 months": 3,
                 "6-12 months": 2, "12+ months": 1, "Unknown": 0}
DM_RANK = {"Decision Maker": 3, "Influencer": 2, "Evaluator": 1, "Unknown": 0}


async def run_post_discovery_log(db: AsyncIOMotorDatabase, lead_id: str, raw_notes: str) -> dict:
    """Post-Discovery Log: enrich -> LLM extract -> validate -> route."""
    reps = _load_reps()

    m1 = pd.read_csv(FEATURE_DIR / "model1_mql_to_sal.csv")
    row = m1[m1["lead_id"] == lead_id]
    if row.empty:
        return {"lead_id": lead_id, "status": "error", "error": "Lead not found"}
    row = row.iloc[0]
    region = row.get("region", "US")
    icp_rank = int(row.get("f_icp_rank", 0))

    llm_resp = await llm_complete(
        EXTRACT_SYSTEM,
        f"Lead ID: {lead_id}\n\nDiscovery call notes:\n{raw_notes}",
        task="cheap", max_tokens=400, temperature=0.0,
    )

    try:
        extracted = json.loads(llm_resp.text)
    except json.JSONDecodeError:
        extracted = {}

    # Validate
    b = BUDGET_RANK.get(extracted.get("budget_band", ""), 0)
    t = TIMELINE_RANK.get(extracted.get("timeline", ""), 0)
    d = DM_RANK.get(extracted.get("decision_maker_status", ""), 0)
    qualified = b >= 2 and t >= 3 and d >= 2 and icp_rank > 0

    disq = None
    if not qualified:
        if b < 2:
            disq = "Budget too low"
        elif t < 3:
            disq = "No immediate need"
        elif d < 2:
            disq = "No authority"
        else:
            disq = "Out of ICP"

    crm_log = []
    if qualified:
        ae = _pick_ae(reps, region)
        update_crm_stage(crm_log, lead_id, "qualified_sql",
                         f"discovery_qualified: budget={extracted.get('budget_band')}", ae)
        create_ae_task(crm_log, ae, lead_id, "send_pricing_proposal", "+5d", {
            "budget": extracted.get("budget_band"),
            "timeline": extracted.get("timeline"),
        })
        status = "moved_to_sql"
    else:
        sdr = _pick_sdr(reps, region)
        update_crm_stage(crm_log, lead_id, "nurture", f"disqualified: {disq}", sdr)
        trigger_sequence(crm_log, lead_id, "SEQ-LONGTERM-NURTURE")
        status = "moved_to_nurture"

    output = {
        "lead_id": lead_id,
        "agent": "post_discovery_log",
        "extracted": extracted,
        "extract_model": llm_resp.model,
        "is_stub": llm_resp.is_stub,
        "qualified": qualified,
        "disqualification_reason": disq,
        "status": status,
        "crm_calls": crm_log,
    }
    await _save_run(db, "post_discovery_log", lead_id, output)
    return output


# ===========================================================================
# STALLED DEAL AGENT
# ===========================================================================
TERMINAL_STATES = {"first_paid", "lost", "nurture", "sal_rejected"}


async def run_stalled_deal_scan(db: AsyncIOMotorDatabase) -> dict:
    """Stalled Deal Scanner: scan pipeline -> compute risk -> dispatch alerts.
    Uses a mid-point snapshot (median date) to show in-flight deals,
    since the final dataset has all leads in terminal states."""
    stage_log = pd.read_csv(DATA_DIR / "crm_stage_log.csv", parse_dates=["stage_entered_at"])
    sla_df = pd.read_csv(DATA_DIR / "stage_sla.csv")
    reps = _load_reps()

    # Use the median date as snapshot to capture leads mid-pipeline
    all_dates = stage_log["stage_entered_at"].dropna().sort_values()
    snapshot = all_dates.quantile(0.6)
    stage_log_filtered = stage_log[stage_log["stage_entered_at"] <= snapshot]
    latest = (stage_log_filtered.sort_values("stage_entered_at")
              .groupby("lead_id", as_index=False).tail(1))
    in_pipeline = latest[~latest["stage"].isin(TERMINAL_STATES)].copy()

    if len(in_pipeline) == 0:
        result = {"status": "no_stalled_deals", "in_pipeline": 0, "alerts": 0, "stalled_leads": []}
        await _save_run(db, "stalled_deal", "PIPELINE", result)
        return result

    # Compute risk
    sla_map = {}
    for _, r in sla_df.iterrows():
        unit_factor = {"days": 1.0, "hours": 1 / 24}.get(r["sla_unit"], 1.0)
        sla_map[r["from_stage"]] = float(r["sla_value"]) * unit_factor

    in_pipeline["days_in_stage"] = (snapshot - in_pipeline["stage_entered_at"]).dt.total_seconds() / 86400
    in_pipeline["sla_days"] = in_pipeline["stage"].map(sla_map).fillna(999.0)
    in_pipeline["risk_score"] = (100.0 * in_pipeline["days_in_stage"] / in_pipeline["sla_days"]).clip(upper=100.0).round(0)

    stalled = in_pipeline[in_pipeline["risk_score"] >= 70].sort_values("risk_score", ascending=False)

    crm_log = []
    stalled_list = []
    for _, row in stalled.iterrows():
        risk = float(row["risk_score"])
        band = "fire" if risk >= 100 else "warn"
        action = "fire_stalled_deal_workflow" if band == "fire" else "nudge_sequence"
        rep_id = row.get("owner_rep_id", _pick_ae(reps, "US"))

        create_ae_task(crm_log, rep_id, row["lead_id"], action,
                       "+24h" if band == "fire" else "+72h", {
                           "risk_score": risk, "stage": row["stage"],
                           "days_in_stage": round(float(row["days_in_stage"]), 1),
                       })
        stalled_list.append({
            "lead_id": row["lead_id"],
            "stage": row["stage"],
            "days_in_stage": round(float(row["days_in_stage"]), 1),
            "sla_days": float(row["sla_days"]),
            "risk_score": risk,
            "band": band,
            "action": action,
        })

    result = {
        "status": "completed",
        "in_pipeline": len(in_pipeline),
        "alerts": len(stalled_list),
        "stalled_leads": stalled_list[:50],
        "crm_calls": crm_log[:50],
        "risk_distribution": {
            "healthy": int((in_pipeline["risk_score"] < 70).sum()),
            "warning": int(((in_pipeline["risk_score"] >= 70) & (in_pipeline["risk_score"] < 100)).sum()),
            "critical": int((in_pipeline["risk_score"] >= 100).sum()),
        }
    }
    await _save_run(db, "stalled_deal", "PIPELINE", result)
    return result
