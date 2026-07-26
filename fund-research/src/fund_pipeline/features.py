from __future__ import annotations

from datetime import datetime, timezone

import pandas as pd


RULE_VERSION = "weekly-state-v0.1"
DAILY_RISK_RULE_VERSION = "daily-risk-v0.1"


def calculate_daily_risk_features(nav: pd.DataFrame, data_version: str) -> pd.DataFrame:
    if nav.empty:
        return pd.DataFrame()

    columns = ["nav_date", "adjusted_nav"]
    if "historical_high" in nav.columns:
        columns.append("historical_high")
    frame = nav[columns].copy()
    frame["nav_date"] = pd.to_datetime(frame["nav_date"])
    frame["adjusted_nav"] = pd.to_numeric(frame["adjusted_nav"], errors="coerce")
    frame = frame.dropna().drop_duplicates("nav_date", keep="last").sort_values("nav_date")
    frame["return_1d"] = frame["adjusted_nav"].pct_change(fill_method=None)
    frame["return_5d"] = frame["adjusted_nav"].pct_change(5, fill_method=None)
    if "historical_high" in frame.columns:
        frame["historical_high"] = pd.to_numeric(
            frame["historical_high"], errors="coerce"
        )
        frame["current_drawdown"] = (
            frame["adjusted_nav"] / frame["historical_high"] - 1.0
        )
    else:
        frame["current_drawdown"] = (
            frame["adjusted_nav"] / frame["adjusted_nav"].cummax() - 1.0
        )
    frame["volatility_20d"] = frame["return_1d"].rolling(20).std() * (252**0.5)

    alerts = frame.apply(_daily_alert, axis=1, result_type="expand")
    alerts.columns = ["alert_level", "alert_reason"]
    frame[["alert_level", "alert_reason"]] = alerts
    frame["data_version"] = data_version
    frame["rule_version"] = DAILY_RISK_RULE_VERSION
    return frame


def _daily_alert(row: pd.Series) -> tuple[str, str]:
    return_1d = row["return_1d"]
    return_5d = row["return_5d"]
    drawdown = row["current_drawdown"]
    if (pd.notna(return_1d) and return_1d <= -0.03) or drawdown <= -0.15:
        return "HIGH", "单日跌幅达到3%或历史高点回撤达到15%"
    if (pd.notna(return_5d) and return_5d <= -0.05) or drawdown <= -0.10:
        return "WATCH", "近5日跌幅达到5%或历史高点回撤达到10%"
    return "NORMAL", "未触发日频风险阈值"


def calculate_weekly_features(nav: pd.DataFrame, data_version: str) -> pd.DataFrame:
    if nav.empty:
        return pd.DataFrame()

    frame = nav[["nav_date", "adjusted_nav"]].copy()
    frame["nav_date"] = pd.to_datetime(frame["nav_date"])
    frame["adjusted_nav"] = pd.to_numeric(frame["adjusted_nav"], errors="coerce")
    frame = frame.dropna().drop_duplicates("nav_date", keep="last").set_index("nav_date")
    weekly = frame.resample("W-FRI").last().dropna().rename_axis("week_date").reset_index()

    for weeks in (4, 13, 26, 52):
        weekly[f"return_{weeks}w"] = weekly["adjusted_nav"].pct_change(
            periods=weeks, fill_method=None
        )
    for weeks in (13, 26, 52):
        weekly[f"ma_{weeks}w"] = weekly["adjusted_nav"].rolling(weeks).mean()

    rolling_high = weekly["adjusted_nav"].rolling(52, min_periods=1).max()
    weekly["distance_52w_high"] = weekly["adjusted_nav"] / rolling_high - 1.0
    weekly["current_drawdown"] = weekly["adjusted_nav"] / weekly[
        "adjusted_nav"
    ].cummax() - 1.0
    weekly["ma_13w_slope"] = weekly["ma_13w"].diff()

    states, reasons, scores = _run_state_machine(weekly)
    weekly["trend_state"] = states
    weekly["state_reason"] = reasons
    weekly["research_score"] = scores
    weekly["data_version"] = data_version
    weekly["rule_version"] = RULE_VERSION
    return weekly


def _run_state_machine(frame: pd.DataFrame) -> tuple[list[str], list[str], list[float]]:
    states: list[str] = []
    reasons: list[str] = []
    scores: list[float] = []
    previous = "OUTSIDE"
    preparing_streak = 0
    below_long_streak = 0
    cooldown = 0

    for index, row in frame.iterrows():
        if index < 51 or pd.isna(row["return_26w"]):
            states.append("OUTSIDE")
            reasons.append("周频历史不足 52 周")
            scores.append(0.0)
            previous = "OUTSIDE"
            continue

        nav = float(row["adjusted_nav"])
        ma13 = float(row["ma_13w"])
        ma26 = float(row["ma_26w"])
        return13 = float(row["return_13w"])
        return26 = float(row["return_26w"])
        distance = float(row["distance_52w_high"])
        drawdown = float(row["current_drawdown"])
        ma13_slope = float(row["ma_13w_slope"])

        if nav < ma26 * 0.95:
            below_long_streak += 1
        else:
            below_long_streak = 0

        active_before = previous in {"CONFIRMED", "HOLDING", "COOLING"}
        if active_before and (
            drawdown <= -0.15 or return26 < 0 or below_long_streak >= 2
        ):
            state = "EXITED"
            reason = "确认后回撤达到15%、26周收益转负或连续跌破长期缓冲线"
            cooldown = 4
            preparing_streak = 0
        elif cooldown > 0:
            state = "OUTSIDE"
            reason = f"退出冷却期，剩余 {cooldown} 周"
            cooldown -= 1
            preparing_streak = 0
        elif (
            distance >= -0.02
            and return13 >= 0.10
            and return26 >= 0.15
            and nav > ma13 > ma26
            and drawdown >= -0.06
        ):
            state = "CONFIRMED"
            reason = "接近52周新高，13/26周绝对收益与均线趋势同步确认"
            preparing_streak = 0
        elif active_before and (
            nav < ma13 * 0.97 or drawdown <= -0.08 or return13 <= 0.02
        ) and nav >= ma26 * 0.95 and return26 > 0 and drawdown > -0.15:
            state = "COOLING"
            reason = "短期趋势转弱，但26周收益和长期结构尚未破坏"
            preparing_streak = 0
        elif active_before and (
            nav >= ma13 * 0.97
            and nav >= ma26 * 0.95
            and return13 > 0
            and drawdown >= -0.12
        ):
            state = "HOLDING"
            reason = "位于均线迟滞缓冲区上方，绝对收益与回撤仍满足持有条件"
            preparing_streak = 0
        else:
            preparing = (
                nav > ma26
                and ma13_slope > 0
                and return13 > 0.05
                and distance >= -0.10
                and drawdown >= -0.12
            )
            preparing_streak = preparing_streak + 1 if preparing else 0
            if preparing_streak >= 2:
                state = "PREPARING"
                reason = "中期均线向上，13周收益改善并接近52周高位区"
            else:
                state = "OUTSIDE"
                reason = "尚未满足连续两周蓄势或突破确认条件"

        states.append(state)
        reasons.append(reason)
        scores.append(_research_score(return13, return26, distance, drawdown))
        previous = state

    return states, reasons, scores


def _research_score(
    return13: float,
    return26: float,
    distance: float,
    drawdown: float,
) -> float:
    trend = min(max(return13 / 0.30, 0.0), 1.0) * 0.18
    medium_trend = min(max(return26 / 0.50, 0.0), 1.0) * 0.22
    breakout = min(max((distance + 0.10) / 0.10, 0.0), 1.0) * 0.25
    drawdown_quality = min(max((drawdown + 0.15) / 0.15, 0.0), 1.0) * 0.35
    return round((trend + medium_trend + breakout + drawdown_quality) * 100.0, 4)


def make_data_version() -> str:
    return datetime.now(timezone.utc).strftime("fund-weekly-%Y%m%dT%H%M%SZ")


def snapshot_records(frame: pd.DataFrame) -> list[dict]:
    columns = [
        "week_date",
        "adjusted_nav",
        "return_4w",
        "return_13w",
        "return_26w",
        "return_52w",
        "distance_52w_high",
        "current_drawdown",
        "ma_13w",
        "ma_26w",
        "ma_52w",
        "trend_state",
        "state_reason",
        "research_score",
        "data_version",
        "rule_version",
    ]
    result: list[dict] = []
    for row in frame[columns].to_dict("records"):
        normalized = {}
        for key, value in row.items():
            if pd.isna(value):
                normalized[key] = None
            elif key == "week_date":
                normalized[key] = value.date() if hasattr(value, "date") else value
            else:
                normalized[key] = value
        result.append(normalized)
    return result


def daily_risk_records(frame: pd.DataFrame) -> list[dict]:
    columns = [
        "nav_date",
        "adjusted_nav",
        "return_1d",
        "return_5d",
        "current_drawdown",
        "volatility_20d",
        "alert_level",
        "alert_reason",
        "data_version",
        "rule_version",
    ]
    result: list[dict] = []
    for row in frame[columns].to_dict("records"):
        normalized = {}
        for key, value in row.items():
            if pd.isna(value):
                normalized[key] = None
            elif key == "nav_date":
                normalized[key] = value.date() if hasattr(value, "date") else value
            else:
                normalized[key] = value
        result.append(normalized)
    return result
