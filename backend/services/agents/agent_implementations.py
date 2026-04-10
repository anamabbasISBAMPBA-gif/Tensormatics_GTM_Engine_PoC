"""
Plug-and-play agent implementations conforming to BaseAgent interface.
Each agent: enrich -> score -> decide -> act (LangGraph-compatible state machine).

To swap an agent, replace the class body without changing the contract.
To add an agent, subclass BaseAgent + register.
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

from services.agents.base_agent import BaseAgent, register_agent
from services.agents.llm_client import llm_complete
from services.agents.crm_tools import (
    update_crm_stage, create_sdr_task, create_ae_task,
    trigger_sequence, attach_brief_to_lead,
)
from services.scoring.propensity import propensity_service

DATA_DIR = Path(__file__).parent.parent.parent / "data"
FEATURE_DIR = DATA_DIR / "features"


def _load_reps():
    return pd.read_csv(DATA_DIR / "reps.csv")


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


# ═══════════════════════════════════════════════════════════════════
# 1. SDR TRIAGE AGENT
# ═══════════════════════════════════════════════════════════════════
@register_agent
class SDRTriageAgent(BaseAgent):
    name = "sdr_triage"
    description = "Score inbound MQL lead and route by propensity band: auto-accept / manual review / auto-nurture"
    input_schema = {"lead_id": "str (required)"}
    output_schema = {
        "lead_id": "str", "propensity_score": "float", "band": "str",
        "action_taken": "str", "status": "str", "top_drivers": "list",
        "crm_calls": "list",
    }

    async def _run(self, inputs, db):
        lead_id = inputs["lead_id"]
        reps = _load_reps()
        result = propensity_service.score_lead_from_csv(lead_id, "mql_sal")

        m1 = pd.read_csv(FEATURE_DIR / "model1_mql_to_sal.csv")
        row = m1[m1["lead_id"] == lead_id].iloc[0]
        region = row.get("region", "US")

        crm_log = []
        band = result.band
        if band == "high":
            sdr = _pick_sdr(reps, region)
            update_crm_stage(crm_log, lead_id, "sal_accepted",
                             f"auto_accept: propensity={result.score:.3f}", sdr)
            action, status = "auto_accept_sal", "auto_accepted"
        elif band == "mid":
            sdr = _pick_sdr(reps, region)
            create_sdr_task(crm_log, sdr, lead_id, "manual_review", "+1h", {
                "propensity_score": result.score,
                "top_drivers": [{"feature": d.feature, "contribution": round(d.contribution, 3)}
                                for d in result.top_drivers[:3]],
            })
            action, status = "manual_review_1hr", "queued_for_sdr"
        else:
            trigger_sequence(crm_log, lead_id, "SEQ-AUTONURTURE-001")
            action, status = "auto_nurture", "auto_nurtured"

        return {
            "lead_id": lead_id, "agent": "sdr_triage", "region": region,
            "lead_origin": row.get("lead_origin", "unknown"),
            "propensity_score": round(result.score, 4), "band": band,
            "recommended_action": result.recommended_action,
            "action_taken": action, "status": status,
            "top_drivers": [{"feature": d.feature, "value": round(d.value, 2),
                             "contribution": round(d.contribution, 4)} for d in result.top_drivers],
            "confidence": round(result.confidence, 4),
            "crm_calls": crm_log,
        }


# ═══════════════════════════════════════════════════════════════════
# 2. PRE-DISCOVERY BRIEF AGENT
# ═══════════════════════════════════════════════════════════════════
BRIEF_SYSTEM = """You are a senior sales engineer at Tensormatics, a B2B SaaS company
selling the Labellerr data annotation platform. Write pre-discovery briefs for AEs.

5-section format:
1. Account snapshot (2-3 bullets)
2. Likely use case (1-2 sentences)
3. Talking points (3 ranked bullets)
4. Recent signals (engagement context)
5. Risks (1-2 blockers)

Be concrete, terse, skeptical. The AE has 5 minutes to read this."""


@register_agent
class PreDiscoveryBriefAgent(BaseAgent):
    name = "pre_discovery_brief"
    description = "Generate LLM-powered pre-discovery account brief for AE preparation"
    input_schema = {"lead_id": "str (required)"}
    output_schema = {
        "lead_id": "str", "brief_text": "str", "brief_model": "str",
        "propensity_score": "float", "band": "str", "status": "str", "crm_calls": "list",
    }

    async def _run(self, inputs, db):
        lead_id = inputs["lead_id"]
        reps = _load_reps()

        try:
            result = propensity_service.score_lead_from_csv(lead_id, "sal_sql")
        except Exception:
            result = propensity_service.score_lead_from_csv(lead_id, "mql_sal")

        m1 = pd.read_csv(FEATURE_DIR / "model1_mql_to_sal.csv")
        row = m1[m1["lead_id"] == lead_id].iloc[0]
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

        return {
            "lead_id": lead_id, "agent": "pre_discovery_brief", "region": region,
            "propensity_score": round(result.score, 4), "band": result.band,
            "brief_text": llm_resp.text, "brief_model": llm_resp.model,
            "is_stub": llm_resp.is_stub, "status": "brief_attached",
            "crm_calls": crm_log,
        }


# ═══════════════════════════════════════════════════════════════════
# 3. POST-DISCOVERY LOG AGENT
# ═══════════════════════════════════════════════════════════════════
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


@register_agent
class PostDiscoveryLogAgent(BaseAgent):
    name = "post_discovery_log"
    description = "Extract structured qualification from raw discovery call notes via LLM, validate, and route"
    input_schema = {"lead_id": "str (required)", "notes": "str (required)"}
    output_schema = {
        "lead_id": "str", "extracted": "dict", "qualified": "bool",
        "status": "str", "crm_calls": "list",
    }

    async def _run(self, inputs, db):
        lead_id, raw_notes = inputs["lead_id"], inputs["notes"]
        reps = _load_reps()

        m1 = pd.read_csv(FEATURE_DIR / "model1_mql_to_sal.csv")
        row = m1[m1["lead_id"] == lead_id].iloc[0]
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

        b = BUDGET_RANK.get(extracted.get("budget_band", ""), 0)
        t = TIMELINE_RANK.get(extracted.get("timeline", ""), 0)
        d = DM_RANK.get(extracted.get("decision_maker_status", ""), 0)
        qualified = b >= 2 and t >= 3 and d >= 2 and icp_rank > 0

        disq = None
        if not qualified:
            if b < 2: disq = "Budget too low"
            elif t < 3: disq = "No immediate need"
            elif d < 2: disq = "No authority"
            else: disq = "Out of ICP"

        crm_log = []
        if qualified:
            ae = _pick_ae(reps, region)
            update_crm_stage(crm_log, lead_id, "qualified_sql",
                             f"discovery_qualified: budget={extracted.get('budget_band')}", ae)
            create_ae_task(crm_log, ae, lead_id, "send_pricing_proposal", "+5d", {
                "budget": extracted.get("budget_band"), "timeline": extracted.get("timeline"),
            })
            status = "moved_to_sql"
        else:
            sdr = _pick_sdr(reps, region)
            update_crm_stage(crm_log, lead_id, "nurture", f"disqualified: {disq}", sdr)
            trigger_sequence(crm_log, lead_id, "SEQ-LONGTERM-NURTURE")
            status = "moved_to_nurture"

        return {
            "lead_id": lead_id, "agent": "post_discovery_log",
            "extracted": extracted, "extract_model": llm_resp.model,
            "is_stub": llm_resp.is_stub, "qualified": qualified,
            "disqualification_reason": disq, "status": status,
            "crm_calls": crm_log,
        }


# ═══════════════════════════════════════════════════════════════════
# 4. STALLED DEAL AGENT
# ═══════════════════════════════════════════════════════════════════
TERMINAL_STATES = {"first_paid", "lost", "nurture", "sal_rejected"}


@register_agent
class StalledDealAgent(BaseAgent):
    name = "stalled_deal"
    description = "Scan pipeline for SLA breaches, compute risk scores, dispatch stalled-deal alerts"
    input_schema = {}
    output_schema = {
        "status": "str", "in_pipeline": "int", "alerts": "int",
        "stalled_leads": "list", "risk_distribution": "dict", "crm_calls": "list",
    }

    async def _run(self, inputs, db):
        stage_log = pd.read_csv(DATA_DIR / "crm_stage_log.csv", parse_dates=["stage_entered_at"])
        sla_df = pd.read_csv(DATA_DIR / "stage_sla.csv")
        reps = _load_reps()

        all_dates = stage_log["stage_entered_at"].dropna().sort_values()
        snapshot = all_dates.quantile(0.6)
        stage_log_filtered = stage_log[stage_log["stage_entered_at"] <= snapshot]
        latest = (stage_log_filtered.sort_values("stage_entered_at")
                  .groupby("lead_id", as_index=False).tail(1))
        in_pipeline = latest[~latest["stage"].isin(TERMINAL_STATES)].copy()

        if len(in_pipeline) == 0:
            return {"status": "no_stalled_deals", "in_pipeline": 0, "alerts": 0, "stalled_leads": []}

        sla_map = {}
        for _, r in sla_df.iterrows():
            unit_factor = {"days": 1.0, "hours": 1 / 24}.get(r["sla_unit"], 1.0)
            sla_map[r["from_stage"]] = float(r["sla_value"]) * unit_factor

        in_pipeline["days_in_stage"] = (snapshot - in_pipeline["stage_entered_at"]).dt.total_seconds() / 86400
        in_pipeline["sla_days"] = in_pipeline["stage"].map(sla_map).fillna(999.0)
        in_pipeline["risk_score"] = (100.0 * in_pipeline["days_in_stage"] / in_pipeline["sla_days"]).clip(upper=100.0).round(0)

        stalled = in_pipeline[in_pipeline["risk_score"] >= 70].sort_values("risk_score", ascending=False)

        crm_log, stalled_list = [], []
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
                "lead_id": row["lead_id"], "stage": row["stage"],
                "days_in_stage": round(float(row["days_in_stage"]), 1),
                "sla_days": float(row["sla_days"]), "risk_score": risk,
                "band": band, "action": action,
            })

        return {
            "status": "completed", "in_pipeline": len(in_pipeline),
            "alerts": len(stalled_list), "stalled_leads": stalled_list[:50],
            "crm_calls": crm_log[:50],
            "risk_distribution": {
                "healthy": int((in_pipeline["risk_score"] < 70).sum()),
                "warning": int(((in_pipeline["risk_score"] >= 70) & (in_pipeline["risk_score"] < 100)).sum()),
                "critical": int((in_pipeline["risk_score"] >= 100).sum()),
            },
        }


# ═══════════════════════════════════════════════════════════════════
# 5. OUTBOUND SIGNAL DETECTION AGENT (Professor #3, #6)
# ═══════════════════════════════════════════════════════════════════
STRENGTH_WEIGHT = {"low": 1, "medium": 2, "high": 3}
SIGNAL_WINDOW_DAYS = 90


@register_agent
class OutboundSignalAgent(BaseAgent):
    name = "outbound_signal"
    description = "Scan Apollo signals for high-value accounts, compute account_signal_score, trigger outbound sequences"
    input_schema = {"top_n": "int (optional, default 20)"}
    output_schema = {
        "status": "str", "accounts_scanned": "int", "high_signal": "int",
        "targets": "list", "crm_calls": "list",
    }

    async def _run(self, inputs, db):
        top_n = inputs.get("top_n", 20)
        signals = pd.read_csv(DATA_DIR / "apollo_signals.csv", parse_dates=["signal_date"])
        accounts = pd.read_csv(DATA_DIR / "accounts.csv")
        leads = pd.read_csv(DATA_DIR / "leads.csv")

        snapshot = signals["signal_date"].max()
        cutoff = snapshot - pd.Timedelta(days=SIGNAL_WINDOW_DAYS)
        recent = signals[signals["signal_date"] >= cutoff].copy()
        recent["weight"] = recent["strength"].map(STRENGTH_WEIGHT).fillna(1)

        acct_scores = (recent.groupby("account_id")
                       .agg(
                           signal_count=("signal_type", "count"),
                           weighted_sum=("weight", "sum"),
                           distinct_types=("signal_type", "nunique"),
                           has_funding=("signal_type", lambda x: int((x == "funding_round").any())),
                           has_hiring=("signal_type", lambda x: int((x == "hiring_surge").any())),
                           has_leadership=("signal_type", lambda x: int((x == "leadership_change").any())),
                           latest_signal=("signal_date", "max"),
                           top_signal_types=("signal_type", lambda x: ", ".join(x.value_counts().head(3).index)),
                       ).reset_index())

        acct_scores["account_signal_score"] = (20 * acct_scores["weighted_sum"]).clip(upper=100).round(0)
        acct_scores["recency_days"] = (snapshot - acct_scores["latest_signal"]).dt.days

        acct_scores = acct_scores.merge(
            accounts[["account_id", "domain", "industry", "icp_tier", "hq_country", "employee_band"]],
            on="account_id", how="left"
        )

        acct_scores["band"] = np.where(acct_scores["account_signal_score"] >= 60, "high",
                               np.where(acct_scores["account_signal_score"] >= 30, "mid", "low"))

        ranked = acct_scores.sort_values("account_signal_score", ascending=False).head(top_n)

        crm_log = []
        targets = []
        for _, r in ranked.iterrows():
            band = r["band"]
            acct_id = r["account_id"]

            acct_leads = leads[leads["account_id"] == acct_id]
            lead_id = acct_leads.iloc[0]["lead_id"] if len(acct_leads) > 0 else f"NEW-{acct_id}"

            if band == "high":
                trigger_sequence(crm_log, lead_id, "SEQ-OUTBOUND-SIGNAL-HIGH")
                action = "outbound_sequence_triggered"
            elif band == "mid":
                create_sdr_task(crm_log, "SDR-POOL", lead_id, "signal_review", "+48h", {
                    "signal_score": float(r["account_signal_score"]),
                    "signals": r["top_signal_types"],
                })
                action = "added_to_sdr_digest"
            else:
                action = "monitoring"

            targets.append({
                "account_id": acct_id,
                "company_name": r.get("domain", "Unknown"),
                "industry": r.get("industry"),
                "icp_tier": r.get("icp_tier"),
                "hq_country": r.get("hq_country"),
                "account_signal_score": float(r["account_signal_score"]),
                "band": band,
                "signal_count": int(r["signal_count"]),
                "top_signals": r["top_signal_types"],
                "has_funding": bool(r["has_funding"]),
                "has_hiring": bool(r["has_hiring"]),
                "has_leadership": bool(r["has_leadership"]),
                "recency_days": int(r["recency_days"]),
                "action": action,
                "lead_id": lead_id,
            })

        high_count = int((ranked["band"] == "high").sum())
        return {
            "status": "completed",
            "accounts_scanned": len(acct_scores),
            "high_signal": high_count,
            "mid_signal": int((ranked["band"] == "mid").sum()),
            "targets": targets,
            "crm_calls": crm_log,
            "score_distribution": {
                "high": int((acct_scores["band"] == "high").sum()),
                "mid": int((acct_scores["band"] == "mid").sum()),
                "low": int((acct_scores["band"] == "low").sum()),
            },
        }
