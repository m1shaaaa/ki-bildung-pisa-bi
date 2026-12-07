"""
Machine Learning & Prediction Engine — Topic: "Wie KI die Bildung verändert"
Includes:
  1. Structural Socioeconomic + AI Ecosystem Model Benchmark (Ridge vs. Random Forest vs. Gradient Boosting)
     evaluated with 5-Fold GroupKFold (grouped by ISO-3 to prevent panel data leakage).
     Now includes real AI features: GenAI Adoption % (Microsoft H2 2025) & AI Research Intensity (Stanford/CSET).
  2. Permutation Feature Importance quantifying macro vs. AI ecosystem vs. spending drivers.
  3. Walk-Forward Temporal Forecast Model (trained on cycle transitions up to 2025)
     generating PISA 2028 Country Forecasts with 90% Prediction Intervals -> saved to fact_predictions.
  4. Real-Time What-If Policy & AI Simulator API helper (smooth Ridge sensitivity).
"""
from __future__ import annotations

import logging
import pickle
import sqlite3
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
from sklearn.ensemble import GradientBoostingRegressor, RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.inspection import permutation_importance
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import GroupKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from etl.load import DB_PATH, WAREHOUSE_DIR, save_predictions_to_warehouse

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [ML] %(levelname)s: %(message)s",
)
logger = logging.getLogger(__name__)

MODEL_BUNDLE_PATH = WAREHOUSE_DIR / "ml_models.pkl"

STRUCTURAL_FEATURES = [
    "log_gdp_per_capita",
    "hdi",
    "ai_adoption_pct",
    "log_ai_pubs_per_mio",
    "edu_exp_pct_gdp",
    "gini_index",
    "internet_users_pct",
    "is_oecd",
    "year",
]

FEATURE_LABELS_DE = {
    "log_gdp_per_capita": "BIP pro Kopf (log₁₀ PPP $)",
    "hdi": "Human Development Index (HDI)",
    "ai_adoption_pct": "Globale GenAI-Adoption (%)",
    "log_ai_pubs_per_mio": "KI-Forschungsintensität (log₁₀ Pubs/Mio.)",
    "edu_exp_pct_gdp": "Bildungsausgaben (% BIP)",
    "gini_index": "Einkommensungleichheit (Gini)",
    "internet_users_pct": "Internetnutzung (%)",
    "is_oecd": "OECD-Mitgliedschaft",
    "year": "PISA-Zyklusjahr (Zeittrend)",
}


def _make_pipeline(estimator) -> Pipeline:
    return Pipeline(
        [
            ("imputer", SimpleImputer(strategy="median")),
            ("scaler", StandardScaler()),
            ("model", estimator),
        ]
    )


def _prepare_structural_df(mart_df: pd.DataFrame) -> pd.DataFrame:
    df = mart_df[mart_df["is_standard_cycle"] == 1].copy()
    return df


def train_structural_benchmark(mart_df: pd.DataFrame) -> Tuple[Dict[str, Any], Dict[str, Pipeline], pd.DataFrame]:
    """
    Benchmark Ridge, Random Forest, and Gradient Boosting using 5-Fold GroupKFold by ISO-3.
    """
    df = _prepare_structural_df(mart_df)
    df = df.dropna(subset=["score_comp"]).reset_index(drop=True)

    X = df[STRUCTURAL_FEATURES].copy()
    y = df["score_comp"].to_numpy(dtype=float)
    groups = df["iso3"].to_numpy()

    candidates = {
        "Ridge Regression (Linear)": lambda: _make_pipeline(Ridge(alpha=12.0)),
        "Random Forest": lambda: _make_pipeline(
            RandomForestRegressor(
                n_estimators=260,
                max_depth=8,
                min_samples_leaf=4,
                random_state=42,
                n_jobs=-1,
            )
        ),
        "Gradient Boosting": lambda: _make_pipeline(
            GradientBoostingRegressor(
                n_estimators=140,
                max_depth=3,
                learning_rate=0.05,
                subsample=0.85,
                min_samples_leaf=5,
                random_state=42,
            )
        ),
    }

    gkf = GroupKFold(n_splits=5)
    benchmark_rows = []
    best_name = None
    best_r2 = -999.0

    for name, builder in candidates.items():
        oof_preds = np.zeros_like(y)
        for tr_idx, va_idx in gkf.split(X, y, groups):
            pipe = builder()
            pipe.fit(X.iloc[tr_idx], y[tr_idx])
            oof_preds[va_idx] = pipe.predict(X.iloc[va_idx])

        r2 = float(r2_score(y, oof_preds))
        rmse = float(np.sqrt(mean_squared_error(y, oof_preds)))
        mae = float(mean_absolute_error(y, oof_preds))
        benchmark_rows.append(
            {
                "model_name": name,
                "cv_r2": round(r2, 4),
                "cv_rmse": round(rmse, 2),
                "cv_mae": round(mae, 2),
                "is_best": False,
            }
        )
        if r2 > best_r2:
            best_r2 = r2
            best_name = name

    for row in benchmark_rows:
        if row["model_name"] == best_name:
            row["is_best"] = True

    best_model = candidates[best_name]()
    best_model.fit(X, y)

    # Out-of-fold Permutation Importance
    perm_scores = np.zeros(len(STRUCTURAL_FEATURES))
    for tr_idx, va_idx in gkf.split(X, y, groups):
        pipe = candidates[best_name]()
        pipe.fit(X.iloc[tr_idx], y[tr_idx])
        perm = permutation_importance(
            pipe, X.iloc[va_idx], y[va_idx], n_repeats=12, random_state=42, scoring="r2"
        )
        perm_scores += perm.importances_mean / 5.0

    perm_pos = np.maximum(perm_scores, 0.0)
    total_imp = float(perm_pos.sum()) if perm_pos.sum() > 0 else 1.0
    feature_importance = []
    for feat, raw_imp in zip(STRUCTURAL_FEATURES, perm_scores):
        feature_importance.append(
            {
                "feature": feat,
                "label_de": FEATURE_LABELS_DE[feat],
                "importance_r2_drop": round(float(raw_imp), 4),
                "share_pct": round(float(max(raw_imp, 0.0) / total_imp * 100.0), 1),
            }
        )
    feature_importance.sort(key=lambda d: d["importance_r2_drop"], reverse=True)

    # System Efficiency Residuals on PISA 2025 (Actual vs Structural+AI Expectation)
    df_2025 = df[df["year"] == 2025].copy()
    df_2025["structural_pred"] = best_model.predict(df_2025[STRUCTURAL_FEATURES])
    df_2025["efficiency_residual"] = (df_2025["score_comp"] - df_2025["structural_pred"]).round(1)

    efficiency_leaders = (
        df_2025.nlargest(8, "efficiency_residual")[
            ["iso3", "country_name_de", "score_comp", "structural_pred", "efficiency_residual"]
        ]
        .assign(structural_pred=lambda d: d["structural_pred"].round(1))
        .to_dict("records")
    )
    efficiency_laggards = (
        df_2025.nsmallest(8, "efficiency_residual")[
            ["iso3", "country_name_de", "score_comp", "structural_pred", "efficiency_residual"]
        ]
        .assign(structural_pred=lambda d: d["structural_pred"].round(1))
        .to_dict("records")
    )

    # Smooth Ridge models per subject for continuous artifact-free What-If Policy & AI Simulation
    subject_models: Dict[str, Pipeline] = {}
    for subj in ("COMP", "MATH", "READ", "SCIE"):
        scol = f"score_{subj.lower()}"
        sub_df = df.dropna(subset=[scol])
        m = _make_pipeline(Ridge(alpha=12.0))
        m.fit(sub_df[STRUCTURAL_FEATURES], sub_df[scol].to_numpy(dtype=float))
        subject_models[subj] = m

    medians = X.median().to_dict()
    summary = {
        "cv_strategy": "5-Fold GroupKFold (gruppiert nach ISO-3-Land gegen Panel-Data-Leakage)",
        "training_observations": int(len(df)),
        "unique_countries": int(df["iso3"].nunique()),
        "best_model": best_name,
        "benchmarks": benchmark_rows,
        "feature_importance": feature_importance,
        "efficiency_leaders_2025": efficiency_leaders,
        "efficiency_laggards_2025": efficiency_laggards,
        "feature_medians": {k: round(float(v), 4) for k, v in medians.items()},
    }
    return summary, subject_models, df_2025


def build_2028_forecasts(
    mart_df: pd.DataFrame, dim_country: pd.DataFrame, dim_subject: pd.DataFrame
) -> Tuple[pd.DataFrame, Dict[str, Any]]:
    """
    Build autoregressive + macroeconomic + AI ecosystem temporal forecast model
    trained on cycle transitions (t -> t+1) and forecast PISA 2028 with 90% prediction intervals.
    """
    df = _prepare_structural_df(mart_df)
    country_key_map = dim_country.set_index("iso3")["country_key"].to_dict()
    subject_key_map = dim_subject.set_index("subject_code")["subject_key"].to_dict()

    ts_features = [
        "prev_score",
        "prev_delta",
        "gap_years",
        "log_gdp_per_capita",
        "hdi",
        "ai_adoption_pct",
        "log_ai_pubs_per_mio",
        "edu_exp_pct_gdp",
        "gini_index",
        "is_oecd",
    ]

    all_preds = []
    temporal_metrics = {}

    for subj in ("COMP", "MATH", "READ", "SCIE"):
        scol = f"score_{subj.lower()}"
        dcol = f"deltaprev_{subj.lower()}"

        sub = df[df[scol].notna()].sort_values(["iso3", "year"]).copy()
        pairs = []
        for iso, g in sub.groupby("iso3"):
            g = g.reset_index(drop=True)
            for i in range(len(g) - 1):
                cur = g.iloc[i]
                nxt = g.iloc[i + 1]
                gap = int(nxt["year"] - cur["year"])
                if gap < 2 or gap > 7:
                    continue
                pairs.append(
                    {
                        "iso3": iso,
                        "prev_year": int(cur["year"]),
                        "target_year": int(nxt["year"]),
                        "prev_score": float(cur[scol]),
                        "prev_delta": float(cur[dcol]) if pd.notna(cur[dcol]) else 0.0,
                        "gap_years": gap,
                        "log_gdp_per_capita": cur["log_gdp_per_capita"],
                        "hdi": cur["hdi"],
                        "ai_adoption_pct": cur["ai_adoption_pct"],
                        "log_ai_pubs_per_mio": cur["log_ai_pubs_per_mio"],
                        "edu_exp_pct_gdp": cur["edu_exp_pct_gdp"],
                        "gini_index": cur["gini_index"],
                        "is_oecd": int(cur["is_oecd"]),
                        "target_score": float(nxt[scol]),
                    }
                )
        pairs_df = pd.DataFrame(pairs)

        tr = pairs_df[pairs_df["target_year"] <= 2022]
        va = pairs_df[pairs_df["target_year"] == 2025].copy()

        def _fit_ensemble(train_frame: pd.DataFrame):
            m_ridge = _make_pipeline(Ridge(alpha=15.0))
            m_gbr = _make_pipeline(
                GradientBoostingRegressor(
                    n_estimators=100,
                    max_depth=3,
                    learning_rate=0.05,
                    subsample=0.85,
                    min_samples_leaf=6,
                    random_state=42,
                )
            )
            X_tr = train_frame[ts_features]
            y_tr = train_frame["target_score"].to_numpy(dtype=float)
            m_ridge.fit(X_tr, y_tr)
            m_gbr.fit(X_tr, y_tr)
            return m_ridge, m_gbr

        def _predict_ensemble(models, X_in: pd.DataFrame) -> np.ndarray:
            m_ridge, m_gbr = models
            return 0.55 * m_ridge.predict(X_in) + 0.45 * m_gbr.predict(X_in)

        val_models = _fit_ensemble(tr)
        va["pred_2025_wf"] = _predict_ensemble(val_models, va[ts_features])
        residuals = va["target_score"].to_numpy() - va["pred_2025_wf"].to_numpy()
        wf_rmse = float(np.sqrt(mean_squared_error(va["target_score"], va["pred_2025_wf"])))
        wf_mae = float(mean_absolute_error(va["target_score"], va["pred_2025_wf"]))
        wf_r2 = float(r2_score(va["target_score"], va["pred_2025_wf"]))
        resid_std = float(np.std(residuals, ddof=1))

        temporal_metrics[subj] = {
            "walk_forward_train_pairs": int(len(tr)),
            "walk_forward_test_2025_n": int(len(va)),
            "wf_2025_r2": round(wf_r2, 4),
            "wf_2025_rmse": round(wf_rmse, 2),
            "wf_2025_mae": round(wf_mae, 2),
            "ci90_half_width": round(1.645 * resid_std, 1),
        }

        wf_lookup = va.set_index("iso3")["pred_2025_wf"].to_dict()
        final_models = _fit_ensemble(pairs_df)

        latest = sub.sort_values("year").groupby("iso3", as_index=False).last()
        latest = latest[latest["year"] >= 2022].copy()

        X_fut = pd.DataFrame(
            {
                "prev_score": latest[scol].astype(float),
                "prev_delta": latest[dcol].fillna(0.0).astype(float),
                "gap_years": (2028 - latest["year"]).astype(int),
                "log_gdp_per_capita": latest["log_gdp_per_capita"],
                "hdi": latest["hdi"],
                "ai_adoption_pct": latest["ai_adoption_pct"],
                "log_ai_pubs_per_mio": latest["log_ai_pubs_per_mio"],
                "edu_exp_pct_gdp": latest["edu_exp_pct_gdp"],
                "gini_index": latest["gini_index"],
                "is_oecd": latest["is_oecd"].astype(int),
            }
        )
        pred_2028 = _predict_ensemble(final_models, X_fut)
        half_w = 1.645 * resid_std

        for row, p28 in zip(latest.itertuples(), pred_2028):
            actual_latest = float(getattr(row, scol))
            p28_clamped = float(np.clip(p28, 250.0, 620.0))
            all_preds.append(
                {
                    "iso3": row.iso3,
                    "country_key": country_key_map.get(row.iso3),
                    "subject_code": subj,
                    "subject_key": subject_key_map.get(subj),
                    "model_name": "Ensemble (Ridge + GBR inkl. KI-Faktoren)",
                    "base_year": int(row.year),
                    "actual_latest": round(actual_latest, 2),
                    "predicted_2025_wf": round(float(wf_lookup[row.iso3]), 2) if row.iso3 in wf_lookup else np.nan,
                    "predicted_2028": round(p28_clamped, 2),
                    "ci_low_2028": round(max(220.0, p28_clamped - half_w), 2),
                    "ci_high_2028": round(min(650.0, p28_clamped + half_w), 2),
                    "delta_vs_latest": round(p28_clamped - actual_latest, 2),
                }
            )

    pred_df = pd.DataFrame(all_preds)
    return pred_df, temporal_metrics


def run_ml_pipeline() -> Dict[str, Any]:
    logger.info("Loading warehouse tables from %s", DB_PATH)
    conn = sqlite3.connect(DB_PATH)
    try:
        mart_df = pd.read_sql("SELECT * FROM mart_pisa_wide", conn)
        dim_country = pd.read_sql("SELECT * FROM dim_country", conn)
        dim_subject = pd.read_sql("SELECT * FROM dim_subject", conn)
    finally:
        conn.close()

    struct_summary, subject_models, _ = train_structural_benchmark(mart_df)
    pred_df, temporal_metrics = build_2028_forecasts(mart_df, dim_country, dim_subject)

    full_summary = {
        "structural_model": struct_summary,
        "temporal_forecast": {
            "methodology": "Walk-Forward-Validierung (Train ≤2022 → Out-of-Time Test 2025), Refit inkl. 2025 & KI-Ökosystem → Prognose 2028",
            "model_name": "Ensemble (55% Ridge + 45% Gradient Boosting)",
            "metrics_by_subject": temporal_metrics,
        },
    }

    save_predictions_to_warehouse(pred_df, full_summary)

    bundle = {
        "subject_models": subject_models,
        "features": STRUCTURAL_FEATURES,
        "feature_medians": struct_summary["feature_medians"],
    }
    with open(MODEL_BUNDLE_PATH, "wb") as f:
        pickle.dump(bundle, f)

    logger.info("ML pipeline finished. Best structural model: %s", struct_summary["best_model"])
    return full_summary


def predict_what_if(
    bundle: Dict[str, Any],
    baseline_row: Dict[str, Any],
    overrides: Dict[str, float],
    subject_code: str = "COMP",
    all_2025_scores: Optional[List[float]] = None,
) -> Dict[str, Any]:
    """Real-time What-If Policy & AI Ecosystem Simulator."""
    subj = subject_code.upper() if subject_code.upper() in bundle["subject_models"] else "COMP"
    model: Pipeline = bundle["subject_models"][subj]
    medians: Dict[str, float] = bundle["feature_medians"]

    def _build_vec(params: Dict[str, Any]) -> pd.DataFrame:
        gdp = max(float(params.get("gdp_per_capita_ppp") or 40000.0), 500.0)
        pubs_pm = max(float(params.get("ai_pubs_per_mio") if params.get("ai_pubs_per_mio") is not None else 100.0), 0.1)
        row = {
            "log_gdp_per_capita": float(np.log10(gdp)),
            "hdi": float(params.get("hdi") if params.get("hdi") is not None else medians["hdi"]),
            "ai_adoption_pct": float(params.get("ai_adoption_pct") if params.get("ai_adoption_pct") is not None else medians["ai_adoption_pct"]),
            "log_ai_pubs_per_mio": float(np.log10(pubs_pm)),
            "edu_exp_pct_gdp": float(params.get("edu_exp_pct_gdp") if params.get("edu_exp_pct_gdp") is not None else medians["edu_exp_pct_gdp"]),
            "gini_index": float(params.get("gini_index") if params.get("gini_index") is not None else medians["gini_index"]),
            "internet_users_pct": float(params.get("internet_users_pct") if params.get("internet_users_pct") is not None else medians["internet_users_pct"]),
            "is_oecd": float(params.get("is_oecd") if params.get("is_oecd") is not None else 0.0),
            "year": float(params.get("year") or 2025),
        }
        return pd.DataFrame([row], columns=STRUCTURAL_FEATURES)

    base_vec = _build_vec(baseline_row)
    mod_params = dict(baseline_row)
    mod_params.update(overrides)
    mod_vec = _build_vec(mod_params)

    base_struct_pred = float(model.predict(base_vec)[0])
    mod_struct_pred = float(model.predict(mod_vec)[0])
    delta_points = mod_struct_pred - base_struct_pred

    actual_score = baseline_row.get("actual_score")
    if actual_score is not None and not np.isnan(actual_score):
        simulated_score = float(np.clip(actual_score + delta_points, 250.0, 620.0))
        efficiency_residual = float(actual_score - base_struct_pred)
    else:
        simulated_score = float(np.clip(mod_struct_pred, 250.0, 620.0))
        efficiency_residual = 0.0

    base_rank, sim_rank = None, None
    if all_2025_scores:
        arr = np.array(all_2025_scores, dtype=float)
        if actual_score is not None and not np.isnan(actual_score):
            base_rank = int(np.sum(arr > actual_score + 1e-6) + 1)
        if base_rank is not None and abs(delta_points) < 0.05:
            sim_rank = base_rank
        else:
            sim_rank = int(np.sum(arr > simulated_score + 1e-6) + 1)

    return {
        "subject_code": subj,
        "actual_baseline_score": round(float(actual_score), 1) if actual_score is not None else None,
        "structural_baseline_pred": round(base_struct_pred, 1),
        "structural_simulated_pred": round(mod_struct_pred, 1),
        "simulated_score": round(simulated_score, 1),
        "delta_points": round(delta_points, 1),
        "efficiency_residual": round(efficiency_residual, 1),
        "baseline_rank": base_rank,
        "simulated_rank": sim_rank,
    }


if __name__ == "__main__":
    run_ml_pipeline()
