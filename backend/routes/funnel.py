"""Funnel analytics API: conversion rates, stage counts, cycle times, channel/region metrics."""
from fastapi import APIRouter
import pandas as pd
from pathlib import Path

router = APIRouter(prefix="/api/funnel", tags=["funnel"])
DATA_DIR = Path(__file__).parent.parent / "data"


def _load_funnel_data():
    leads = pd.read_csv(DATA_DIR / "leads.csv", parse_dates=["created_at"])
    stage_log = pd.read_csv(DATA_DIR / "crm_stage_log.csv", parse_dates=["stage_entered_at"])
    outcomes = pd.read_csv(DATA_DIR / "outcomes.csv")

    stage_first = (stage_log.sort_values("stage_entered_at")
                   .groupby(["lead_id", "stage"])["stage_entered_at"].first().unstack())
    stages = ["new_lead", "mql", "sal_accepted", "sal_rejected", "meeting_booked",
              "discovery_completed", "qualified_sql", "pricing", "dm_call", "contract",
              "onboarding", "first_paid", "lost", "nurture"]
    for s in stages:
        if s not in stage_first.columns:
            stage_first[s] = pd.NaT
    stage_first = stage_first.reset_index()

    reached = stage_first[["lead_id"]].copy()
    for s in ["new_lead", "mql", "sal_accepted", "meeting_booked", "discovery_completed",
              "qualified_sql", "pricing", "dm_call", "contract", "onboarding", "first_paid"]:
        reached[f"reached_{s}"] = stage_first[s].notna()

    funnel = reached.merge(leads[["lead_id", "lead_origin", "region", "source_channel"]], on="lead_id", how="left")
    return funnel, stage_first, leads


@router.get("/overview")
async def funnel_overview():
    funnel, stage_first, leads = _load_funnel_data()

    # Full funnel: all forward stages (MQL to First Paid)
    full_stages = [
        ("mql", "MQL"),
        ("sal_accepted", "SAL Accepted"),
        ("meeting_booked", "Meeting Booked"),
        ("discovery_completed", "Discovery"),
        ("qualified_sql", "Qualified SQL"),
        ("pricing", "Pricing"),
        ("dm_call", "DM Call"),
        ("contract", "Contract"),
        ("onboarding", "Onboarding"),
        ("first_paid", "First Paid"),
    ]

    counts = []
    for key, label in full_stages:
        col = f"reached_{key}"
        c = int(funnel[col].sum()) if col in funnel.columns else 0
        counts.append({"stage": label, "key": key, "count": c})

    conversions = []
    for i in range(len(full_stages) - 1):
        a_key, a_label = full_stages[i]
        b_key, b_label = full_stages[i + 1]
        a_col = f"reached_{a_key}"
        b_col = f"reached_{b_key}"
        a_count = funnel[a_col].sum() if a_col in funnel.columns else 0
        b_count = funnel[b_col].sum() if b_col in funnel.columns else 0
        rate = float(b_count / max(1, a_count))
        conversions.append({
            "from": a_label, "to": b_label,
            "rate": round(rate, 4), "pct": f"{rate * 100:.1f}%"
        })

    # Cycle times
    cycle_times = []
    pairs = [
        ("mql", "sal_accepted", "MQL to SAL"),
        ("sal_accepted", "meeting_booked", "SAL to Meeting"),
        ("meeting_booked", "discovery_completed", "Meeting to Discovery"),
        ("discovery_completed", "qualified_sql", "Discovery to SQL"),
        ("qualified_sql", "pricing", "SQL to Pricing"),
        ("pricing", "first_paid", "Pricing to Paid"),
        ("mql", "first_paid", "MQL to Paid (end-to-end)"),
    ]
    for a, b, label in pairs:
        if a in stage_first.columns and b in stage_first.columns:
            diff = (stage_first[b] - stage_first[a]).dt.total_seconds() / 86400
            median = diff.dropna().median()
            cycle_times.append({"transition": label, "median_days": round(float(median), 1) if pd.notna(median) else None})

    return {"stages": counts, "conversions": conversions, "cycle_times": cycle_times, "total_leads": len(leads)}


@router.get("/by-region")
async def funnel_by_region():
    funnel, _, _ = _load_funnel_data()
    result = []
    for region in funnel["region"].dropna().unique():
        rf = funnel[funnel["region"] == region]
        row = {"region": region}
        for s in ["mql", "sal_accepted", "qualified_sql", "first_paid"]:
            col = f"reached_{s}"
            row[s] = int(rf[col].sum()) if col in rf.columns else 0
        mqls = row.get("mql", 1) or 1
        row["mql_to_sql"] = round(row.get("qualified_sql", 0) / mqls, 4)
        row["mql_to_won"] = round(row.get("first_paid", 0) / mqls, 4)
        result.append(row)
    return result


@router.get("/by-channel")
async def funnel_by_channel():
    funnel, _, _ = _load_funnel_data()
    result = []
    for ch in funnel["source_channel"].dropna().unique():
        cf = funnel[funnel["source_channel"] == ch]
        row = {"channel": ch}
        for s in ["mql", "sal_accepted", "qualified_sql", "first_paid"]:
            col = f"reached_{s}"
            row[s] = int(cf[col].sum()) if col in cf.columns else 0
        mqls = row.get("mql", 1) or 1
        row["mql_to_sql"] = round(row.get("qualified_sql", 0) / mqls, 4)
        row["mql_to_won"] = round(row.get("first_paid", 0) / mqls, 4)
        result.append(row)
    result.sort(key=lambda x: x["mql"], reverse=True)
    return result


@router.get("/by-origin")
async def funnel_by_origin():
    funnel, _, _ = _load_funnel_data()
    result = []
    for origin in funnel["lead_origin"].dropna().unique():
        of = funnel[funnel["lead_origin"] == origin]
        row = {"origin": origin}
        for s in ["mql", "sal_accepted", "qualified_sql", "first_paid"]:
            col = f"reached_{s}"
            row[s] = int(of[col].sum()) if col in of.columns else 0
        result.append(row)
    return result
