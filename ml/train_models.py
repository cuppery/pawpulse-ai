"""Train, validate and export all PawPulse models.

Run from the repository root:
    python -m ml.train_models

Outputs:
    ml/artifacts/donor_model.joblib
    ml/artifacts/fundability_model.joblib
    ml/artifacts/bot_model.joblib
    ml/artifacts/metrics.json
    frontend/assets/charts/*.png
"""
from __future__ import annotations

import json
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import joblib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.calibration import CalibratedClassifierCV
from sklearn.compose import ColumnTransformer
from sklearn.dummy import DummyRegressor
from sklearn.ensemble import HistGradientBoostingClassifier, HistGradientBoostingRegressor
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    average_precision_score,
    brier_score_loss,
    confusion_matrix,
    f1_score,
    log_loss,
    mean_absolute_error,
    mean_squared_error,
    precision_recall_curve,
    precision_score,
    r2_score,
    recall_score,
    roc_auc_score,
    roc_curve,
)
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from ml.features import (
    ASKS,
    ASK_BEHAVIOUR_PROB,
    BOT_CATEGORICAL,
    BOT_COLUMNS,
    BOT_NUMERIC,
    DEFAULT_ASK,
    DONOR_CATEGORICAL,
    DONOR_COLUMNS,
    DONOR_NUMERIC,
    FUND_CATEGORICAL,
    FUND_COLUMNS,
    FUND_NUMERIC,
    make_fund_features,
    with_ask,
)
from ml.simulate import (
    build_training_tables,
    donor_true_ev,
    donor_true_gift_mean,
    donor_true_prob,
)

ROOT = Path(__file__).resolve().parent.parent
ARTIFACTS = ROOT / "ml" / "artifacts"
CHARTS = ROOT / "frontend" / "assets" / "charts"
ARTIFACTS.mkdir(parents=True, exist_ok=True)
CHARTS.mkdir(parents=True, exist_ok=True)

RANDOM_STATE = 42
PALETTE = {
    "ink": "#1E2A25",
    "green": "#1F4D3F",
    "coral": "#EE6A4B",
    "amber": "#E9A93B",
    "mint": "#CFE3D8",
    "cream": "#FAF6EE",
    "muted": "#7D8A84",
    "line": "#DDD6C8",
}
plt.rcParams.update(
    {
        "font.family": "DejaVu Sans",
        "figure.facecolor": PALETTE["cream"],
        "axes.facecolor": PALETTE["cream"],
        "axes.edgecolor": PALETTE["line"],
        "axes.labelcolor": PALETTE["ink"],
        "text.color": PALETTE["ink"],
        "xtick.color": PALETTE["muted"],
        "ytick.color": PALETTE["muted"],
        "axes.grid": True,
        "grid.color": PALETTE["line"],
        "grid.alpha": 0.55,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "font.size": 10.5,
        "axes.titlesize": 12.5,
        "axes.titleweight": "bold",
        "savefig.dpi": 160,
        "savefig.bbox": "tight",
    }
)


# ---------------------------------------------------------------------------
# Shared helpers
# ---------------------------------------------------------------------------
def tree_preprocessor(numeric: list[str], categorical: list[str]) -> ColumnTransformer:
    return ColumnTransformer(
        [
            ("num", "passthrough", numeric),
            ("cat", OneHotEncoder(handle_unknown="ignore", sparse_output=False), categorical),
        ]
    )


def linear_preprocessor(numeric: list[str], categorical: list[str]) -> ColumnTransformer:
    return ColumnTransformer(
        [
            ("num", StandardScaler(), numeric),
            ("cat", OneHotEncoder(handle_unknown="ignore", sparse_output=False), categorical),
        ]
    )


def calibration_bins(y_true: np.ndarray, y_prob: np.ndarray, n_bins: int = 10) -> list[dict[str, float]]:
    order = np.argsort(y_prob, kind="mergesort")
    chunks = np.array_split(order, n_bins)
    bins: list[dict[str, float]] = []
    for idx in chunks:
        if len(idx) == 0:
            continue
        bins.append(
            {
                "mean_pred": float(np.mean(y_prob[idx])),
                "frac_pos": float(np.mean(y_true[idx])),
                "count": int(len(idx)),
            }
        )
    return bins


def expected_calibration_error(bins: list[dict[str, float]], n: int) -> float:
    return float(sum(b["count"] / n * abs(b["mean_pred"] - b["frac_pos"]) for b in bins))


def classification_metrics(y_true: np.ndarray, y_prob: np.ndarray) -> dict[str, Any]:
    bins = calibration_bins(np.asarray(y_true), np.asarray(y_prob), 10)
    return {
        "auc": float(roc_auc_score(y_true, y_prob)),
        "pr_auc": float(average_precision_score(y_true, y_prob)),
        "brier": float(brier_score_loss(y_true, y_prob)),
        "log_loss": float(log_loss(y_true, y_prob)),
        "ece": expected_calibration_error(bins, len(y_true)),
        "calibration_bins": bins,
    }


def save_reliability_plot(
    bins_by_model: dict[str, list[dict[str, float]]],
    path: Path,
    title: str,
    labels: dict[str, str],
    colors: dict[str, str],
) -> None:
    fig, ax = plt.subplots(figsize=(6.4, 4.4))
    ax.plot([0, 1], [0, 1], linestyle="--", color=PALETTE["muted"], linewidth=1.2, label="Perfect calibration")
    for key, bins in bins_by_model.items():
        x = [b["mean_pred"] for b in bins]
        y = [b["frac_pos"] for b in bins]
        ax.plot(x, y, marker="o", markersize=4.5, linewidth=2.0, color=colors[key], label=labels[key])
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.set_xlabel("Predicted probability")
    ax.set_ylabel("Observed frequency")
    ax.set_title(title)
    ax.legend(frameon=False, loc="upper left", fontsize=9)
    fig.savefig(path)
    plt.close(fig)


def save_importance_plot(importance: pd.DataFrame, path: Path, title: str, color: str) -> None:
    fig, ax = plt.subplots(figsize=(6.8, 4.2))
    data = importance.sort_values("importance", ascending=True).tail(10)
    labels = [x.replace("_", " ") for x in data["feature"]]
    ax.barh(labels, data["importance"], color=color, height=0.62)
    ax.set_title(title)
    ax.set_xlabel("Permutation importance (drop in holdout score)")
    ax.grid(axis="y", visible=False)
    fig.savefig(path)
    plt.close(fig)


def top_importance(pipe: Pipeline, X: pd.DataFrame, y: np.ndarray, scoring: str, seed: int) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    idx = rng.choice(len(X), size=min(len(X), 1500), replace=False)
    sample = X.iloc[idx]
    y_sample = np.asarray(y)[idx]
    result = permutation_importance(
        pipe, sample, y_sample, scoring=scoring, n_repeats=4, random_state=seed, n_jobs=1
    )
    return (
        pd.DataFrame({"feature": X.columns, "importance": result.importances_mean})
        .sort_values("importance", ascending=False)
        .reset_index(drop=True)
    )


def latency_ms(fn, repeats: int = 200) -> float:
    for _ in range(10):
        fn()
    start = time.perf_counter()
    for _ in range(repeats):
        fn()
    return float((time.perf_counter() - start) / repeats * 1000.0)


# ---------------------------------------------------------------------------
# 1. Donor response + optimal ask model
# ---------------------------------------------------------------------------
def train_donor_model(tables: dict[str, pd.DataFrame]) -> tuple[dict[str, Any], dict[str, Any]]:
    donors = tables["donors"]
    campaigns = tables["campaigns"]
    interactions = tables["interactions"]

    train_ids, test_ids = train_test_split(
        donors["donor_id"].to_numpy(), test_size=0.2, random_state=RANDOM_STATE
    )
    train = interactions[interactions["donor_id"].isin(train_ids)].reset_index(drop=True)
    test = interactions[interactions["donor_id"].isin(test_ids)].reset_index(drop=True)

    X_train = train[DONOR_COLUMNS]
    y_train = train["responded"].to_numpy()
    X_test = test[DONOR_COLUMNS]
    y_test = test["responded"].to_numpy()

    # Flexible benchmark: calibrated histogram gradient boosting on the same features.
    base_clf = HistGradientBoostingClassifier(
        max_iter=250,
        learning_rate=0.045,
        max_leaf_nodes=15,
        min_samples_leaf=60,
        l2_regularization=3.0,
        early_stopping=True,
        validation_fraction=0.12,
        n_iter_no_change=25,
        random_state=RANDOM_STATE,
    )
    base_model = CalibratedClassifierCV(
        estimator=Pipeline([("prep", tree_preprocessor(DONOR_NUMERIC, DONOR_CATEGORICAL)), ("clf", base_clf)]),
        method="isotonic",
        cv=3,
    )
    base_model.fit(X_train, y_train)
    p_base = base_model.predict_proba(X_test)[:, 1]
    base_metrics = classification_metrics(y_test, p_base)

    # Main propensity model: L2 logistic regression. The EDA showed that the
    # ask penalty depends on giving capacity, so we engineer an explicit
    # log(ask/35) x capacity interaction and log transforms. On held-out data
    # this structured model beats the flexible tree benchmark on AUC / Brier.
    clf = Pipeline(
        [
            ("prep", linear_preprocessor(DONOR_NUMERIC, DONOR_CATEGORICAL)),
            ("clf", LogisticRegression(max_iter=3000, alpha=1.0, solver="lbfgs")),
        ]
    )
    clf.fit(X_train, y_train)
    p_model = clf.predict_proba(X_test)[:, 1]
    model_metrics = classification_metrics(y_test, p_model)

    # Conditional gift-per-ringgit ("multiplier") model, trained on responders.
    # Modelling gift / ask avoids scale extrapolation when the ask changes.
    train_pos = train[train["responded"] == 1].reset_index(drop=True)
    test_pos = test[test["responded"] == 1].reset_index(drop=True)
    train_mult = (train_pos["gift_amount"] / train_pos["ask"]).to_numpy()
    test_mult = (test_pos["gift_amount"] / test_pos["ask"]).to_numpy()
    gift_model = Pipeline(
        [
            ("prep", linear_preprocessor(DONOR_NUMERIC, DONOR_CATEGORICAL)),
            ("reg", __import__("sklearn.linear_model", fromlist=["Ridge"]).Ridge(alpha=2.0)),
        ]
    )
    gift_model.fit(train_pos[DONOR_COLUMNS], train_mult)
    from sklearn.dummy import DummyRegressor as _Dummy

    mult_dummy = _Dummy(strategy="mean").fit(train_pos[DONOR_COLUMNS], train_mult)
    m_pred = np.clip(gift_model.predict(test_pos[DONOR_COLUMNS]), 0.5, 4.0)
    m_dummy = np.clip(mult_dummy.predict(test_pos[DONOR_COLUMNS]), 0.5, 4.0)
    ask_pos = test_pos["ask"].to_numpy()
    g_true = test_pos["gift_amount"].to_numpy()
    gift_metrics = {
        "multiplier_mae": float(mean_absolute_error(test_mult, m_pred)),
        "conditional_gift_mae_rm": float(mean_absolute_error(g_true, ask_pos * m_pred)),
        "conditional_gift_rmse_rm": float(mean_squared_error(g_true, ask_pos * m_pred) ** 0.5),
        "dummy_gift_mae_rm": float(mean_absolute_error(g_true, ask_pos * m_dummy)),
        "mean_gift_rm": float(np.mean(g_true)),
    }

    # ---------------- Ask-size policy evaluation ----------------
    donor_lookup = donors.set_index("donor_id")
    campaign_lookup = campaigns.set_index("campaign_id")
    n_test = len(test)
    n_asks = len(ASKS)
    model_ev_matrix = np.zeros((n_test, n_asks))
    true_ev_matrix = np.zeros((n_test, n_asks))
    for j, ask in enumerate(ASKS):
        Xj = with_ask(X_test, ask)
        pj = clf.predict_proba(Xj)[:, 1]
        mj = np.clip(gift_model.predict(Xj), 0.5, 4.0)
        model_ev_matrix[:, j] = pj * ask * mj
    for i, row in enumerate(test.itertuples(index=False)):
        donor = donor_lookup.loc[row.donor_id]
        campaign = campaign_lookup.loc[row.campaign_id]
        channel = row.channel
        progress = float(row.progress_pct)
        for j, ask in enumerate(ASKS):
            true_ev_matrix[i, j] = donor_true_ev(donor, campaign, ask, channel, progress)

    def fixed_policy(ask_value: float) -> float:
        j = ASKS.index(ask_value)
        return float(np.mean(true_ev_matrix[:, j]) * 1000.0)

    chosen_idx = np.argmax(model_ev_matrix, axis=1)
    chosen_asks = np.array(ASKS)[chosen_idx]
    model_true_rev = float(np.mean(true_ev_matrix[np.arange(n_test), chosen_idx]) * 1000.0)
    oracle_rev = float(np.mean(np.max(true_ev_matrix, axis=1)) * 1000.0)
    fixed_revs = {str(int(a)): fixed_policy(a) for a in ASKS}
    best_fixed_ask = max(ASKS, key=lambda a: fixed_revs[str(int(a))])
    best_fixed_rev = fixed_revs[str(int(best_fixed_ask))]
    default_rev = fixed_revs[str(int(DEFAULT_ASK))]
    random_rev = float(np.mean(true_ev_matrix) * 1000.0)

    # IPS / SNIPS check on the logged, uniformly randomised holdout.
    observed_ask = test["ask"].to_numpy()
    observed_gift = test["gift_amount"].to_numpy()
    match = (chosen_asks == observed_ask).astype(float)
    weights = match / ASK_BEHAVIOUR_PROB
    if weights.sum() > 0:
        ips_snips = float(np.sum(weights * observed_gift) / np.sum(weights) * 1000.0)
    else:
        ips_snips = 0.0
    rng = np.random.default_rng(RANDOM_STATE)
    boot = []
    for _ in range(400):
        idx = rng.integers(0, n_test, n_test)
        w = weights[idx]
        denom = w.sum()
        if denom > 0:
            boot.append(float(np.sum(w * observed_gift[idx]) / denom * 1000.0))
    ips_lo, ips_hi = (float(np.percentile(boot, 2.5)), float(np.percentile(boot, 97.5))) if boot else (0.0, 0.0)

    model_ev_pred = float(np.mean(np.max(model_ev_matrix, axis=1)) * 1000.0)
    ask_dist = {str(int(a)): int(np.sum(chosen_asks == a)) for a in ASKS}

    policy_metrics = {
        "metric": "expected donation revenue per 1,000 solicitations (MYR), evaluated on held-out donors",
        "default_ask": DEFAULT_ASK,
        "default_revenue_per_1000": round(default_rev, 2),
        "model_revenue_per_1000": round(model_true_rev, 2),
        "model_predicted_ev_per_1000": round(model_ev_pred, 2),
        "lift_vs_default_pct": round((model_true_rev / default_rev - 1) * 100.0, 1),
        "best_fixed_ask": best_fixed_ask,
        "best_fixed_revenue_per_1000": round(best_fixed_rev, 2),
        "lift_vs_best_fixed_pct": round((model_true_rev / best_fixed_rev - 1) * 100.0, 1),
        "oracle_revenue_per_1000": round(oracle_rev, 2),
        "random_ask_revenue_per_1000": round(random_rev, 2),
        "fixed_revenues": {k: round(v, 2) for k, v in fixed_revs.items()},
        "ips_snips_per_1000": round(ips_snips, 2),
        "ips_snips_ci95": [round(ips_lo, 2), round(ips_hi, 2)],
        "policy_ask_distribution": ask_dist,
        "oracle_capture_pct": round(model_true_rev / oracle_rev * 100.0, 1),
    }

    # Permutation importance on propensity model (subsample).
    imp = top_importance(clf, X_test, y_test, "neg_log_loss", RANDOM_STATE)
    imp.to_csv(ARTIFACTS / "donor_feature_importance.csv", index=False)

    # Charts
    save_reliability_plot(
        {"baseline": base_metrics["calibration_bins"], "model": model_metrics["calibration_bins"]},
        CHARTS / "donor_calibration.png",
        "Donor propensity: calibration on held-out donors",
        {"baseline": "HGB benchmark", "model": "PawPulse structured model"},
        {"baseline": PALETTE["muted"], "model": PALETTE["coral"]},
    )
    fig, ax = plt.subplots(figsize=(7.0, 4.2))
    names = ["Lonely button\n(RM35 fixed)", "Best single\nfixed ask", "PawPulse\nask policy", "Oracle\nceiling"]
    values = [default_rev, best_fixed_rev, model_true_rev, oracle_rev]
    colors = [PALETTE["muted"], PALETTE["amber"], PALETTE["coral"], PALETTE["green"]]
    bars = ax.bar(names, values, color=colors, width=0.62)
    for bar, value in zip(bars, values):
        ax.text(bar.get_x() + bar.get_width() / 2, value + max(values) * 0.015, f"RM {value:,.0f}",
                ha="center", va="bottom", fontsize=10, fontweight="bold")
    ax.set_ylabel("Expected revenue per 1,000 asks (RM)")
    ax.set_title("Personalised ask amounts lift expected revenue")
    ax.set_ylim(0, max(values) * 1.18)
    ax.grid(axis="x", visible=False)
    fig.savefig(CHARTS / "donor_policy_lift.png")
    plt.close(fig)

    save_importance_plot(imp, CHARTS / "donor_importance.png", "What drives a donation response?", PALETTE["coral"])

    # Latency: batch scoring of all five asks for one donor/campaign.
    template = X_test.iloc[[0]]
    batch = pd.concat([with_ask(template, a) for a in ASKS], ignore_index=True)

    def score_batch():
        p = clf.predict_proba(batch)[:, 1]
        m = np.clip(gift_model.predict(batch), 0.5, 4.0)
        return p * batch["ask"].to_numpy() * m

    lat = latency_ms(score_batch, repeats=150)

    metrics = {
        "name": "Donor Response & Ask Optimizer",
        "version": "1.0.0",
        "task": "P(donate | donor, campaign, ask, channel) and E[gift | donate] for ask optimisation",
        "algorithm": "Structured two-part model: L2 logistic propensity (engineered log-ask x capacity interaction) + Ridge gift-multiplier regressor",
        "baseline_algorithm": "Isotonic-calibrated HistGradientBoosting propensity benchmark + mean multiplier",
        "ask_ladder_rm": ASKS,
        "n_train_rows": int(len(train)),
        "n_test_rows": int(n_test),
        "n_train_donors": int(len(train_ids)),
        "n_test_donors": int(len(test_ids)),
        "train_response_rate": float(y_train.mean()),
        "test_response_rate": float(y_test.mean()),
        "propensity": {
            "auc": round(model_metrics["auc"], 4),
            "pr_auc": round(model_metrics["pr_auc"], 4),
            "brier": round(model_metrics["brier"], 4),
            "log_loss": round(model_metrics["log_loss"], 4),
            "ece": round(model_metrics["ece"], 4),
            "baseline_auc": round(base_metrics["auc"], 4),
            "baseline_pr_auc": round(base_metrics["pr_auc"], 4),
            "baseline_brier": round(base_metrics["brier"], 4),
            "baseline_log_loss": round(base_metrics["log_loss"], 4),
            "baseline_ece": round(base_metrics["ece"], 4),
            "calibration_bins": model_metrics["calibration_bins"],
            "baseline_calibration_bins": base_metrics["calibration_bins"],
        },
        "gift": {k: round(v, 4) for k, v in gift_metrics.items()},
        "policy": policy_metrics,
        "top_features": imp.head(10).to_dict(orient="records"),
        "latency_ms": round(lat, 2),
        "n_features": len(DONOR_COLUMNS),
    }
    artifact = {
        "classifier": clf,
        "gift_regressor": gift_model,
        "baseline": base_model,
        "feature_columns": DONOR_COLUMNS,
        "numeric_features": DONOR_NUMERIC,
        "categorical_features": DONOR_CATEGORICAL,
        "asks": ASKS,
        "trained_at": datetime.now(timezone.utc).isoformat(),
    }
    return artifact, metrics


# ---------------------------------------------------------------------------
# 2. Campaign fundability model
# ---------------------------------------------------------------------------
def train_fundability_model(tables: dict[str, pd.DataFrame]) -> tuple[dict[str, Any], dict[str, Any]]:
    campaigns = tables["campaigns"].copy()
    X = pd.DataFrame(
        [make_fund_features(row) for row in campaigns.to_dict(orient="records")],
        columns=FUND_COLUMNS,
    )
    # Subgroup analysis needs raw fields aligned to X.
    campaigns = campaigns.reset_index(drop=True)
    y = campaigns["funded_14d"].to_numpy()
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, stratify=y, random_state=RANDOM_STATE
    )

    # Flexible benchmark: calibrated histogram gradient boosting.
    hgb = HistGradientBoostingClassifier(
        max_iter=300,
        learning_rate=0.05,
        max_leaf_nodes=7,
        min_samples_leaf=40,
        l2_regularization=3.0,
        early_stopping=True,
        validation_fraction=0.15,
        n_iter_no_change=25,
        random_state=RANDOM_STATE,
    )
    baseline = CalibratedClassifierCV(
        estimator=Pipeline([("prep", tree_preprocessor(FUND_NUMERIC, FUND_CATEGORICAL)), ("clf", hgb)]),
        method="isotonic",
        cv=4,
    )
    baseline.fit(X_train, y_train)
    p_base = baseline.predict_proba(X_test)[:, 1]
    base_metrics = classification_metrics(y_test, p_base)

    # Main model: strongly regularised logistic regression on log-transformed
    # and engineered features. With ~2k training campaigns and an additive
    # log-odds process, this beats the tree benchmark on AUC and Brier and
    # gives transparent, near-zero-cost counterfactual advice.
    model = Pipeline(
        [
            ("prep", linear_preprocessor(FUND_NUMERIC, FUND_CATEGORICAL)),
            ("clf", LogisticRegression(max_iter=4000, alpha=80.0, solver="lbfgs")),
        ]
    )
    model.fit(X_train, y_train)
    p_model = model.predict_proba(X_test)[:, 1]
    model_metrics = classification_metrics(y_test, p_model)

    # Subgroup error analysis.
    test_frame = X_test.copy()
    test_frame["y"] = y_test
    test_frame["p"] = p_model

    def subgroup(mask: pd.Series, label: str) -> dict[str, Any]:
        sub = test_frame[mask]
        if len(sub) == 0:
            return {"group": label, "n": 0}
        yt, yp = sub["y"].to_numpy(), sub["p"].to_numpy()
        row: dict[str, Any] = {
            "group": label,
            "n": int(len(sub)),
            "observed_rate": round(float(yt.mean()), 4),
            "mean_prediction": round(float(yp.mean()), 4),
            "calibration_gap": round(float(yp.mean() - yt.mean()), 4),
            "brier": round(float(brier_score_loss(yt, yp)), 4),
        }
        row["auc"] = round(float(roc_auc_score(yt, yp)), 4) if len(np.unique(yt)) > 1 else None
        return row

    subgroups = [
        subgroup(test_frame["species"] == "cat", "Cat campaigns"),
        subgroup(test_frame["species"] == "dog", "Dog campaigns"),
        subgroup(test_frame["goal_amount"] < 400, "Goal < RM400"),
        subgroup((test_frame["goal_amount"] >= 400) & (test_frame["goal_amount"] <= 800), "Goal RM400-800"),
        subgroup(test_frame["goal_amount"] > 800, "Goal > RM800"),
        subgroup(test_frame["shelter_verified"] == 1, "Verified rescues"),
        subgroup(test_frame["shelter_verified"] == 0, "Unverified rescues"),
    ]

    imp = top_importance(model, X_test, y_test, "neg_brier_score", RANDOM_STATE)
    imp.to_csv(ARTIFACTS / "fundability_feature_importance.csv", index=False)
    save_reliability_plot(
        {"baseline": base_metrics["calibration_bins"], "model": model_metrics["calibration_bins"]},
        CHARTS / "fund_calibration.png",
        "Campaign fundability: calibration on held-out campaigns",
        {"baseline": "HGB benchmark", "model": "PawPulse regularised logistic"},
        {"baseline": PALETTE["muted"], "model": PALETTE["green"]},
    )
    save_importance_plot(imp, CHARTS / "fund_importance.png", "What makes a campaign fully funded?", PALETTE["green"])

    lat = latency_ms(lambda: model.predict_proba(X_test.iloc[[0]]), repeats=250)
    metrics = {
        "name": "Campaign Fundability Predictor",
        "version": "1.0.0",
        "task": "P(campaign reaches its funding goal within 14 days)",
        "algorithm": "L2-regularised logistic regression (alpha=80) with engineered log-goal, log-reach and story-fit features",
        "baseline_algorithm": "Isotonic-calibrated HistGradientBoosting benchmark",
        "n_train": int(len(X_train)),
        "n_test": int(len(X_test)),
        "base_rate": round(float(y.mean()), 4),
        "auc": round(model_metrics["auc"], 4),
        "pr_auc": round(model_metrics["pr_auc"], 4),
        "brier": round(model_metrics["brier"], 4),
        "log_loss": round(model_metrics["log_loss"], 4),
        "ece": round(model_metrics["ece"], 4),
        "baseline_auc": round(base_metrics["auc"], 4),
        "baseline_pr_auc": round(base_metrics["pr_auc"], 4),
        "baseline_brier": round(base_metrics["brier"], 4),
        "baseline_log_loss": round(base_metrics["log_loss"], 4),
        "baseline_ece": round(base_metrics["ece"], 4),
        "calibration_bins": model_metrics["calibration_bins"],
        "baseline_calibration_bins": base_metrics["calibration_bins"],
        "subgroups": subgroups,
        "top_features": imp.head(10).to_dict(orient="records"),
        "latency_ms": round(lat, 2),
        "n_features": len(FUND_COLUMNS),
        "note": "Feature importance is measured by permutation on the holdout set; positives mean the feature improves Brier score.",
    }
    artifact = {
        "model": model,
        "baseline": baseline,
        "feature_columns": FUND_COLUMNS,
        "numeric_features": FUND_NUMERIC,
        "categorical_features": FUND_CATEGORICAL,
        "trained_at": datetime.now(timezone.utc).isoformat(),
    }
    return artifact, metrics


# ---------------------------------------------------------------------------
# 3. Engagement bot / abuse shield
# ---------------------------------------------------------------------------
def train_bot_model(tables: dict[str, pd.DataFrame]) -> tuple[dict[str, Any], dict[str, Any]]:
    events = tables["events"].copy()
    cols = BOT_COLUMNS
    X = events[cols].copy()
    y = events["is_bot"].to_numpy()
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, stratify=y, random_state=RANDOM_STATE
    )
    # Carve out a validation slice for cost-based threshold selection.
    X_fit, X_val, y_fit, y_val = train_test_split(
        X_train, y_train, test_size=0.2, stratify=y_train, random_state=RANDOM_STATE
    )

    c_fp = 1.25  # blocking a genuine supporter: lost RM0.50 match + RM0.75 friction
    c_fn = 3.00  # approving a bot: wasted RM0.50 + RM2.50 trust/remediation

    baseline = Pipeline(
        [
            ("prep", linear_preprocessor(BOT_NUMERIC, BOT_CATEGORICAL)),
            ("clf", LogisticRegression(max_iter=3000, alpha=1.0, solver="lbfgs")),
        ]
    )
    baseline.fit(X_train, y_train)
    p_base = baseline.predict_proba(X_test)[:, 1]
    base_metrics = classification_metrics(y_test, p_base)

    def make_model() -> CalibratedClassifierCV:
        hgb = HistGradientBoostingClassifier(
            max_iter=350,
            learning_rate=0.045,
            max_leaf_nodes=31,
            min_samples_leaf=80,
            l2_regularization=5.0,
            early_stopping=True,
            validation_fraction=0.12,
            n_iter_no_change=25,
            random_state=RANDOM_STATE,
        )
        return CalibratedClassifierCV(
            estimator=Pipeline([("prep", tree_preprocessor(BOT_NUMERIC, BOT_CATEGORICAL)), ("clf", hgb)]),
            method="isotonic",
            cv=3,
        )

    # Threshold selection on validation fold.
    val_model = make_model().fit(X_fit, y_fit)
    p_val = val_model.predict_proba(X_val)[:, 1]
    thresholds = np.round(np.arange(0.05, 0.96, 0.01), 2)
    costs = []
    for t in thresholds:
        pred = (p_val >= t).astype(int)
        fp = int(np.sum((pred == 1) & (y_val == 0)))
        fn = int(np.sum((pred == 0) & (y_val == 1)))
        costs.append(fp * c_fp + fn * c_fn)
    best_threshold = float(thresholds[int(np.argmin(costs))])

    # Final model on the full training split.
    model = make_model().fit(X_train, y_train)
    p_model = model.predict_proba(X_test)[:, 1]
    model_metrics = classification_metrics(y_test, p_model)

    def decision_stats(prob: np.ndarray, threshold: float) -> dict[str, Any]:
        pred = (prob >= threshold).astype(int)
        tn, fp, fn, tp = confusion_matrix(y_test, pred, labels=[0, 1]).ravel()
        cost = fp * c_fp + fn * c_fn
        no_filter_cost = int(np.sum(y_test == 1)) * c_fn
        return {
            "threshold": round(float(threshold), 3),
            "precision": round(float(precision_score(y_test, pred, zero_division=0)), 4),
            "recall": round(float(recall_score(y_test, pred, zero_division=0)), 4),
            "f1": round(float(f1_score(y_test, pred, zero_division=0)), 4),
            "tp": int(tp), "fp": int(fp), "fn": int(fn), "tn": int(tn),
            "bots_blocked_pct": round(float(tp / max(tp + fn, 1) * 100), 2),
            "genuine_blocked_pct": round(float(fp / max(fp + tn, 1) * 100), 2),
            "shield_cost_per_10k_rm": round(cost / len(y_test) * 10000, 2),
            "no_filter_cost_per_10k_rm": round(no_filter_cost / len(y_test) * 10000, 2),
            "cost_saved_pct": round((1 - cost / max(no_filter_cost, 1e-9)) * 100, 2),
            "confusion_matrix": {"tn": int(tn), "fp": int(fp), "fn": int(fn), "tp": int(tp)},
        }

    chosen_stats = decision_stats(p_model, best_threshold)
    default_stats = decision_stats(p_model, 0.5)

    imp = top_importance(model, X_test, y_test, "neg_brier_score", RANDOM_STATE)
    imp.to_csv(ARTIFACTS / "bot_feature_importance.csv", index=False)
    save_reliability_plot(
        {"baseline": base_metrics["calibration_bins"], "model": model_metrics["calibration_bins"]},
        CHARTS / "bot_calibration.png",
        "Engagement shield: calibration on held-out events",
        {"baseline": "Logistic baseline", "model": "PawPulse calibrated HGB"},
        {"baseline": PALETTE["muted"], "model": PALETTE["amber"]},
    )

    fig, axes = plt.subplots(1, 2, figsize=(10.2, 4.0))
    for name, prob, color, label in [
        ("logistic", p_base, PALETTE["muted"], f"Logistic (PR-AUC {base_metrics['pr_auc']:.3f})"),
        ("pawpulse", p_model, PALETTE["amber"], f"PawPulse HGB (PR-AUC {model_metrics['pr_auc']:.3f})"),
    ]:
        prec, rec, _ = precision_recall_curve(y_test, prob)
        axes[0].plot(rec, prec, color=color, linewidth=2.0, label=label)
    axes[0].axhline(float(y_test.mean()), color=PALETTE["ink"], linestyle=":", linewidth=1.0, label="Prevalence")
    axes[0].set_xlabel("Recall (bots caught)")
    axes[0].set_ylabel("Precision (blocked events that are bots)")
    axes[0].set_title("Precision-recall curve")
    axes[0].legend(frameon=False, fontsize=8.5, loc="lower left")
    fpr_b, tpr_b, _ = roc_curve(y_test, p_base)
    fpr_m, tpr_m, _ = roc_curve(y_test, p_model)
    axes[1].plot(fpr_b, tpr_b, color=PALETTE["muted"], linewidth=1.8, label=f"Logistic (AUC {base_metrics['auc']:.3f})")
    axes[1].plot(fpr_m, tpr_m, color=PALETTE["amber"], linewidth=2.2, label=f"PawPulse HGB (AUC {model_metrics['auc']:.3f})")
    axes[1].plot([0, 1], [0, 1], linestyle="--", color=PALETTE["muted"], linewidth=1.0)
    axes[1].set_xlabel("False positive rate")
    axes[1].set_ylabel("True positive rate")
    axes[1].set_title("ROC curve")
    axes[1].legend(frameon=False, fontsize=8.5, loc="lower right")
    fig.tight_layout()
    fig.savefig(CHARTS / "bot_curves.png")
    plt.close(fig)

    save_importance_plot(imp, CHARTS / "bot_importance.png", "What gives a bot away?", PALETTE["amber"])

    # Threshold sweep cost curve for notebook/app.
    sweep = []
    for t in thresholds[::2]:
        pred = (p_model >= t).astype(int)
        fp = int(np.sum((pred == 1) & (y_test == 0)))
        fn = int(np.sum((pred == 0) & (y_test == 1)))
        sweep.append({"threshold": float(t), "cost_per_10k": round((fp * c_fp + fn * c_fn) / len(y_test) * 10000, 2)})

    lat = latency_ms(lambda: model.predict_proba(X_test.iloc[[0]]), repeats=250)
    metrics = {
        "name": "Engagement Trust Shield",
        "version": "1.0.0",
        "task": "P(community engagement event is automated / abusive)",
        "algorithm": "Isotonic-calibrated HistGradientBoosting classifier",
        "baseline_algorithm": "L2 logistic regression",
        "n_train": int(len(X_train)),
        "n_test": int(len(X_test)),
        "bot_prevalence": round(float(y.mean()), 4),
        "auc": round(model_metrics["auc"], 4),
        "pr_auc": round(model_metrics["pr_auc"], 4),
        "brier": round(model_metrics["brier"], 4),
        "log_loss": round(model_metrics["log_loss"], 4),
        "ece": round(model_metrics["ece"], 4),
        "baseline_auc": round(base_metrics["auc"], 4),
        "baseline_pr_auc": round(base_metrics["pr_auc"], 4),
        "baseline_brier": round(base_metrics["brier"], 4),
        "baseline_log_loss": round(base_metrics["log_loss"], 4),
        "baseline_ece": round(base_metrics["ece"], 4),
        "calibration_bins": model_metrics["calibration_bins"],
        "cost_model": {
            "cost_false_positive_rm": c_fp,
            "cost_false_negative_rm": c_fn,
            "note": "FP = genuine supporter blocked (lost RM0.50 match + RM0.75 friction); FN = bot approved (RM0.50 wasted reward + RM2.50 trust remediation).",
        },
        "operating_threshold": best_threshold,
        "at_operating_threshold": chosen_stats,
        "at_default_threshold_0_5": default_stats,
        "threshold_sweep": sweep,
        "top_features": imp.head(10).to_dict(orient="records"),
        "latency_ms": round(lat, 2),
        "n_features": len(BOT_COLUMNS),
    }
    artifact = {
        "model": model,
        "baseline": baseline,
        "threshold": best_threshold,
        "feature_columns": BOT_COLUMNS,
        "numeric_features": BOT_NUMERIC,
        "categorical_features": BOT_CATEGORICAL,
        "cost_fp": c_fp,
        "cost_fn": c_fn,
        "trained_at": datetime.now(timezone.utc).isoformat(),
    }
    return artifact, metrics


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main() -> None:
    t0 = time.perf_counter()
    print("[1/4] Simulating documented synthetic data ...")
    tables = build_training_tables()
    for name, df in tables.items():
        print(f"      {name:13s} {df.shape}")

    print("[2/4] Training donor response + optimal ask model ...")
    donor_artifact, donor_metrics = train_donor_model(tables)
    print(f"      AUC {donor_metrics['propensity']['auc']} | Brier {donor_metrics['propensity']['brier']} | "
          f"policy lift {donor_metrics['policy']['lift_vs_default_pct']}% vs RM35 default | "
          f"{donor_metrics['latency_ms']} ms")

    print("[3/4] Training campaign fundability model ...")
    fund_artifact, fund_metrics = train_fundability_model(tables)
    print(f"      AUC {fund_metrics['auc']} | Brier {fund_metrics['brier']} | "
          f"baseline AUC {fund_metrics['baseline_auc']} | {fund_metrics['latency_ms']} ms")

    print("[4/4] Training engagement trust shield ...")
    bot_artifact, bot_metrics = train_bot_model(tables)
    op = bot_metrics["at_operating_threshold"]
    print(f"      AUC {bot_metrics['auc']} | PR-AUC {bot_metrics['pr_auc']} | threshold {op['threshold']} | "
          f"bots blocked {op['bots_blocked_pct']}% | cost saved {op['cost_saved_pct']}% | {bot_metrics['latency_ms']} ms")

    joblib.dump(donor_artifact, ARTIFACTS / "donor_model.joblib", compress=3)
    joblib.dump(fund_artifact, ARTIFACTS / "fundability_model.joblib", compress=3)
    joblib.dump(bot_artifact, ARTIFACTS / "bot_model.joblib", compress=3)

    sizes = {
        "donor_model_kb": round((ARTIFACTS / "donor_model.joblib").stat().st_size / 1024, 1),
        "fundability_model_kb": round((ARTIFACTS / "fundability_model.joblib").stat().st_size / 1024, 1),
        "bot_model_kb": round((ARTIFACTS / "bot_model.joblib").stat().st_size / 1024, 1),
    }
    sizes["total_models_kb"] = round(sum(sizes.values()), 1)

    full = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "brand": "PawPulse AI",
        "data": {
            "source": "Documented synthetic behavioural simulator (ml/simulate.py); no live PetFinder.my scraping.",
            "simulator_seed": 42,
            "n_donors": int(len(tables["donors"])),
            "n_historical_campaigns": int(len(tables["campaigns"])),
            "n_donor_solicitations": int(len(tables["interactions"])),
            "n_engagement_events": int(len(tables["events"])),
            "ask_randomisation": "Uniform over RM10/25/35/50/100 (behaviour policy p=0.20)",
        },
        "sizes": sizes,
        "donor_model": donor_metrics,
        "fundability_model": fund_metrics,
        "bot_model": bot_metrics,
        "training_seconds": round(time.perf_counter() - t0, 2),
    }
    (ARTIFACTS / "metrics.json").write_text(json.dumps(full, indent=2), encoding="utf-8")
    print(f"Done in {full['training_seconds']}s. Artifacts written to {ARTIFACTS}")
    print("Model sizes (KB):", sizes)


if __name__ == "__main__":
    main()
