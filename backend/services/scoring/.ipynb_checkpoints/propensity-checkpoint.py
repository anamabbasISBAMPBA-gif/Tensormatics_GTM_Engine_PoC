"""
Propensity Inference Service: wraps trained LightGBM models behind a stable API.
Agents and dashboard consume this. Train/serve are decoupled.
"""
import pickle
import logging
from pathlib import Path
from dataclasses import dataclass, field

import numpy as np
import pandas as pd
import yaml

logger = logging.getLogger(__name__)

MODELS_DIR = Path(__file__).parent.parent.parent / "models_ml"
FEATURE_DIR = Path(__file__).parent.parent.parent / "data" / "features"


@dataclass
class FeatureContribution:
    feature: str
    value: float
    contribution: float


@dataclass
class PropensityResult:
    lead_id: str
    model_name: str
    score: float
    band: str
    recommended_action: str
    top_drivers: list = field(default_factory=list)
    confidence: float = 0.0
    actor: str = ""


class PropensityService:
    """Lazy-loaded model registry for propensity scoring."""

    def __init__(self):
        self._config = None
        self._models = {}
        self._specs = {}

    def _ensure_loaded(self):
        if self._config is not None:
            return
        config_path = MODELS_DIR / "model_specs.yaml"
        with open(config_path) as f:
            self._config = yaml.safe_load(f)
        self._specs = {m["name"]: m for m in self._config["models"]}

    def _load_model(self, name: str):
        if name in self._models:
            return self._models[name]
        import lightgbm as lgb
        import shap

        self._ensure_loaded()
        booster_path = MODELS_DIR / f"{name}.txt"
        meta_path = MODELS_DIR / f"{name}.meta.pkl"
        if not booster_path.exists():
            raise FileNotFoundError(f"Model {name} not found at {booster_path}")

        with open(meta_path, "rb") as f:
            meta = pickle.load(f)

        model = lgb.Booster(model_file=str(booster_path))
        explainer = shap.TreeExplainer(model)
        self._models[name] = {
            "model": model,
            "explainer": explainer,
            "feature_names": meta["feature_names"],
            "spec": self._specs.get(name, meta.get("spec", {})),
        }
        return self._models[name]

    def get_model_specs(self) -> list:
        self._ensure_loaded()
        return list(self._specs.values())

    def get_model_metrics(self, name: str) -> dict:
        import json
        metrics_path = MODELS_DIR / f"{name}_metrics.json"
        if metrics_path.exists():
            with open(metrics_path) as f:
                return json.load(f)
        return {}

    def score_lead(self, lead_id: str, model_name: str,
                   features: pd.Series, top_n: int = 5) -> PropensityResult:
        m = self._load_model(model_name)
        spec = m["spec"]
        feat_names = m["feature_names"]

        x_df = pd.DataFrame([features[feat_names]])
        score = float(m["model"].predict(x_df)[0])

        # Band
        th = spec["thresholds"]
        if score >= th["high"]:
            band = "high"
        elif score >= th["mid"]:
            band = "mid"
        else:
            band = "low"

        action = spec["actions"].get(band, "no_action")

        # SHAP explainability
        drivers = []
        try:
            shap_values = m["explainer"].shap_values(x_df)
            if isinstance(shap_values, list):
                sv = np.array(shap_values[1][0])
            else:
                sv = np.array(shap_values)
                sv = sv[0] if sv.ndim == 2 else sv[0, :, -1]

            contribs = [(feat_names[i], float(x_df.iloc[0][feat_names[i]]), float(sv[i]))
                        for i in range(len(feat_names))]
            contribs.sort(key=lambda c: abs(c[2]), reverse=True)
            drivers = [FeatureContribution(feature=f, value=v, contribution=c)
                       for f, v, c in contribs[:top_n]]
        except Exception as e:
            logger.warning(f"SHAP failed for {lead_id}: {e}")

        thresholds = sorted([th["high"], th["mid"]])
        confidence = float(min(abs(score - t) for t in thresholds))

        return PropensityResult(
            lead_id=lead_id, model_name=model_name, score=score,
            band=band, recommended_action=action, top_drivers=drivers,
            confidence=confidence, actor=spec.get("actor", ""),
        )

    def score_lead_from_csv(self, lead_id: str, model_name: str) -> PropensityResult:
        """Score a lead using pre-computed feature CSV files."""
        model_file_map = {
            "mql_sal": "model1_mql_to_sal.csv",
            "sal_sql": "model2_sal_to_sql.csv",
            "sql_paid": "model3_sql_to_paid.csv",
        }
        csv_name = model_file_map.get(model_name)
        if not csv_name:
            raise ValueError(f"Unknown model: {model_name}")

        path = FEATURE_DIR / csv_name
        if not path.exists():
            raise FileNotFoundError(f"Feature file not found: {path}")

        df = pd.read_csv(path)
        row = df[df["lead_id"] == lead_id]
        if row.empty:
            raise ValueError(f"Lead {lead_id} not in {csv_name}")

        return self.score_lead(lead_id, model_name, row.iloc[0])

    def batch_score(self, model_name: str, limit: int = 50) -> list:
        """Score all leads in a model's feature file."""
        model_file_map = {
            "mql_sal": "model1_mql_to_sal.csv",
            "sal_sql": "model2_sal_to_sql.csv",
            "sql_paid": "model3_sql_to_paid.csv",
        }
        csv_name = model_file_map.get(model_name)
        path = FEATURE_DIR / csv_name
        if not path.exists():
            return []

        m = self._load_model(model_name)
        spec = m["spec"]
        df = pd.read_csv(path).head(limit)
        feat_names = m["feature_names"]

        X = df[feat_names]
        scores = m["model"].predict(X)
        th = spec["thresholds"]

        results = []
        for i, (_, row) in enumerate(df.iterrows()):
            s = float(scores[i])
            band = "high" if s >= th["high"] else ("mid" if s >= th["mid"] else "low")
            results.append({
                "lead_id": row["lead_id"],
                "score": round(s, 4),
                "band": band,
                "action": spec["actions"].get(band, "no_action"),
            })
        return results

    def get_global_importance(self, model_name: str, top_n: int = 10) -> list:
        """Global feature importance via mean |SHAP| for explainability."""
        m = self._load_model(model_name)
        model_file_map = {
            "mql_sal": "model1_mql_to_sal.csv",
            "sal_sql": "model2_sal_to_sql.csv",
            "sql_paid": "model3_sql_to_paid.csv",
        }
        path = FEATURE_DIR / model_file_map.get(model_name, "")
        if not path.exists():
            return []

        df = pd.read_csv(path)
        sample = df[m["feature_names"]].sample(min(len(df), 200), random_state=42)
        sv = m["explainer"].shap_values(sample)
        if isinstance(sv, list):
            sv_arr = np.array(sv[1])
        else:
            sv = np.array(sv)
            sv_arr = sv if sv.ndim == 2 else sv[:, :, -1]
        mean_abs = np.abs(sv_arr).mean(axis=0)
        pairs = sorted(zip(m["feature_names"], mean_abs), key=lambda p: p[1], reverse=True)[:top_n]
        return [{"feature": f, "importance": round(float(v), 4)} for f, v in pairs]


# Singleton
propensity_service = PropensityService()
