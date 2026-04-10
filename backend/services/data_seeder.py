"""
Data seeder: loads CSV files into MongoDB and computes feature tables for propensity scoring.
Run once at startup or via /api/seed endpoint.
"""
import pandas as pd
import numpy as np
from pathlib import Path
from motor.motor_asyncio import AsyncIOMotorDatabase
import logging

logger = logging.getLogger(__name__)
DATA_DIR = Path(__file__).parent.parent / "data"
FEATURE_DIR = DATA_DIR / "features"

CSV_COLLECTIONS = {
    "leads": "leads.csv",
    "accounts": "accounts.csv",
    "reps": "reps.csv",
    "stage_log": "crm_stage_log.csv",
    "discovery": "discovery_qualification.csv",
    "apollo_engagement": "apollo_engagement.csv",
    "apollo_signals": "apollo_signals.csv",
    "outcomes": "outcomes.csv",
    "web_sessions": "web_sessions.csv",
    "definitions": "mql_sql_definitions.csv",
    "disqualification_reasons": "disqualification_reasons.csv",
    "stage_sla": "stage_sla.csv",
}


async def seed_collection(db: AsyncIOMotorDatabase, name: str, filename: str):
    path = DATA_DIR / filename
    if not path.exists():
        logger.warning(f"CSV not found: {path}")
        return 0
    df = pd.read_csv(path)
    df = df.where(pd.notnull(df), None)
    records = df.to_dict("records")
    if not records:
        return 0
    await db[name].drop()
    await db[name].insert_many(records)
    return len(records)


async def seed_all(db: AsyncIOMotorDatabase):
    total = 0
    for name, filename in CSV_COLLECTIONS.items():
        count = await seed_collection(db, name, filename)
        logger.info(f"  Seeded {name}: {count} rows")
        total += count

    # Build feature tables for propensity scoring
    build_feature_tables()

    # Create indexes
    await db.leads.create_index("lead_id", unique=True)
    await db.accounts.create_index("account_id", unique=True)
    await db.stage_log.create_index("lead_id")
    await db.outcomes.create_index("lead_id")
    await db.agent_runs.create_index("timestamp")

    logger.info(f"Seeding complete: {total} total records")
    return total


def build_feature_tables():
    """Compute feature CSVs needed by propensity models."""
    FEATURE_DIR.mkdir(parents=True, exist_ok=True)

    leads = pd.read_csv(DATA_DIR / "leads.csv", parse_dates=["created_at"])
    accounts = pd.read_csv(DATA_DIR / "accounts.csv", parse_dates=["first_seen_date"])
    stage_log = pd.read_csv(DATA_DIR / "crm_stage_log.csv", parse_dates=["stage_entered_at"])
    discovery = pd.read_csv(DATA_DIR / "discovery_qualification.csv", parse_dates=["discovery_completed_at"])
    apollo_eng = pd.read_csv(DATA_DIR / "apollo_engagement.csv", parse_dates=["step_timestamp"])
    apollo_sig = pd.read_csv(DATA_DIR / "apollo_signals.csv", parse_dates=["signal_date"])
    web_sessions = pd.read_csv(DATA_DIR / "web_sessions.csv", parse_dates=["session_start"])

    # Snapshot date
    SNAPSHOT_DATE = max(stage_log["stage_entered_at"].max(), leads["created_at"].max())

    # Lead base features
    lead_base = leads.merge(
        accounts[["account_id", "industry", "employee_band", "icp_tier",
                   "annual_revenue_usd_est", "technologies_detected", "hq_country"]],
        on="account_id", how="left"
    )

    ICP_RANK = {"Tier 1 - Enterprise": 3, "Tier 2 - Mid-Market": 2, "Tier 3 - SMB": 1, "Out-of-ICP": 0}
    SIZE_RANK = {"1-10": 1, "11-50": 2, "51-200": 3, "201-500": 4, "501-1000": 5, "1001-5000": 6, "5000+": 7}
    SEN_RANK = {"C-Level": 6, "Founder": 6, "VP": 5, "Director": 4, "Manager": 3, "Researcher": 2, "IC / Engineer": 1}
    BUDGET_RANK = {"< $2,500": 1, "$2,500 - $10,000": 2, "$10,000 - $50,000": 3,
                   "$50,000 - $250,000": 4, "$250,000+": 5, "Not decided": 0, "Unknown": 0,
                   "Not decided, exploring": 0, "$50,000+": 4}

    lead_base["f_icp_rank"] = lead_base["icp_tier"].map(ICP_RANK).fillna(0).astype(int)
    lead_base["f_size_rank"] = lead_base["employee_band"].map(SIZE_RANK).fillna(0).astype(int)
    lead_base["f_seniority_rank"] = lead_base["seniority"].map(SEN_RANK).fillna(0).astype(int)
    lead_base["f_is_us"] = (lead_base["region"] == "US").astype(int)
    lead_base["f_is_enterprise"] = lead_base["f_size_rank"].isin([6, 7]).astype(int)
    lead_base["f_is_in_icp"] = (lead_base["f_icp_rank"] > 0).astype(int)
    lead_base["f_is_calendly_origin"] = (lead_base["lead_origin"] == "calendly_booking").astype(int)
    lead_base["f_is_outbound_origin"] = (lead_base["lead_origin"] == "outbound_apollo").astype(int)
    lead_base["f_is_decision_maker_seniority"] = (lead_base["f_seniority_rank"] >= 4).astype(int)
    lead_base["f_self_reported_budget_rank"] = lead_base["budget_band"].map(BUDGET_RANK).fillna(0).astype(int)
    lead_base["f_tech_stack_count"] = (
        lead_base["technologies_detected"].fillna("").str.count(";") + 1
    ).where(lead_base["technologies_detected"].notna(), 0)
    lead_base["f_lead_age_days"] = ((SNAPSHOT_DATE - lead_base["created_at"]).dt.total_seconds() / 86400).round(1)

    # Web session aggregates
    ws_linked = web_sessions[web_sessions["lead_id"].notna()].copy()
    ws_linked = ws_linked.merge(leads[["lead_id", "created_at"]], on="lead_id")
    ws_linked = ws_linked[ws_linked["session_start"] <= ws_linked["created_at"]]
    session_agg = (ws_linked.groupby("lead_id")
                   .agg(f_session_count=("session_id", "count"),
                        f_total_session_seconds=("session_duration_sec", "sum"),
                        f_avg_session_seconds=("session_duration_sec", "mean"),
                        f_engaged_sessions=("engaged", "sum"),
                        f_key_events=("key_event", "sum"),
                        f_distinct_landing_pages=("landing_page", "nunique"),
                        f_distinct_channels=("channel_group", "nunique"),
                        _first_session=("session_start", "min"))
                   .reset_index())
    session_agg = session_agg.merge(leads[["lead_id", "created_at"]], on="lead_id")
    session_agg["f_research_window_days"] = (
        (session_agg["created_at"] - session_agg["_first_session"]).dt.total_seconds() / 86400
    ).round(1).clip(lower=0)
    session_agg.drop(columns=["_first_session", "created_at"], inplace=True)

    # Apollo engagement aggregates
    eng = apollo_eng.merge(leads[["lead_id", "created_at"]], on="lead_id")
    eng_pre = eng[eng["step_timestamp"] <= eng["created_at"]]
    apollo_agg = (eng_pre.groupby("lead_id")
                  .agg(f_apollo_touches=("step_number", "count"),
                       f_apollo_emails=("step_type", lambda x: (x == "email").sum()),
                       f_apollo_calls=("step_type", lambda x: (x == "call").sum()),
                       f_apollo_linkedin=("step_type", lambda x: x.str.startswith("linkedin").sum()),
                       f_apollo_opens=("opened", "sum"),
                       f_apollo_clicks=("clicked", "sum"),
                       f_apollo_replies=("replied", "sum"),
                       f_apollo_sequences=("sequence_id", "nunique"))
                  .reset_index())
    apollo_agg["f_apollo_open_rate"] = np.where(apollo_agg["f_apollo_emails"] > 0,
                                                 apollo_agg["f_apollo_opens"] / apollo_agg["f_apollo_emails"], 0)
    apollo_agg["f_apollo_click_rate"] = np.where(apollo_agg["f_apollo_emails"] > 0,
                                                  apollo_agg["f_apollo_clicks"] / apollo_agg["f_apollo_emails"], 0)
    apollo_agg["f_apollo_reply_rate"] = np.where(apollo_agg["f_apollo_touches"] > 0,
                                                  apollo_agg["f_apollo_replies"] / apollo_agg["f_apollo_touches"], 0)

    # Account signal aggregates
    sig = apollo_sig.merge(leads[["lead_id", "account_id", "created_at"]], on="account_id")
    sig_pre = sig[sig["signal_date"] <= sig["created_at"]]
    STRENGTH_WEIGHT = {"low": 1, "medium": 2, "high": 3}
    sig_pre = sig_pre.copy()
    sig_pre["strength_weight"] = sig_pre["strength"].map(STRENGTH_WEIGHT)
    signal_agg = (sig_pre.groupby("lead_id")
                  .agg(f_signal_count=("signal_type", "count"),
                       f_signal_weighted=("strength_weight", "sum"),
                       f_signal_distinct_types=("signal_type", "nunique"),
                       f_signal_has_funding=("signal_type", lambda x: int((x == "funding_round").any())),
                       f_signal_has_hiring=("signal_type", lambda x: int((x == "hiring_surge").any())),
                       f_signal_has_leadership=("signal_type", lambda x: int((x == "leadership_change").any())),
                       f_signal_days_since_latest=("signal_date", lambda x: (SNAPSHOT_DATE - x.max()).days))
                  .reset_index())

    # Discovery features
    TIMELINE_RANK = {"Immediate (<1 mo)": 5, "1-3 months": 4, "3-6 months": 3,
                     "6-12 months": 2, "12+ months": 1, "Unknown": 0}
    DM_RANK = {"Decision Maker": 3, "Influencer": 2, "Evaluator": 1, "Unknown": 0}
    disc_feat = discovery.copy()
    disc_feat["f_disc_budget_rank"] = disc_feat["budget_band"].map(BUDGET_RANK).fillna(0).astype(int)
    disc_feat["f_disc_timeline_rank"] = disc_feat["timeline"].map(TIMELINE_RANK).fillna(0).astype(int)
    disc_feat["f_disc_dm_rank"] = disc_feat["decision_maker_status"].map(DM_RANK).fillna(0).astype(int)
    disc_feat["f_disc_fit_score"] = disc_feat["sales_fit_score"].fillna(0)
    disc_feat["f_disc_qualified"] = disc_feat["qualified"].astype(int)
    disc_feat = disc_feat[["lead_id", "f_disc_budget_rank", "f_disc_timeline_rank",
                           "f_disc_dm_rank", "f_disc_fit_score", "f_disc_qualified"]]

    # Stage reached flags
    stage_first = (stage_log.sort_values("stage_entered_at")
                   .groupby(["lead_id", "stage"])["stage_entered_at"].first().unstack())
    EXPECTED = ["new_lead", "mql", "sal_accepted", "sal_rejected", "meeting_booked",
                "discovery_completed", "qualified_sql", "pricing", "dm_call", "contract",
                "onboarding", "first_paid", "lost", "nurture"]
    for s in EXPECTED:
        if s not in stage_first.columns:
            stage_first[s] = pd.NaT
    stage_first = stage_first.reset_index()

    reached = stage_first[["lead_id"]].copy()
    for s in ["new_lead", "mql", "sal_accepted", "meeting_booked", "discovery_completed",
              "qualified_sql", "pricing", "dm_call", "contract", "onboarding", "first_paid"]:
        reached[f"reached_{s}"] = stage_first[s].notna()

    labels = reached.set_index("lead_id")

    # Assemble feature sets
    feature_cols_base = ["lead_id", "account_id", "region", "lead_origin", "source_channel",
                         "f_icp_rank", "f_size_rank", "f_seniority_rank", "f_is_us",
                         "f_is_enterprise", "f_is_in_icp", "f_is_calendly_origin",
                         "f_is_outbound_origin", "f_is_decision_maker_seniority",
                         "f_self_reported_budget_rank", "f_tech_stack_count", "f_lead_age_days"]
    base = lead_base[feature_cols_base].copy()
    base = base.merge(session_agg, on="lead_id", how="left")
    base = base.merge(apollo_agg, on="lead_id", how="left")
    base = base.merge(signal_agg, on="lead_id", how="left")

    count_cols = [c for c in base.columns if c.startswith("f_") and
                  any(k in c for k in ["count", "touches", "emails", "calls", "linkedin", "opens",
                                       "clicks", "replies", "sequences", "events", "sessions",
                                       "signal", "rate", "seconds", "window", "pages", "channels", "days_since"])]
    base[count_cols] = base[count_cols].fillna(0)

    # Model 1: MQL -> SAL
    m1 = base.merge(labels[["reached_sal_accepted"]].rename(columns={"reached_sal_accepted": "y_mql_to_sal"}),
                    left_on="lead_id", right_index=True, how="inner")
    m1 = m1[labels.reindex(m1["lead_id"])["reached_mql"].values]
    m1.to_csv(FEATURE_DIR / "model1_mql_to_sal.csv", index=False)

    # Model 2: SAL -> SQL
    m2 = base.merge(labels[["reached_qualified_sql"]].rename(columns={"reached_qualified_sql": "y_sal_to_sql"}),
                    left_on="lead_id", right_index=True, how="inner")
    m2 = m2[labels.reindex(m2["lead_id"])["reached_sal_accepted"].values]
    m2.to_csv(FEATURE_DIR / "model2_sal_to_sql.csv", index=False)

    # Model 3: SQL -> Paid
    m3_pool = base.merge(disc_feat, on="lead_id", how="inner")
    m3 = m3_pool.merge(labels[["reached_first_paid"]].rename(columns={"reached_first_paid": "y_sql_to_paid"}),
                       left_on="lead_id", right_index=True, how="inner")
    m3 = m3[labels.reindex(m3["lead_id"])["reached_qualified_sql"].values]
    m3.to_csv(FEATURE_DIR / "model3_sql_to_paid.csv", index=False)

    logger.info(f"Feature tables built: M1={len(m1)}, M2={len(m2)}, M3={len(m3)}")
