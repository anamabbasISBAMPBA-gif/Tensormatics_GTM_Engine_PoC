"""Scores & Explainability API: definitions, model metrics, feature importance."""
from fastapi import APIRouter
import numpy as np
import pandas as pd
from pathlib import Path
from services.scoring.propensity import propensity_service

router = APIRouter(prefix="/api/scores", tags=["scores"])
FEATURE_DIR = Path(__file__).parent.parent / "data" / "features"

SCORE_DEFINITIONS = [
    {
        "name": "propensity_mql_to_sal",
        "type": "ml_propensity",
        "model": "mql_sal",
        "range": "0.0 - 1.0",
        "formula": "sigmoid(gradient_boosting(lead_base + sessions + apollo_pre_mql + signals_pre_mql))",
        "actor": "SDR",
        "business_value": "Reduces SDR time on non-ICP / low-intent leads by ~30%",
        "thresholds": {"high": 0.70, "mid": 0.40},
        "actions": {"high": "auto-accept SAL", "mid": "SDR manual review 1hr", "low": "auto-nurture"},
    },
    {
        "name": "propensity_sal_to_sql",
        "type": "ml_propensity",
        "model": "sal_sql",
        "range": "0.0 - 1.0",
        "formula": "sigmoid(gradient_boosting(model1_features + extended_engagement))",
        "actor": "AE + SDR",
        "business_value": "Focuses AE prep hours on likely-SQL leads",
        "thresholds": {"high": 0.60, "mid": 0.30},
        "actions": {"high": "full account research brief", "mid": "standard prep", "low": "quick qualification"},
    },
    {
        "name": "propensity_sql_to_paid",
        "type": "ml_propensity",
        "model": "sql_paid",
        "range": "0.0 - 1.0",
        "formula": "sigmoid(gradient_boosting(model2_features + discovery_qualification))",
        "actor": "AE + Sales Leadership",
        "business_value": "Concentrates closing effort where pipeline dollars move most",
        "thresholds": {"high": 0.65, "mid": 0.35},
        "actions": {"high": "exec sponsorship", "mid": "standard cadence", "low": "disqualify/nurture"},
    },
    {
        "name": "lead_priority_score",
        "type": "composite_rank",
        "model": None,
        "range": "0 - 100",
        "formula": "0.5*propensity*100 + 0.3*(icp_rank/3)*100 + 0.2*(1/(1+age/7))*100",
        "actor": "SDR / AE queue sort",
        "business_value": "Single number for rep work queues; combines fit + fire + freshness",
        "thresholds": {"high": 75, "mid": 40},
        "actions": {"high": "top of work queue", "mid": "normal queue", "low": "bottom / nurture"},
    },
    {
        "name": "pipeline_risk_score",
        "type": "composite_rank",
        "model": None,
        "range": "0 - 100",
        "formula": "min(100, 100 * days_in_stage / sla_for_stage)",
        "actor": "AE + Stalled-deal agent",
        "business_value": "Catches stagnation before it becomes lost; drives pipeline velocity",
        "thresholds": {"high": 100, "mid": 70},
        "actions": {"high": "stalled-deal alert fired", "mid": "nudge sequence", "low": "healthy"},
    },
    {
        "name": "account_signal_score",
        "type": "composite_rank",
        "model": None,
        "range": "0 - 100",
        "formula": "min(100, 20 * sum(strength_weight over signals within 90 days))",
        "actor": "Outbound signal-detection agent",
        "business_value": "Drives signal-based outbound targeting",
        "thresholds": {"high": 60, "mid": 30},
        "actions": {"high": "trigger outbound sequence", "mid": "add to SDR digest", "low": "monitor"},
    },
]


@router.get("/definitions")
async def get_score_definitions():
    return SCORE_DEFINITIONS


@router.get("/models")
async def get_model_list():
    specs = propensity_service.get_model_specs()
    return [{"name": s["name"], "title": s["title"], "actor": s["actor"],
             "decision": s["decision"], "business_value": s["business_value"]}
            for s in specs]


@router.get("/models/all/metrics")
async def get_all_models_metrics():
    """All 3 models' key metrics side-by-side for comparison chart."""
    try:
        result = []
        for model_name, label in [("mql_sal", "MQL \u2192 SAL"), ("sal_sql", "SAL \u2192 SQL"), ("sql_paid", "SQL \u2192 Paid")]:
            m = propensity_service.get_model_metrics(model_name)
            result.append({
                "model": label,
                "model_key": model_name,
                "holdout_auc": round(m.get("holdout_auc", 0), 4),
                "holdout_ap": round(m.get("holdout_ap", 0), 4),
                "holdout_f1": round(m.get("holdout_f1_at_mid", 0), 4),
                "holdout_brier": round(m.get("holdout_brier", 0), 4),
                "holdout_accuracy": round(m.get("holdout_accuracy_at_mid", 0), 4),
                "cv_auc_mean": round(m.get("cv_auc_mean", 0), 4),
                "cv_auc_std": round(m.get("cv_auc_std", 0), 4),
                "cv_ap_mean": round(m.get("cv_ap_mean", 0), 4),
                "rows_train": m.get("rows_train", 0),
                "rows_holdout": m.get("rows_holdout", 0),
                "positive_rate": round(m.get("positive_rate_train", 0), 4),
            })
        return result
    except Exception as e:
        return {"error": str(e)}


@router.get("/models/all/importance")
async def get_all_models_importance():
    """Feature importance for all 3 models side by side."""
    try:
        result = {}
        for model_name in ["mql_sal", "sal_sql", "sql_paid"]:
            imp = propensity_service.get_global_importance(model_name, top_n=10)
            result[model_name] = imp
        return result
    except Exception as e:
        return {"error": str(e)}


@router.get("/models/{model_name}/metrics")
async def get_model_metrics(model_name: str):
    try:
        return propensity_service.get_model_metrics(model_name)
    except Exception as e:
        return {"error": str(e)}


@router.get("/models/{model_name}/importance")
async def get_feature_importance(model_name: str):
    try:
        return propensity_service.get_global_importance(model_name, top_n=10)
    except Exception as e:
        return {"error": str(e), "features": []}


@router.get("/models/{model_name}/scores")
async def get_batch_scores(model_name: str, limit: int = 50):
    try:
        return propensity_service.batch_score(model_name, limit=limit)
    except Exception as e:
        return {"error": str(e)}


@router.get("/lead/{lead_id}/{model_name}")
async def score_single_lead(lead_id: str, model_name: str):
    try:
        result = propensity_service.score_lead_from_csv(lead_id, model_name)
        return {
            "lead_id": result.lead_id,
            "model": result.model_name,
            "score": round(result.score, 4),
            "band": result.band,
            "action": result.recommended_action,
            "confidence": round(result.confidence, 4),
            "actor": result.actor,
            "top_drivers": [{"feature": d.feature, "value": round(d.value, 2),
                             "contribution": round(d.contribution, 4)}
                            for d in result.top_drivers],
        }
    except Exception as e:
        return {"error": str(e)}


MODEL_FILE_MAP = {
    "mql_sal": "model1_mql_to_sal.csv",
    "sal_sql": "model2_sal_to_sql.csv",
    "sql_paid": "model3_sql_to_paid.csv",
}


@router.get("/models/{model_name}/distribution")
async def get_score_distribution(model_name: str):
    """Score distribution histogram + band breakdown for a model."""
    try:
        scores = propensity_service.batch_score(model_name, limit=5000)
        if not scores:
            return {"histogram": [], "bands": {}}
        vals = [s["score"] for s in scores]
        bands = {"high": 0, "mid": 0, "low": 0}
        for s in scores:
            bands[s["band"]] = bands.get(s["band"], 0) + 1
        # Build histogram buckets (10 bins from 0 to 1)
        hist, edges = np.histogram(vals, bins=10, range=(0, 1))
        histogram = [
            {"bin": f"{edges[i]:.1f}-{edges[i+1]:.1f}", "count": int(hist[i])}
            for i in range(len(hist))
        ]
        return {"histogram": histogram, "bands": bands, "total": len(scores)}
    except Exception as e:
        return {"error": str(e), "histogram": [], "bands": {}}


@router.get("/models/{model_name}/calibration")
async def get_calibration(model_name: str):
    """Calibration plot data: predicted vs actual rates in bins."""
    try:
        csv_name = MODEL_FILE_MAP.get(model_name)
        if not csv_name:
            return {"bins": []}
        path = FEATURE_DIR / csv_name
        if not path.exists():
            return {"bins": []}
        df = pd.read_csv(path)
        m = propensity_service._load_model(model_name)
        feat_names = m["feature_names"]
        target_col = [c for c in df.columns if c.startswith("y_")]
        if not target_col:
            target_col = [c for c in df.columns if c.startswith("target_")]
        if not target_col:
            return {"bins": []}
        target_col = target_col[0]
        X = df[feat_names]
        preds = m["model"].predict(X)
        actuals = df[target_col].values
        # Bin into deciles
        bins_data = []
        for i in range(10):
            lo, hi = i / 10, (i + 1) / 10
            mask = (preds >= lo) & (preds < (hi if i < 9 else 1.01))
            if mask.sum() > 0:
                bins_data.append({
                    "bin": f"{lo:.1f}-{hi:.1f}",
                    "predicted_mean": round(float(preds[mask].mean()), 4),
                    "actual_rate": round(float(actuals[mask].mean()), 4),
                    "count": int(mask.sum()),
                })
        return {"bins": bins_data}
    except Exception as e:
        return {"error": str(e), "bins": []}


@router.get("/models/{model_name}/class-balance")
async def get_class_balance(model_name: str):
    """Class balance for a model's target variable."""
    try:
        csv_name = MODEL_FILE_MAP.get(model_name)
        if not csv_name:
            return {"positive": 0, "negative": 0}
        path = FEATURE_DIR / csv_name
        if not path.exists():
            return {"positive": 0, "negative": 0}
        df = pd.read_csv(path)
        target_col = [c for c in df.columns if c.startswith("y_")]
        if not target_col:
            target_col = [c for c in df.columns if c.startswith("target_")]
        if not target_col:
            return {"positive": 0, "negative": 0}
        counts = df[target_col[0]].astype(int).value_counts()
        return {
            "positive": int(counts.get(1, 0)),
            "negative": int(counts.get(0, 0)),
            "total": len(df),
            "positive_rate": round(float(counts.get(1, 0) / len(df)), 4) if len(df) > 0 else 0,
        }
    except Exception as e:
        return {"error": str(e)}


@router.get("/data-quality-summary")
async def get_data_quality_summary():
    """Inline data quality stats for the dashboard."""
    try:
        data_dir = Path(__file__).parent.parent / "data"
        results = []
        for csv_file in sorted(data_dir.glob("*.csv")):
            df = pd.read_csv(csv_file)
            total_cells = df.shape[0] * df.shape[1]
            non_null = df.count().sum()
            completeness = round(float(non_null / total_cells * 100), 1) if total_cells > 0 else 0
            results.append({
                "dataset": csv_file.stem,
                "rows": df.shape[0],
                "columns": df.shape[1],
                "completeness": completeness,
            })
        return results
    except Exception as e:
        return {"error": str(e)}


@router.get("/models/{model_name}/feature-availability")
async def get_feature_availability(model_name: str):
    """Feature availability: % of non-null values per feature column."""
    try:
        csv_name = MODEL_FILE_MAP.get(model_name)
        if not csv_name:
            return []
        path = FEATURE_DIR / csv_name
        if not path.exists():
            return []
        df = pd.read_csv(path)
        m = propensity_service._load_model(model_name)
        feat_names = m["feature_names"]
        results = []
        for col in feat_names:
            if col in df.columns:
                avail = round(float(df[col].notna().mean() * 100), 1)
                results.append({"feature": col, "availability": avail})
        results.sort(key=lambda x: x["availability"])
        return results
    except Exception as e:
        return {"error": str(e)}


@router.get("/queues/sdr")
async def get_sdr_priority_queue():
    """SDR Priority Queue: top 15 high-band leads from MQL->SAL model."""
    try:
        scores = propensity_service.batch_score("mql_sal", limit=800)
        high = [s for s in scores if s["band"] == "high"]
        high.sort(key=lambda x: x["score"], reverse=True)
        return {"queue": high[:15], "total_high": len(high)}
    except Exception as e:
        return {"error": str(e), "queue": []}


@router.get("/queues/ae")
async def get_ae_deal_focus():
    """AE Deal Focus: top 15 high-band leads from SQL->Paid model."""
    try:
        scores = propensity_service.batch_score("sql_paid", limit=800)
        high = [s for s in scores if s["band"] == "high"]
        high.sort(key=lambda x: x["score"], reverse=True)
        return {"queue": high[:15], "total_high": len(high)}
    except Exception as e:
        return {"error": str(e), "queue": []}


@router.get("/kpis")
async def get_dashboard_kpis():
    """All KPIs for the header strip."""
    try:
        # Funnel counts
        from routes.funnel import _load_funnel_data
        funnel, stage_first, leads = _load_funnel_data()
        mql = int(funnel["reached_mql"].sum()) if "reached_mql" in funnel.columns else len(leads)
        sal = int(funnel["reached_sal_accepted"].sum()) if "reached_sal_accepted" in funnel.columns else 0
        sql = int(funnel["reached_qualified_sql"].sum()) if "reached_qualified_sql" in funnel.columns else 0
        won = int(funnel["reached_first_paid"].sum()) if "reached_first_paid" in funnel.columns else 0

        sal_rate = round(sal / max(mql, 1) * 100, 1)
        sql_rate = round(sql / max(mql, 1) * 100, 1)
        win_rate_sql = round(won / max(sql, 1) * 100, 1)
        mql_to_won = round(won / max(mql, 1) * 100, 1)

        # Cycle time
        pairs = [("meeting_booked", "first_paid")]
        median_cycle = None
        for a, b in pairs:
            if a in stage_first.columns and b in stage_first.columns:
                diff = (stage_first[b] - stage_first[a]).dt.total_seconds() / 86400
                median_cycle = round(float(diff.dropna().median()), 0) if not diff.dropna().empty else None

        # Scoring bands
        mql_sal_scores = propensity_service.batch_score("mql_sal", limit=5000)
        high_band = len([s for s in mql_sal_scores if s["band"] == "high"])
        low_band = len([s for s in mql_sal_scores if s["band"] == "low"])

        sql_paid_scores = propensity_service.batch_score("sql_paid", limit=5000)
        exec_sponsor = len([s for s in sql_paid_scores if s["band"] == "high"])

        # Agent stats
        return {
            "total_mqls": mql,
            "sal_rate": sal_rate,
            "sal_count": sal,
            "sql_rate": sql_rate,
            "sql_count": sql,
            "win_rate_sql": win_rate_sql,
            "won_count": won,
            "mql_to_won": mql_to_won,
            "median_cycle_days": median_cycle,
            "auto_accept_sal": high_band,
            "exec_sponsorship": exec_sponsor,
            "auto_nurture": low_band,
        }
    except Exception as e:
        return {"error": str(e)}
