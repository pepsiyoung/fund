from __future__ import annotations

import pandas as pd

from fund_pipeline.features import calculate_daily_risk_features, calculate_weekly_features


def test_weekly_features_confirm_a_sustained_breakout() -> None:
    dates = pd.date_range("2023-01-02", periods=620, freq="B")
    values = pd.Series(range(len(dates)), dtype=float).map(lambda value: 1.0025**value)
    nav = pd.DataFrame({"nav_date": dates, "adjusted_nav": values})

    result = calculate_weekly_features(nav, "test-version")

    assert len(result) > 100
    assert result.iloc[-1]["trend_state"] in {"CONFIRMED", "HOLDING"}
    assert result.iloc[-1]["return_13w"] > 0
    assert result.iloc[-1]["rule_version"] == "weekly-state-v0.1"


def test_weekly_features_marks_short_history_outside() -> None:
    dates = pd.date_range("2026-01-02", periods=80, freq="B")
    nav = pd.DataFrame({"nav_date": dates, "adjusted_nav": 1.0})

    result = calculate_weekly_features(nav, "test-version")

    assert set(result["trend_state"]) == {"OUTSIDE"}
    assert result.iloc[-1]["state_reason"] == "周频历史不足 52 周"


def test_daily_risk_features_marks_large_one_day_loss_high() -> None:
    dates = pd.bdate_range("2025-01-01", periods=25)
    nav = pd.DataFrame(
        {
            "nav_date": dates,
            "adjusted_nav": [1.0 + index * 0.001 for index in range(24)] + [0.90],
        }
    )

    result = calculate_daily_risk_features(nav, "test-version")

    assert result.iloc[-1]["alert_level"] == "HIGH"
    assert result.iloc[-1]["return_1d"] < -0.03


def test_daily_risk_uses_database_all_history_high() -> None:
    dates = pd.bdate_range("2025-01-01", periods=21)
    nav = pd.DataFrame(
        {
            "nav_date": dates,
            "adjusted_nav": [0.90 + index * 0.001 for index in range(21)],
            "historical_high": 1.10,
        }
    )

    result = calculate_daily_risk_features(nav, "test-version")

    assert result.iloc[-1]["current_drawdown"] < -0.15
    assert result.iloc[-1]["alert_level"] == "HIGH"
