from datetime import date

from fund_pipeline.service import _last_completed_friday


def test_last_completed_friday_does_not_publish_incomplete_current_week() -> None:
    assert _last_completed_friday(date(2026, 7, 13)) == date(2026, 7, 10)
    assert _last_completed_friday(date(2026, 7, 17)) == date(2026, 7, 10)
    assert _last_completed_friday(date(2026, 7, 18)) == date(2026, 7, 17)
