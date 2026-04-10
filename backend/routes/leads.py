"""Leads API: listing, search, detail with propensity scores."""
from fastapi import APIRouter, Query
from motor.motor_asyncio import AsyncIOMotorDatabase
import pandas as pd
from pathlib import Path

router = APIRouter(prefix="/api/leads", tags=["leads"])
DATA_DIR = Path(__file__).parent.parent / "data"

_db_ref = None

def set_db(db: AsyncIOMotorDatabase):
    global _db_ref
    _db_ref = db


@router.get("")
async def list_leads(
    page: int = Query(1, ge=1),
    limit: int = Query(50, ge=1, le=200),
    region: str = Query(None),
    origin: str = Query(None),
    search: str = Query(None),
):
    leads = pd.read_csv(DATA_DIR / "leads.csv")
    accounts = pd.read_csv(DATA_DIR / "accounts.csv")
    outcomes = pd.read_csv(DATA_DIR / "outcomes.csv")

    df = leads.merge(accounts[["account_id", "industry", "icp_tier", "employee_band"]], on="account_id", how="left")
    df = df.merge(outcomes[["lead_id", "outcome_status", "reached_sal", "reached_sql", "reached_first_paid"]], on="lead_id", how="left")

    if region:
        df = df[df["region"] == region]
    if origin:
        df = df[df["lead_origin"] == origin]
    if search:
        mask = df["lead_id"].str.contains(search, case=False, na=False)
        df = df[mask]

    total = len(df)
    df = df.sort_values("created_at", ascending=False)
    start = (page - 1) * limit
    df_page = df.iloc[start:start + limit]

    records = []
    for _, r in df_page.iterrows():
        records.append({
            "lead_id": r["lead_id"],
            "region": r.get("region"),
            "lead_origin": r.get("lead_origin"),
            "source_channel": r.get("source_channel"),
            "seniority": r.get("seniority"),
            "industry": r.get("industry"),
            "icp_tier": r.get("icp_tier"),
            "employee_band": r.get("employee_band"),
            "outcome_status": r.get("outcome_status"),
            "reached_sal": bool(r.get("reached_sal")) if pd.notna(r.get("reached_sal")) else False,
            "reached_sql": bool(r.get("reached_sql")) if pd.notna(r.get("reached_sql")) else False,
            "reached_first_paid": bool(r.get("reached_first_paid")) if pd.notna(r.get("reached_first_paid")) else False,
            "created_at": str(r.get("created_at")),
        })

    return {"leads": records, "total": total, "page": page, "limit": limit}


@router.get("/{lead_id}")
async def get_lead_detail(lead_id: str):
    leads = pd.read_csv(DATA_DIR / "leads.csv")
    accounts = pd.read_csv(DATA_DIR / "accounts.csv")
    outcomes = pd.read_csv(DATA_DIR / "outcomes.csv")
    stage_log = pd.read_csv(DATA_DIR / "crm_stage_log.csv", parse_dates=["stage_entered_at"])

    lead = leads[leads["lead_id"] == lead_id]
    if lead.empty:
        return {"error": "Lead not found"}
    lead = lead.iloc[0]

    account = accounts[accounts["account_id"] == lead["account_id"]]
    account_data = account.iloc[0].to_dict() if not account.empty else {}

    outcome = outcomes[outcomes["lead_id"] == lead_id]
    outcome_data = outcome.iloc[0].to_dict() if not outcome.empty else {}

    stages = stage_log[stage_log["lead_id"] == lead_id].sort_values("stage_entered_at")
    stage_history = [
        {"stage": r["stage"], "entered_at": str(r["stage_entered_at"]),
         "reason": r.get("transition_reason"), "rep": r.get("owner_rep_id")}
        for _, r in stages.iterrows()
    ]

    # Try to get propensity scores
    scores = {}
    from services.scoring.propensity import propensity_service
    for model in ["mql_sal", "sal_sql", "sql_paid"]:
        try:
            result = propensity_service.score_lead_from_csv(lead_id, model)
            scores[model] = {
                "score": round(result.score, 4),
                "band": result.band,
                "action": result.recommended_action,
                "confidence": round(result.confidence, 4),
                "top_drivers": [{"feature": d.feature, "value": round(d.value, 2),
                                 "contribution": round(d.contribution, 4)}
                                for d in result.top_drivers],
            }
        except Exception:
            pass

    lead_dict = {k: (None if pd.isna(v) else v) for k, v in lead.to_dict().items()}
    account_dict = {k: (None if pd.isna(v) else v) for k, v in account_data.items()}
    outcome_dict = {k: (None if pd.isna(v) else v) for k, v in outcome_data.items()}

    return {
        "lead": lead_dict,
        "account": account_dict,
        "outcome": outcome_dict,
        "stage_history": stage_history,
        "propensity_scores": scores,
    }
