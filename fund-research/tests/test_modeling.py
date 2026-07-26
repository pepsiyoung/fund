from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from fund_pipeline.modeling import (
    MODEL_FEATURES,
    apply_probability_state_machine,
    attach_point_in_time_eligibility,
    audit_feature_rows,
    calculate_point_in_time_features,
    chronological_split,
    generate_forward_labels,
    load_model_bundle,
    save_model_bundle,
    score_features,
    train_model_bundle,
)


def _weekly_path(values: list[float], fund_id: int = 1) -> pd.DataFrame:
    return pd.DataFrame(
        {
            "fund_id": fund_id,
            "week_date": pd.date_range("2024-01-05", periods=len(values), freq="W-FRI"),
            "adjusted_nav": values,
        }
    )


def test_safe_m1_requires_target_before_twelve_percent_drawdown() -> None:
    safe = [1.0, 1.02, 1.07, 1.13, 1.21] + [1.21] * 22
    unsafe = [1.0, 0.85, 1.0, 1.1, 1.21] + [1.21] * 22
    features = pd.concat([_weekly_path(safe, 1), _weekly_path(unsafe, 2)])

    labels = generate_forward_labels(features)

    safe_label = labels[(labels["fund_id"] == 1) & labels["safe_m1_mature"]].iloc[0]
    unsafe_label = labels[(labels["fund_id"] == 2) & labels["safe_m1_mature"]].iloc[0]
    assert bool(safe_label["safe_m1"])
    assert safe_label["target_weeks_m1"] == 4
    assert not bool(safe_label["drawdown_12_before_m1"])
    assert not bool(unsafe_label["safe_m1"])
    assert bool(unsafe_label["drawdown_12_before_m1"])


def test_immature_label_is_not_a_negative_sample() -> None:
    labels = generate_forward_labels(_weekly_path([1.0] * 10))

    assert not labels.iloc[0]["safe_m1_mature"]
    assert labels.iloc[0]["safe_m1"] is None


def test_metadata_and_eligibility_are_joined_backward_only() -> None:
    dates = pd.bdate_range("2023-01-02", periods=420)
    nav = pd.DataFrame(
        {
            "fund_id": 1,
            "fund_code": "000001",
            "category": "EQUITY",
            "nav_date": dates,
            "adjusted_nav": 1.001 ** np.arange(len(dates)),
        }
    )
    metadata = pd.DataFrame(
        {
            "fund_id": [1],
            "observation_date": [pd.Timestamp("2024-01-01")],
            "scale_cny": [100_000_000],
            "fund_manager": ["示例经理"],
            "subscription_status": ["开放申购"],
            "redemption_status": ["开放赎回"],
        }
    )
    eligibility = pd.DataFrame(
        {"fund_id": [1], "evaluation_date": [pd.Timestamp("2024-02-01")], "eligible": [True]}
    )

    features = calculate_point_in_time_features(nav, metadata)
    attached = attach_point_in_time_eligibility(features, eligibility)

    before = attached[attached["information_cutoff"] < "2024-01-01"]
    assert before["metadata_observation_date"].isna().all()
    assert not attached[attached["information_cutoff"] < "2024-02-01"]["eligibility_known"].any()
    assert attached[attached["information_cutoff"] >= "2024-02-01"]["eligibility_known"].all()


def test_point_in_time_features_report_fund_progress() -> None:
    dates = pd.bdate_range("2024-01-02", periods=80)
    nav = pd.concat(
        [
            pd.DataFrame(
                {
                    "fund_id": fund_id,
                    "nav_date": dates,
                    "adjusted_nav": 1.001 ** np.arange(len(dates)),
                }
            )
            for fund_id in (1, 2)
        ],
        ignore_index=True,
    )
    progress: list[tuple[int, int]] = []

    calculate_point_in_time_features(
        nav,
        progress_callback=lambda processed, total: progress.append((processed, total)),
    )

    assert progress[-1] == (2, 2)


def test_audit_rejects_future_metadata_and_unknown_eligibility() -> None:
    row = _weekly_path([1.0]).assign(
        observed_weeks_52=52,
        return_1w=0.01,
        metadata_observation_date=pd.Timestamp("2025-01-01"),
        information_cutoff=pd.Timestamp("2024-01-06"),
        last_nav_date=pd.Timestamp("2023-12-01"),
        dataset_through=pd.Timestamp("2024-01-05"),
        is_latest_feature=True,
        eligibility_known=False,
        eligible=False,
    )

    audited = audit_feature_rows(row)

    assert not audited.iloc[0]["audit_passed"]
    assert "future_metadata_leakage" in audited.iloc[0]["audit_reasons"]
    assert "eligibility_not_known_at_prediction_time" in audited.iloc[0]["audit_reasons"]
    assert "latest_nav_stale" in audited.iloc[0]["audit_reasons"]


def test_chronological_split_keeps_weeks_together_and_purged() -> None:
    dates = pd.date_range("2015-01-02", periods=520, freq="W-FRI")
    dataset = pd.DataFrame(
        [(fund_id, week) for week in dates for fund_id in (1, 2)],
        columns=["fund_id", "week_date"],
    )

    split = chronological_split(dataset, purge_weeks=26)

    assert split.train["week_date"].max() < split.calibration["week_date"].min() - pd.Timedelta(weeks=25)
    assert split.calibration["week_date"].max() < split.holdout["week_date"].min() - pd.Timedelta(weeks=25)
    assert set(split.holdout.groupby("week_date").size()) == {2}


def test_probability_state_machine_has_hysteresis_and_hard_exit() -> None:
    scored = _weekly_path([1.0] * 6).assign(
        safe_m1_probability=[0.45, 0.46, 0.72, 0.50, 0.30, 0.10],
        drawdown_12_probability=[0.20, 0.20, 0.20, 0.20, 0.60, 0.80],
        manager_changed_13w=0,
        redemption_open=1,
        max_drawdown_26w=0,
        audit_passed=True,
    )
    thresholds = {
        "success_confirm": 0.70,
        "success_preparing": 0.40,
        "success_hold": 0.45,
        "success_exit": 0.20,
        "risk_watch": 0.50,
        "risk_exit": 0.75,
    }

    result = apply_probability_state_machine(scored, thresholds)

    assert result["model_state"].tolist() == [
        "OUTSIDE",
        "PREPARING",
        "CONFIRMED",
        "HOLDING",
        "COOLING",
        "EXITED",
    ]


def test_model_bundle_calibrates_serializes_and_scores_unknown_category(tmp_path) -> None:
    try:
        import lightgbm  # noqa: F401
    except OSError as error:
        pytest.skip(f"LightGBM native OpenMP runtime is unavailable: {error}")
    generator = np.random.default_rng(42)
    dates = pd.date_range("2014-01-03", periods=520, freq="W-FRI")
    rows = []
    for week_index, week in enumerate(dates):
        for fund_id in range(1, 7):
            values = generator.normal(0, 0.2, len(MODEL_FEATURES))
            feature_values = dict(zip(MODEL_FEATURES, values, strict=True))
            feature_values["return_1w"] = generator.normal(0.002, 0.02)
            feature_values["return_13w"] = generator.normal(0.08, 0.12)
            feature_values["max_drawdown_26w"] = -abs(generator.normal(0.08, 0.04))
            feature_values["redemption_open"] = 1.0
            feature_values["manager_changed_13w"] = 0.0
            probability_driver = feature_values["return_13w"] - abs(
                feature_values["max_drawdown_26w"]
            )
            safe = probability_driver + generator.normal(0, 0.08) > 0.01
            risk = feature_values["max_drawdown_26w"] < -0.10
            rows.append(
                {
                    "fund_id": fund_id,
                    "week_date": week,
                    "category": "EQUITY" if fund_id % 2 else "EQUITY_HYBRID",
                    "audit_passed": True,
                    "safe_m1": safe,
                    "safe_m1_mature": True,
                    "drawdown_12_before_m1": risk,
                    "m2": safe and week_index % 3 != 0,
                    "m3": safe and week_index % 5 == 0,
                    "rule_state": "CONFIRMED" if probability_driver > 0.03 else "OUTSIDE",
                    **feature_values,
                }
            )
    dataset = pd.DataFrame(rows)

    bundle = train_model_bundle(dataset, minimum_positive_samples=20)
    path = tmp_path / "model.joblib"
    digest = save_model_bundle(bundle, path)
    restored = load_model_bundle(path)
    latest = dataset.tail(6).copy()
    latest["category"] = "UNSEEN_CATEGORY"

    scored = score_features(restored, latest)

    assert len(digest) == 64
    assert scored["safe_m1_probability"].between(0, 1).all()
    assert scored["drawdown_12_probability"].between(0, 1).all()
    assert scored["top_drivers"].map(len).eq(5).all()
