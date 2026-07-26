from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
from typing import Any, Callable, Iterable

import joblib
import numpy as np
import pandas as pd
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    brier_score_loss,
    precision_score,
    recall_score,
)
from sklearn.pipeline import make_pipeline
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import StandardScaler


MODEL_VERSION = "probabilistic-trend-v1.0"
FEATURE_VERSION = "point-in-time-features-v1.0"
LABEL_VERSION = "safe-wave-labels-v1.0"
TARGETS = {
    "safe_m1": (0.20, 26),
    "m2": (0.35, 52),
    "m3": (0.50, 78),
}

MODEL_FEATURES = [
    "return_1w",
    "return_4w",
    "return_8w",
    "return_13w",
    "return_26w",
    "return_52w",
    "ewma_vol_13w",
    "ewma_vol_26w",
    "downside_vol_13w",
    "semivariance_13w",
    "max_drawdown_26w",
    "ulcer_index_13w",
    "var_95_26w",
    "expected_shortfall_95_26w",
    "skew_26w",
    "kurtosis_26w",
    "autocorrelation_13w",
    "nav_to_ma13",
    "nav_to_ma26",
    "ma13_slope_4w",
    "ma26_slope_4w",
    "distance_13w_high",
    "distance_52w_high",
    "positive_week_ratio_13w",
    "category_excess_13w",
    "category_rank_13w",
    "market_excess_13w",
    "alpha_26w",
    "beta_26w",
    "tracking_error_26w",
    "information_ratio_26w",
    "market_return_13w",
    "market_volatility_13w",
    "observed_weeks_52",
    "scale_change_13w",
    "manager_tenure_weeks",
    "manager_changed_13w",
    "subscription_open",
    "redemption_open",
    "category_code",
]


@dataclass(frozen=True)
class DatasetSplit:
    train: pd.DataFrame
    calibration: pd.DataFrame
    holdout: pd.DataFrame
    train_end: pd.Timestamp
    calibration_start: pd.Timestamp
    holdout_start: pd.Timestamp


class ProbabilityCalibrator:
    def __init__(self, method: str) -> None:
        self.method = method
        self.model: LogisticRegression | IsotonicRegression | None = None

    def fit(self, probability: np.ndarray, target: np.ndarray) -> "ProbabilityCalibrator":
        probability = np.asarray(probability, dtype=float).clip(1e-6, 1 - 1e-6)
        if self.method == "isotonic":
            model = IsotonicRegression(out_of_bounds="clip")
            model.fit(probability, target)
        else:
            model = LogisticRegression(C=1.0, solver="lbfgs")
            model.fit(_logit(probability).reshape(-1, 1), target)
        self.model = model
        return self

    def predict(self, probability: np.ndarray) -> np.ndarray:
        if self.model is None:
            raise RuntimeError("probability calibrator has not been fitted")
        probability = np.asarray(probability, dtype=float).clip(1e-6, 1 - 1e-6)
        if self.method == "isotonic":
            return np.asarray(self.model.predict(probability), dtype=float)
        return np.asarray(
            self.model.predict_proba(_logit(probability).reshape(-1, 1))[:, 1],
            dtype=float,
        )


@dataclass
class CalibratedModel:
    estimator: Any
    calibrator: ProbabilityCalibrator

    def predict_proba(self, features: pd.DataFrame) -> np.ndarray:
        raw = self.estimator.predict_proba(features)[:, 1]
        return self.calibrator.predict(raw)


@dataclass
class ModelBundle:
    model_version: str
    feature_version: str
    trained_through: str
    feature_names: list[str]
    category_mapping: dict[str, int]
    models: dict[str, CalibratedModel]
    baseline: Any
    thresholds: dict[str, float]
    metrics: dict[str, Any]
    promotion_eligible: bool


def calculate_point_in_time_features(
    nav: pd.DataFrame,
    metadata: pd.DataFrame | None = None,
    progress_callback: Callable[[int, int], None] | None = None,
) -> pd.DataFrame:
    """Build weekly features using only observations available at each week."""
    if nav.empty:
        return pd.DataFrame()
    required = {"fund_id", "nav_date", "adjusted_nav"}
    missing = required.difference(nav.columns)
    if missing:
        raise ValueError(f"NAV input missing columns: {sorted(missing)}")

    source = nav.copy()
    source["nav_date"] = pd.to_datetime(source["nav_date"]).astype("datetime64[ns]")
    source["adjusted_nav"] = pd.to_numeric(source["adjusted_nav"], errors="coerce")
    source = source.dropna(subset=["nav_date", "adjusted_nav"])
    frames: list[pd.DataFrame] = []
    identity_columns = [column for column in ("fund_code", "category") if column in source]
    grouped = source.groupby("fund_id", sort=False)
    total_funds = int(source["fund_id"].nunique())
    progress_interval = max(total_funds // 20, 1)
    for processed_funds, (fund_id, group) in enumerate(grouped, start=1):
        identity = {column: group.iloc[-1][column] for column in identity_columns}
        weekly = (
            group.sort_values("nav_date")
            .drop_duplicates("nav_date", keep="last")
            .assign(last_nav_date=lambda value: value["nav_date"])
            .set_index("nav_date")[["adjusted_nav", "last_nav_date"]]
            .resample("W-FRI")
            .agg({"adjusted_nav": "last", "last_nav_date": "max"})
            .dropna(subset=["adjusted_nav"])
            .rename_axis("week_date")
            .reset_index()
        )
        weekly["fund_id"] = int(fund_id)
        for column, value in identity.items():
            weekly[column] = value
        weekly = _fund_features(weekly)
        frames.append(weekly)
        if progress_callback and (
            processed_funds == total_funds or processed_funds % progress_interval == 0
        ):
            progress_callback(processed_funds, total_funds)

    result = pd.concat(frames, ignore_index=True)
    result["information_cutoff"] = result["week_date"] + pd.Timedelta(days=1)
    result["is_latest_feature"] = result["week_date"].eq(
        result.groupby("fund_id")["week_date"].transform("max")
    )
    result["dataset_through"] = result["week_date"].max()
    if "category" not in result:
        result["category"] = "UNKNOWN"
    result["category"] = result["category"].fillna("UNKNOWN").astype(str)
    result = _relative_features(result)
    result = _merge_point_in_time_metadata(result, metadata)
    result["feature_version"] = FEATURE_VERSION
    return result.sort_values(["week_date", "fund_id"]).reset_index(drop=True)


def _fund_features(weekly: pd.DataFrame) -> pd.DataFrame:
    nav = weekly["adjusted_nav"].astype(float)
    returns = nav.pct_change(fill_method=None)
    weekly["return_1w"] = returns
    for horizon in (4, 8, 13, 26, 52):
        weekly[f"return_{horizon}w"] = nav.pct_change(horizon, fill_method=None)
    weekly["ewma_vol_13w"] = returns.ewm(span=13, min_periods=8).std() * np.sqrt(52)
    weekly["ewma_vol_26w"] = returns.ewm(span=26, min_periods=13).std() * np.sqrt(52)
    downside = returns.clip(upper=0)
    weekly["downside_vol_13w"] = downside.rolling(13).std() * np.sqrt(52)
    weekly["semivariance_13w"] = downside.pow(2).rolling(13).mean()
    weekly["max_drawdown_26w"] = nav.rolling(26).apply(_window_max_drawdown, raw=True)
    drawdown = nav / nav.cummax() - 1.0
    weekly["ulcer_index_13w"] = drawdown.pow(2).rolling(13).mean().pow(0.5)
    weekly["var_95_26w"] = returns.rolling(26).quantile(0.05)
    weekly["expected_shortfall_95_26w"] = returns.rolling(26).apply(
        _expected_shortfall, raw=True
    )
    weekly["skew_26w"] = returns.rolling(26).skew()
    weekly["kurtosis_26w"] = returns.rolling(26).kurt()
    weekly["autocorrelation_13w"] = returns.rolling(13).apply(_lag_one_corr, raw=True)
    ma13 = nav.rolling(13).mean()
    ma26 = nav.rolling(26).mean()
    weekly["nav_to_ma13"] = nav / ma13 - 1.0
    weekly["nav_to_ma26"] = nav / ma26 - 1.0
    weekly["ma13_slope_4w"] = ma13.pct_change(4, fill_method=None)
    weekly["ma26_slope_4w"] = ma26.pct_change(4, fill_method=None)
    weekly["distance_13w_high"] = nav / nav.rolling(13).max() - 1.0
    weekly["distance_52w_high"] = nav / nav.rolling(52).max() - 1.0
    weekly["positive_week_ratio_13w"] = returns.gt(0).rolling(13).mean()
    weekly["observed_weeks_52"] = nav.notna().rolling(52).sum()
    return weekly


def _relative_features(frame: pd.DataFrame) -> pd.DataFrame:
    frame = frame.copy()
    by_week_category = frame.groupby(["week_date", "category"], observed=True)
    frame["category_return_1w"] = by_week_category["return_1w"].transform("median")
    frame["category_return_13w"] = by_week_category["return_13w"].transform("median")
    frame["category_excess_13w"] = frame["return_13w"] - frame["category_return_13w"]
    frame["category_rank_13w"] = by_week_category["return_13w"].rank(pct=True)
    by_week = frame.groupby("week_date")
    frame["market_return_1w"] = by_week["return_1w"].transform("median")
    frame["market_return_13w"] = by_week["return_13w"].transform("median")
    frame["market_excess_13w"] = frame["return_13w"] - frame["market_return_13w"]
    market_vol = (
        frame[["week_date", "market_return_1w"]]
        .drop_duplicates("week_date")
        .sort_values("week_date")
    )
    market_vol["market_volatility_13w"] = (
        market_vol["market_return_1w"].rolling(13).std() * np.sqrt(52)
    )
    frame = frame.merge(
        market_vol[["week_date", "market_volatility_13w"]], on="week_date", how="left"
    )
    relative_frames: list[pd.DataFrame] = []
    for _, group in frame.groupby("fund_id", sort=False):
        group = group.sort_values("week_date").copy()
        fund_return = group["return_1w"]
        benchmark = group["category_return_1w"]
        excess = fund_return - benchmark
        covariance = fund_return.rolling(26).cov(benchmark)
        variance = benchmark.rolling(26).var().replace(0, np.nan)
        group["beta_26w"] = covariance / variance
        group["alpha_26w"] = excess.rolling(26).mean() * 52
        group["tracking_error_26w"] = excess.rolling(26).std() * np.sqrt(52)
        group["information_ratio_26w"] = group["alpha_26w"] / group[
            "tracking_error_26w"
        ].replace(0, np.nan)
        relative_frames.append(group)
    return pd.concat(relative_frames, ignore_index=True)


def _merge_point_in_time_metadata(
    features: pd.DataFrame, metadata: pd.DataFrame | None
) -> pd.DataFrame:
    defaults = {
        "scale_change_13w": np.nan,
        "manager_tenure_weeks": np.nan,
        "manager_changed_13w": 0.0,
        "subscription_open": np.nan,
        "redemption_open": np.nan,
        "metadata_observation_date": pd.NaT,
    }
    if metadata is None or metadata.empty:
        return features.assign(**defaults)
    meta = metadata.copy()
    date_column = "observation_date" if "observation_date" in meta else "observed_at"
    meta[date_column] = pd.to_datetime(meta[date_column]).astype("datetime64[ns]")
    result: list[pd.DataFrame] = []
    for fund_id, group in features.groupby("fund_id", sort=False):
        fund_meta = meta[meta["fund_id"] == fund_id].sort_values(date_column).copy()
        current = group.sort_values("week_date").copy()
        current["information_cutoff"] = pd.to_datetime(
            current["information_cutoff"]
        ).astype("datetime64[ns]")
        if fund_meta.empty:
            result.append(current.assign(**defaults))
            continue
        fund_meta["metadata_observation_date"] = fund_meta[date_column]
        merged = pd.merge_asof(
            current,
            fund_meta,
            left_on="information_cutoff",
            right_on=date_column,
            by="fund_id",
            direction="backward",
            suffixes=("", "_metadata"),
        )
        scale = pd.to_numeric(merged.get("scale_cny"), errors="coerce")
        merged["scale_change_13w"] = scale.pct_change(13, fill_method=None)
        manager = merged.get("fund_manager", pd.Series(index=merged.index, dtype=object))
        changed = manager.ne(manager.shift()) & manager.notna() & manager.shift().notna()
        merged["manager_changed_13w"] = changed.rolling(13, min_periods=1).max().astype(float)
        started = manager.notna() & manager.shift().isna()
        change_date = merged["week_date"].where(changed | started).ffill()
        merged["manager_tenure_weeks"] = (
            merged["week_date"] - change_date
        ).dt.days / 7.0
        subscription = merged.get(
            "subscription_status", pd.Series(index=merged.index, dtype=object)
        )
        redemption = merged.get(
            "redemption_status", pd.Series(index=merged.index, dtype=object)
        )
        merged["subscription_open"] = subscription.map(_is_open)
        merged["redemption_open"] = redemption.map(_is_open)
        result.append(merged)
    return pd.concat(result, ignore_index=True)


def attach_point_in_time_eligibility(
    features: pd.DataFrame, eligibility: pd.DataFrame | None
) -> pd.DataFrame:
    result = features.copy()
    if eligibility is None or eligibility.empty:
        result["eligible"] = False
        result["eligibility_known"] = False
        return result
    source = eligibility.copy()
    source["evaluation_date"] = pd.to_datetime(source["evaluation_date"]).astype(
        "datetime64[ns]"
    )
    frames: list[pd.DataFrame] = []
    for fund_id, group in result.groupby("fund_id", sort=False):
        history = source[source["fund_id"] == fund_id].sort_values("evaluation_date")
        current = group.sort_values("week_date").copy()
        current["information_cutoff"] = pd.to_datetime(
            current["information_cutoff"]
        ).astype("datetime64[ns]")
        if history.empty:
            frames.append(current.assign(eligible=False, eligibility_known=False))
            continue
        merged = pd.merge_asof(
            current,
            history[["fund_id", "evaluation_date", "eligible"]],
            left_on="information_cutoff",
            right_on="evaluation_date",
            by="fund_id",
            direction="backward",
        )
        merged["eligibility_known"] = merged["evaluation_date"].notna()
        merged["eligible"] = merged["eligible"].fillna(False).astype(bool)
        frames.append(merged)
    return pd.concat(frames, ignore_index=True)


def audit_feature_rows(frame: pd.DataFrame) -> pd.DataFrame:
    audited = frame.copy()
    reasons: list[list[str]] = []
    for _, row in audited.iterrows():
        failures: list[str] = []
        if not np.isfinite(row.get("adjusted_nav", np.nan)) or row["adjusted_nav"] <= 0:
            failures.append("invalid_adjusted_nav")
        observed_weeks = row.get("observed_weeks_52", np.nan)
        if pd.isna(observed_weeks) or float(observed_weeks) < 45:
            failures.append("insufficient_weekly_history")
        if abs(row.get("return_1w", 0) or 0) > 0.50:
            failures.append("suspicious_weekly_jump")
        observed = row.get("metadata_observation_date")
        if pd.notna(observed) and pd.Timestamp(observed) > pd.Timestamp(row["information_cutoff"]):
            failures.append("future_metadata_leakage")
        if bool(row.get("is_latest_feature", False)):
            last_nav = pd.Timestamp(row.get("last_nav_date"))
            dataset_through = pd.Timestamp(row.get("dataset_through"))
            if pd.notna(last_nav) and (dataset_through - last_nav).days > 10:
                failures.append("latest_nav_stale")
        if "eligibility_known" in row and not bool(row["eligibility_known"]):
            failures.append("eligibility_not_known_at_prediction_time")
        if "eligible" in row and not bool(row["eligible"]):
            failures.append("not_eligible_at_prediction_time")
        reasons.append(failures)
    audited["audit_reasons"] = reasons
    audited["audit_passed"] = [not value for value in reasons]
    return audited


def generate_forward_labels(features: pd.DataFrame) -> pd.DataFrame:
    """Generate path-dependent labels without filling immature rows as failures."""
    rows: list[dict[str, Any]] = []
    for fund_id, group in features.groupby("fund_id", sort=False):
        group = group.sort_values("week_date").reset_index(drop=True)
        nav = group["adjusted_nav"].astype(float).to_numpy()
        dates = pd.to_datetime(group["week_date"]).to_numpy()
        for index, base_nav in enumerate(nav):
            row: dict[str, Any] = {
                "fund_id": int(fund_id),
                "week_date": pd.Timestamp(dates[index]),
                "label_version": LABEL_VERSION,
            }
            for name, (target, horizon) in TARGETS.items():
                mature = index + horizon < len(nav)
                row[f"{name}_mature"] = mature
                if not mature:
                    row[name] = None
                    if name == "safe_m1":
                        row["target_weeks_m1"] = None
                        row["drawdown_12_before_m1"] = None
                    continue
                path = nav[index : index + horizon + 1]
                gains = path / base_nav - 1.0
                hits = np.flatnonzero(gains >= target)
                hit_week = int(hits[0]) if len(hits) else None
                reached = hit_week is not None
                if name == "safe_m1":
                    evaluated_path = path[: hit_week + 1] if reached else path
                    drawdowns = evaluated_path / np.maximum.accumulate(evaluated_path) - 1.0
                    adverse = bool(drawdowns.min() <= -0.12)
                    safe = bool(reached and hit_week >= 4 and not adverse)
                    row[name] = safe
                    row["target_weeks_m1"] = hit_week
                    row["drawdown_12_before_m1"] = adverse
                else:
                    row[name] = reached
            rows.append(row)
    return pd.DataFrame(rows)


def chronological_split(
    dataset: pd.DataFrame,
    purge_weeks: int = 26,
    calibration_fraction: float = 0.15,
    holdout_fraction: float = 0.20,
) -> DatasetSplit:
    dates = pd.Index(pd.to_datetime(dataset["week_date"]).drop_duplicates().sort_values())
    if len(dates) < 20:
        raise ValueError("at least 20 distinct weeks are required for chronological splitting")
    calibration_index = max(1, int(len(dates) * (1 - holdout_fraction - calibration_fraction)))
    holdout_index = max(calibration_index + 1, int(len(dates) * (1 - holdout_fraction)))
    calibration_start = dates[calibration_index]
    holdout_start = dates[holdout_index]
    purge = pd.Timedelta(weeks=purge_weeks)
    week = pd.to_datetime(dataset["week_date"])
    train = dataset[week < calibration_start - purge].copy()
    calibration = dataset[(week >= calibration_start) & (week < holdout_start - purge)].copy()
    holdout = dataset[week >= holdout_start].copy()
    if min(len(train), len(calibration), len(holdout)) == 0:
        raise ValueError("history is too short after applying the label purge window")
    return DatasetSplit(
        train=train,
        calibration=calibration,
        holdout=holdout,
        train_end=pd.to_datetime(train["week_date"]).max(),
        calibration_start=pd.Timestamp(calibration_start),
        holdout_start=pd.Timestamp(holdout_start),
    )


def train_model_bundle(
    dataset: pd.DataFrame,
    minimum_positive_samples: int = 200,
    random_state: int = 42,
) -> ModelBundle:
    from lightgbm import LGBMClassifier

    training = dataset[
        dataset["audit_passed"].astype(bool)
        & dataset["safe_m1_mature"].astype(bool)
        & dataset["safe_m1"].notna()
    ].copy()
    positives = int(training["safe_m1"].astype(bool).sum())
    if positives < minimum_positive_samples:
        raise ValueError(
            f"safe_m1 has only {positives} mature positive samples; "
            f"at least {minimum_positive_samples} are required"
        )
    mapping = {
        value: index
        for index, value in enumerate(sorted(training["category"].fillna("UNKNOWN").unique()))
    }
    training["category_code"] = training["category"].fillna("UNKNOWN").map(mapping).fillna(-1)
    split = chronological_split(training, purge_weeks=26)
    try:
        long_horizon_split = chronological_split(training, purge_weeks=78)
    except ValueError:
        long_horizon_split = None
    models: dict[str, CalibratedModel] = {}
    target_columns = {
        "safe_m1": "safe_m1",
        "drawdown12": "drawdown_12_before_m1",
        "m2": "m2",
        "m3": "m3",
    }
    for name, target in target_columns.items():
        target_split = long_horizon_split if name in {"m2", "m3"} else split
        if target_split is None:
            continue
        train_rows = target_split.train[target_split.train[target].notna()]
        calibration_rows = target_split.calibration[target_split.calibration[target].notna()]
        if train_rows[target].nunique() < 2 or calibration_rows[target].nunique() < 2:
            continue
        estimator = LGBMClassifier(
            objective="binary",
            n_estimators=350,
            learning_rate=0.03,
            num_leaves=15,
            max_depth=5,
            min_child_samples=40,
            subsample=0.8,
            colsample_bytree=0.8,
            reg_alpha=0.5,
            reg_lambda=1.0,
            class_weight="balanced",
            random_state=random_state,
            n_jobs=-1,
            verbosity=-1,
        )
        estimator.fit(train_rows[MODEL_FEATURES], train_rows[target].astype(int))
        raw = estimator.predict_proba(calibration_rows[MODEL_FEATURES])[:, 1]
        method = "isotonic" if len(calibration_rows) >= 1000 else "sigmoid"
        calibrator = ProbabilityCalibrator(method).fit(
            raw, calibration_rows[target].astype(int).to_numpy()
        )
        models[name] = CalibratedModel(estimator, calibrator)

    if "safe_m1" not in models or "drawdown12" not in models:
        raise ValueError("training and calibration windows require both classes for success and risk")
    baseline = make_pipeline(
        SimpleImputer(strategy="median"),
        StandardScaler(),
        LogisticRegression(C=0.3, class_weight="balanced", max_iter=2000),
    )
    baseline.fit(split.train[MODEL_FEATURES], split.train["safe_m1"].astype(int))
    calibration_probability = models["safe_m1"].predict_proba(split.calibration[MODEL_FEATURES])
    calibration_risk = models["drawdown12"].predict_proba(split.calibration[MODEL_FEATURES])
    thresholds = select_thresholds(
        split.calibration, calibration_probability, calibration_risk
    )
    holdout = split.holdout.copy()
    success_probability = models["safe_m1"].predict_proba(holdout[MODEL_FEATURES])
    risk_probability = models["drawdown12"].predict_proba(holdout[MODEL_FEATURES])
    baseline_probability = baseline.predict_proba(holdout[MODEL_FEATURES])[:, 1]
    metrics = evaluate_holdout(
        holdout, success_probability, risk_probability, baseline_probability, thresholds
    )
    promotion = _promotion_gate(metrics, positives)
    return ModelBundle(
        model_version=f"{MODEL_VERSION}-{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}",
        feature_version=FEATURE_VERSION,
        trained_through=split.train_end.date().isoformat(),
        feature_names=list(MODEL_FEATURES),
        category_mapping=mapping,
        models=models,
        baseline=baseline,
        thresholds=thresholds,
        metrics=metrics,
        promotion_eligible=promotion,
    )


def select_thresholds(
    calibration: pd.DataFrame,
    probability: np.ndarray,
    risk_probability: np.ndarray,
) -> dict[str, float]:
    target = calibration["safe_m1"].astype(bool).to_numpy()
    risk_target = calibration["drawdown_12_before_m1"].astype(bool).to_numpy()
    risk_candidates: list[tuple[float, float]] = []
    for threshold in np.arange(0.20, 0.91, 0.01):
        risk_signal = risk_probability >= threshold
        precision = precision_score(risk_target, risk_signal, zero_division=0)
        recall = recall_score(risk_target, risk_signal, zero_division=0)
        f2 = 5 * precision * recall / (4 * precision + recall) if precision + recall else 0
        risk_candidates.append((f2, float(threshold)))
    risk_exit = max(risk_candidates, default=(0.0, 0.75))[1]
    risk_watch = max(0.10, risk_exit * 0.67)
    rule_signal = calibration.get("rule_state", pd.Series("OUTSIDE", index=calibration.index)).isin(
        ["CONFIRMED", "HOLDING"]
    ).to_numpy()
    baseline_recall = recall_score(target, rule_signal, zero_division=0)
    baseline_count = max(int(rule_signal.sum()), 1)
    candidates: list[tuple[float, float, float]] = []
    for threshold in np.arange(0.20, 0.91, 0.01):
        signal = (probability >= threshold) & (risk_probability < risk_watch)
        recall = recall_score(target, signal, zero_division=0)
        count = int(signal.sum())
        if recall >= baseline_recall * 0.80 and count >= max(1, int(baseline_count * 0.50)):
            precision = precision_score(target, signal, zero_division=0)
            candidates.append((precision, recall, float(threshold)))
    confirm = max(candidates, default=(0.0, 0.0, 0.60))[2]
    return {
        "success_confirm": round(confirm, 4),
        "success_preparing": round(max(0.10, confirm * 0.75), 4),
        "success_hold": round(max(0.08, confirm * 0.65), 4),
        "success_exit": round(max(0.05, confirm * 0.35), 4),
        "risk_watch": round(risk_watch, 4),
        "risk_exit": round(risk_exit, 4),
    }


def score_features(bundle: ModelBundle, features: pd.DataFrame) -> pd.DataFrame:
    scored = features.copy()
    scored["category_code"] = (
        scored["category"].fillna("UNKNOWN").map(bundle.category_mapping).fillna(-1)
    )
    matrix = scored[bundle.feature_names]
    scored["safe_m1_probability"] = bundle.models["safe_m1"].predict_proba(matrix)
    scored["drawdown_12_probability"] = bundle.models["drawdown12"].predict_proba(matrix)
    for name in ("m2", "m3"):
        scored[f"{name}_probability"] = (
            bundle.models[name].predict_proba(matrix) if name in bundle.models else np.nan
        )
    contributions = bundle.models["safe_m1"].estimator.predict(
        matrix, pred_contrib=True, validate_features=True
    )
    scored["top_drivers"] = [
        _top_drivers(bundle.feature_names, values) for values in np.asarray(contributions)
    ]
    scored["model_version"] = bundle.model_version
    return apply_probability_state_machine(scored, bundle.thresholds)


def apply_probability_state_machine(
    scored: pd.DataFrame, thresholds: dict[str, float]
) -> pd.DataFrame:
    frames: list[pd.DataFrame] = []
    for _, group in scored.groupby("fund_id", sort=False):
        current = group.sort_values("week_date").copy()
        previous = "OUTSIDE"
        preparing_streak = 0
        weak_streak = 0
        states: list[str] = []
        reasons: list[str] = []
        for _, row in current.iterrows():
            success = float(row["safe_m1_probability"])
            risk = float(row["drawdown_12_probability"])
            active = previous in {"CONFIRMED", "HOLDING", "COOLING"}
            hard_reason = _hard_exit_reason(row)
            weak_streak = weak_streak + 1 if success < thresholds["success_exit"] else 0
            if active and (hard_reason or risk >= thresholds["risk_exit"] or weak_streak >= 2):
                state = "EVENT_EXIT" if hard_reason and hard_reason.startswith("事件") else "EXITED"
                reason = hard_reason or "模型失败概率连续恶化或回撤风险超过退出阈值"
                preparing_streak = 0
            elif success >= thresholds["success_confirm"] and risk < thresholds["risk_watch"]:
                state = "CONFIRMED"
                reason = "安全M1概率超过确认阈值且回撤风险受控"
                preparing_streak = 0
            elif active and success >= thresholds["success_hold"] and risk < thresholds["risk_watch"]:
                state = "HOLDING"
                reason = "安全M1概率仍高于持有阈值且风险未升温"
                preparing_streak = 0
            elif active and success >= thresholds["success_exit"] and risk < thresholds["risk_exit"]:
                state = "COOLING"
                reason = "成功概率下降或回撤风险升温，长期退出条件尚未成立"
                preparing_streak = 0
            else:
                improving = success >= thresholds["success_preparing"]
                preparing_streak = preparing_streak + 1 if improving else 0
                if preparing_streak >= 2:
                    state = "PREPARING"
                    reason = "安全M1概率连续两周进入准备区间"
                else:
                    state = "OUTSIDE"
                    reason = "模型概率尚未达到候选阈值"
            states.append(state)
            reasons.append(reason)
            previous = state
        current["model_state"] = states
        current["model_state_reason"] = reasons
        frames.append(current)
    return pd.concat(frames, ignore_index=True)


def evaluate_holdout(
    holdout: pd.DataFrame,
    success_probability: np.ndarray,
    risk_probability: np.ndarray,
    baseline_probability: np.ndarray,
    thresholds: dict[str, float],
) -> dict[str, Any]:
    target = holdout["safe_m1"].astype(bool).to_numpy()
    signal = (success_probability >= thresholds["success_confirm"]) & (
        risk_probability < thresholds["risk_watch"]
    )
    baseline_signal = holdout.get(
        "rule_state", pd.Series("OUTSIDE", index=holdout.index)
    ).isin(["CONFIRMED", "HOLDING"]).to_numpy()
    model_precision = precision_score(target, signal, zero_division=0)
    rule_precision = precision_score(target, baseline_signal, zero_division=0)
    bootstrap_low = _bootstrap_precision_delta_low(
        holdout, target, signal, baseline_signal
    )
    model_brier = brier_score_loss(target, success_probability)
    baseline_brier = brier_score_loss(target, baseline_probability)
    strategy = _strategy_metrics(holdout, signal)
    rule_strategy = _strategy_metrics(holdout, baseline_signal)
    return {
        "sample_count": int(len(holdout)),
        "positive_count": int(target.sum()),
        "safe_m1_precision": model_precision,
        "safe_m1_recall": recall_score(target, signal, zero_division=0),
        "rule_precision": rule_precision,
        "rule_recall": recall_score(target, baseline_signal, zero_division=0),
        "precision_relative_improvement": (
            model_precision / rule_precision - 1 if rule_precision > 0 else None
        ),
        "bootstrap_precision_delta_low_95": bootstrap_low,
        "brier_score": model_brier,
        "baseline_brier_score": baseline_brier,
        "brier_relative_improvement": (
            1 - model_brier / baseline_brier if baseline_brier > 0 else None
        ),
        "risk_brier_score": brier_score_loss(
            holdout["drawdown_12_before_m1"].astype(bool), risk_probability
        ),
        "strategy": strategy,
        "rule_strategy": rule_strategy,
    }


def save_model_bundle(bundle: ModelBundle, path: str | Path) -> str:
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(bundle, destination)
    return hashlib.sha256(destination.read_bytes()).hexdigest()


def load_model_bundle(path: str | Path) -> ModelBundle:
    bundle = joblib.load(Path(path))
    if not isinstance(bundle, ModelBundle):
        raise TypeError("artifact does not contain a ModelBundle")
    return bundle


def feature_records(frame: pd.DataFrame, data_version: str) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    excluded = {"audit_passed", "audit_reasons", "category", "top_drivers"}
    for row in frame.to_dict("records"):
        values = {
            key: _json_value(value)
            for key, value in row.items()
            if key not in excluded and key not in {"fund_id", "week_date", "adjusted_nav"}
        }
        records.append(
            {
                "fund_id": int(row["fund_id"]),
                "week_date": pd.Timestamp(row["week_date"]).date(),
                "feature_values": json.dumps(values, ensure_ascii=False),
                "audit_passed": bool(row.get("audit_passed", False)),
                "audit_reasons": json.dumps(row.get("audit_reasons", []), ensure_ascii=False),
                "feature_version": FEATURE_VERSION,
                "data_version": data_version,
            }
        )
    return records


def label_records(frame: pd.DataFrame, data_version: str) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    for row in frame.to_dict("records"):
        records.append(
            {
                "fund_id": int(row["fund_id"]),
                "week_date": pd.Timestamp(row["week_date"]).date(),
                "safe_m1": _none_if_na(row.get("safe_m1")),
                "safe_m1_mature": bool(row.get("safe_m1_mature", False)),
                "m2": _none_if_na(row.get("m2")),
                "m2_mature": bool(row.get("m2_mature", False)),
                "m3": _none_if_na(row.get("m3")),
                "m3_mature": bool(row.get("m3_mature", False)),
                "drawdown_12_before_m1": _none_if_na(row.get("drawdown_12_before_m1")),
                "target_weeks_m1": _none_if_na(row.get("target_weeks_m1")),
                "label_version": LABEL_VERSION,
                "data_version": data_version,
            }
        )
    return records


def prediction_records(
    frame: pd.DataFrame, data_version: str, decision_source: str = "RULE"
) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    for row in frame.to_dict("records"):
        records.append(
            {
                "fund_id": int(row["fund_id"]),
                "prediction_date": pd.Timestamp(row["week_date"]).date(),
                "safe_m1_probability": float(row["safe_m1_probability"]),
                "drawdown_12_probability": float(row["drawdown_12_probability"]),
                "m2_probability": _none_if_na(row.get("m2_probability")),
                "m3_probability": _none_if_na(row.get("m3_probability")),
                "model_state": row["model_state"],
                "model_state_reason": row["model_state_reason"],
                "decision_source": decision_source,
                "top_drivers": json.dumps(row.get("top_drivers", []), ensure_ascii=False),
                "model_version": row["model_version"],
                "feature_version": FEATURE_VERSION,
                "data_version": data_version,
            }
        )
    return records


def _promotion_gate(metrics: dict[str, Any], positives: int) -> bool:
    improvement = metrics.get("precision_relative_improvement")
    brier = metrics.get("brier_relative_improvement")
    recall = metrics.get("safe_m1_recall", 0)
    rule_recall = metrics.get("rule_recall", 0)
    strategy = metrics.get("strategy", {})
    rule_strategy = metrics.get("rule_strategy", {})
    return bool(
        positives >= 200
        and improvement is not None
        and improvement >= 0.15
        and metrics.get("bootstrap_precision_delta_low_95", -1) > 0
        and recall >= rule_recall * 0.80
        and brier is not None
        and brier >= 0.05
        and strategy.get("max_drawdown", -1) >= rule_strategy.get("max_drawdown", -1)
        and strategy.get("turnover", np.inf) <= rule_strategy.get("turnover", 0) * 1.25
    )


def _strategy_metrics(frame: pd.DataFrame, signal: np.ndarray) -> dict[str, float]:
    data = frame[["fund_id", "week_date", "return_1w"]].copy()
    data["signal"] = signal
    data = data.sort_values(["fund_id", "week_date"])
    data["next_return"] = data.groupby("fund_id")["return_1w"].shift(-1)
    weekly = data[data["signal"]].groupby("week_date")["next_return"].mean().fillna(0)
    equity = (1 + weekly).cumprod()
    max_drawdown = float((equity / equity.cummax() - 1).min()) if len(equity) else 0.0
    matrix = data.pivot(index="week_date", columns="fund_id", values="signal").fillna(False)
    turnover = float(matrix.astype(int).diff().abs().sum(axis=1).mean()) if len(matrix) else 0.0
    return {"max_drawdown": max_drawdown, "turnover": turnover}


def _bootstrap_precision_delta_low(
    frame: pd.DataFrame,
    target: np.ndarray,
    signal: np.ndarray,
    baseline_signal: np.ndarray,
    rounds: int = 500,
) -> float:
    fund_ids = frame["fund_id"].to_numpy()
    unique = np.unique(fund_ids)
    if len(unique) < 2:
        return -1.0
    generator = np.random.default_rng(42)
    differences: list[float] = []
    for _ in range(rounds):
        selected = generator.choice(unique, size=len(unique), replace=True)
        indexes = np.concatenate([np.flatnonzero(fund_ids == fund_id) for fund_id in selected])
        model_precision = precision_score(target[indexes], signal[indexes], zero_division=0)
        rule_precision = precision_score(
            target[indexes], baseline_signal[indexes], zero_division=0
        )
        differences.append(model_precision - rule_precision)
    return float(np.quantile(differences, 0.025))


def _hard_exit_reason(row: pd.Series) -> str | None:
    if row.get("manager_changed_13w", 0) >= 1:
        return "事件退出：近13周基金经理发生变更"
    if row.get("redemption_open") == 0:
        return "事件退出：当前暂停或限制赎回"
    if row.get("max_drawdown_26w", 0) <= -0.15:
        return "模型硬护栏：26周内最大回撤达到15%"
    if not bool(row.get("audit_passed", True)):
        return "模型硬护栏：点时数据审计未通过"
    return None


def _top_drivers(feature_names: list[str], values: np.ndarray) -> list[dict[str, Any]]:
    contributions = np.asarray(values[:-1], dtype=float)
    indexes = np.argsort(np.abs(contributions))[-5:][::-1]
    return [
        {"feature": feature_names[index], "contribution": float(contributions[index])}
        for index in indexes
    ]


def _window_max_drawdown(values: np.ndarray) -> float:
    running = np.maximum.accumulate(values)
    return float(np.min(values / running - 1.0))


def _expected_shortfall(values: np.ndarray) -> float:
    clean = values[np.isfinite(values)]
    if not len(clean):
        return np.nan
    threshold = np.quantile(clean, 0.05)
    tail = clean[clean <= threshold]
    return float(tail.mean()) if len(tail) else float(threshold)


def _lag_one_corr(values: np.ndarray) -> float:
    clean = values[np.isfinite(values)]
    if len(clean) < 3 or np.std(clean[:-1]) == 0 or np.std(clean[1:]) == 0:
        return np.nan
    return float(np.corrcoef(clean[:-1], clean[1:])[0, 1])


def _is_open(value: Any) -> float:
    text = str(value or "")
    if not text:
        return np.nan
    blocked = ("暂停", "封闭", "终止", "不可", "限制")
    return float(not any(marker in text for marker in blocked))


def _logit(value: np.ndarray) -> np.ndarray:
    return np.log(value / (1 - value))


def _json_value(value: Any) -> Any:
    if value is None or (not isinstance(value, (list, dict)) and pd.isna(value)):
        return None
    if isinstance(value, pd.Timestamp):
        return value.isoformat()
    if isinstance(value, np.generic):
        return value.item()
    return value


def _none_if_na(value: Any) -> Any:
    if value is None or pd.isna(value):
        return None
    if isinstance(value, np.generic):
        return value.item()
    return value
