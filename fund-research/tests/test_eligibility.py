from datetime import date

from fund_pipeline.eligibility import EligibilityPolicy, evaluate_fund
from fund_pipeline.providers.akshare_provider import _parse_chinese_amount


def _eligible_input() -> dict:
    return {
        "fund_id": 1,
        "category": "EQUITY",
        "lifecycle_status": "ACTIVE",
        "inception_date": date(2020, 1, 1),
        "fund_manager": "研究经理",
        "latest_scale_cny": 100_000_000,
        "latest_nav_date": date(2026, 7, 10),
        "observed_weeks_52": 52,
        "subscription_status": "开放申购",
        "redemption_status": "开放赎回",
    }


def test_eligible_fund_passes_all_rules() -> None:
    result = evaluate_fund(_eligible_input(), date(2026, 7, 12))
    assert result["eligible"] is True
    assert result["status"] == "ELIGIBLE"


def test_missing_metadata_is_not_treated_as_eligible() -> None:
    row = _eligible_input()
    row["fund_manager"] = None
    row["latest_scale_cny"] = None
    result = evaluate_fund(row, date(2026, 7, 12))
    assert result["status"] == "INSUFFICIENT_DATA"
    assert "缺少最新规模" in result["reasons"]


def test_hard_failure_takes_precedence_over_missing_data() -> None:
    row = _eligible_input()
    row["latest_scale_cny"] = 1_000_000
    row["fund_manager"] = None
    result = evaluate_fund(
        row,
        date(2026, 7, 12),
        EligibilityPolicy(minimum_scale_cny=20_000_000),
    )
    assert result["status"] == "REJECTED"


def test_chinese_scale_is_normalized_to_yuan() -> None:
    assert _parse_chinese_amount("1258.39万") == 12_583_900
    assert _parse_chinese_amount("2.5亿") == 250_000_000

