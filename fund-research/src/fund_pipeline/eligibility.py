from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Any

import pandas as pd


RULE_VERSION = "universe-eligibility-v1.0"
IN_SCOPE_CATEGORIES = {"EQUITY", "EQUITY_HYBRID", "INDEX_EQUITY"}
OPEN_STATUS_MARKERS = ("开放", "可申购", "可赎回")


@dataclass(frozen=True)
class EligibilityPolicy:
    minimum_age_weeks: int = 52
    minimum_scale_cny: float = 20_000_000
    maximum_nav_staleness_days: int = 10
    minimum_observed_weeks_52: int = 45
    require_manager: bool = True


def evaluate_fund(
    row: dict[str, Any],
    evaluation_date: date,
    policy: EligibilityPolicy | None = None,
) -> dict[str, Any]:
    policy = policy or EligibilityPolicy()
    failures: list[str] = []
    missing: list[str] = []

    inception = _as_date(row.get("inception_date"))
    latest_nav = _as_date(row.get("latest_nav_date"))
    scale = _as_float(row.get("latest_scale_cny"))
    weeks = int(row.get("observed_weeks_52") or 0)
    age_weeks = (evaluation_date - inception).days // 7 if inception else None

    if row.get("category") not in IN_SCOPE_CATEGORIES:
        failures.append("基金类型不在权益研究范围")
    if row.get("lifecycle_status") != "ACTIVE":
        failures.append("基金不处于正常存续状态")

    if inception is None:
        missing.append("缺少成立日期")
    elif age_weeks < policy.minimum_age_weeks:
        failures.append(f"成立仅 {age_weeks} 周，未满 {policy.minimum_age_weeks} 周")

    if latest_nav is None:
        missing.append("缺少净值数据")
    else:
        staleness = (evaluation_date - latest_nav).days
        if staleness > policy.maximum_nav_staleness_days:
            failures.append(f"最新净值已滞后 {staleness} 天")
    if weeks < policy.minimum_observed_weeks_52:
        missing.append(
            f"近52周仅有 {weeks} 个周度观测，低于 {policy.minimum_observed_weeks_52} 周"
        )

    if scale is None:
        missing.append("缺少最新规模")
    elif scale < policy.minimum_scale_cny:
        failures.append(f"最新规模低于 {policy.minimum_scale_cny / 10_000:.0f} 万元风险线")

    manager = _clean(row.get("fund_manager"))
    if policy.require_manager and not manager:
        missing.append("缺少基金经理信息")

    subscription = _clean(row.get("subscription_status"))
    redemption = _clean(row.get("redemption_status"))
    if not subscription:
        missing.append("缺少申购状态")
    elif not _is_open(subscription):
        failures.append(f"当前不可正常申购：{subscription}")
    if not redemption:
        missing.append("缺少赎回状态")
    elif not _is_open(redemption):
        failures.append(f"当前不可正常赎回：{redemption}")

    if failures:
        status = "REJECTED"
    elif missing:
        status = "INSUFFICIENT_DATA"
    else:
        status = "ELIGIBLE"

    reasons = failures + missing
    if not reasons:
        reasons = ["满足权益类型、存续期、规模、净值完整性及申赎状态规则"]

    return {
        "fund_id": int(row["fund_id"]),
        "evaluation_date": evaluation_date,
        "eligible": status == "ELIGIBLE",
        "status": status,
        "reasons": reasons,
        "reason_text": "；".join(reasons),
        "fund_age_weeks": age_weeks,
        "latest_nav_date": latest_nav,
        "observed_weeks_52": weeks,
        "latest_scale_cny": scale,
        "subscription_status": subscription,
        "redemption_status": redemption,
        "rule_version": RULE_VERSION,
    }


def _is_open(value: str) -> bool:
    blocked = ("暂停", "封闭", "终止", "不可")
    return not any(marker in value for marker in blocked) and any(
        marker in value for marker in OPEN_STATUS_MARKERS
    )


def _as_date(value: Any) -> date | None:
    if value is None or pd.isna(value):
        return None
    return pd.Timestamp(value).date()


def _as_float(value: Any) -> float | None:
    if value is None or pd.isna(value):
        return None
    return float(value)


def _clean(value: Any) -> str | None:
    if value is None or pd.isna(value):
        return None
    text = str(value).strip()
    return text or None
