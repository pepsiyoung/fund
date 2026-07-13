from __future__ import annotations

from datetime import datetime
import json
import os
import time
from zoneinfo import ZoneInfo

from fund_pipeline.config import Settings
from fund_pipeline.providers import AkShareFundProvider
from fund_pipeline.repository import FundRepository
from fund_pipeline.service import FundPipeline


def _limit_from_env() -> int | None:
    value = int(os.getenv("PIPELINE_FUND_LIMIT", "0"))
    return value or None


def _pipeline() -> FundPipeline:
    interval = float(os.getenv("PIPELINE_REQUEST_INTERVAL", "0.35"))
    return FundPipeline(
        AkShareFundProvider(request_interval=interval),
        FundRepository(Settings.from_env()),
    )


def run_daily() -> dict:
    pipeline = _pipeline()
    limit = _limit_from_env()
    result = {
        "metadata": pipeline.sync_metadata(limit),
        "nav": pipeline.sync_nav(limit),
    }
    result["universe"] = pipeline.evaluate_universe()
    result["daily_risk"] = pipeline.build_daily_risk(limit)
    return result


def run_weekly() -> dict:
    pipeline = _pipeline()
    limit = _limit_from_env()
    result = {
        "master": pipeline.sync_master(["股票型", "混合型", "指数型"], limit),
        "metadata": pipeline.sync_metadata(limit),
        "nav": pipeline.sync_nav(limit),
    }
    result["universe"] = pipeline.evaluate_universe()
    result["daily_risk"] = pipeline.build_daily_risk(limit)
    result["weekly"] = pipeline.build_weekly(limit)
    return result


def main() -> None:
    timezone = ZoneInfo(os.getenv("PIPELINE_TIMEZONE", "Asia/Shanghai"))
    daily_at = os.getenv("PIPELINE_DAILY_AT", "06:30")
    weekly_at = os.getenv("PIPELINE_WEEKLY_AT", "07:00")
    weekly_day = int(os.getenv("PIPELINE_WEEKLY_DAY", "5"))
    completed_slots: set[str] = set()

    while True:
        now = datetime.now(timezone)
        minute = now.strftime("%H:%M")
        daily_slot = f"daily:{now.date().isoformat()}"
        weekly_slot = f"weekly:{now.date().isoformat()}"
        try:
            if (
                now.weekday() != weekly_day
                and minute == daily_at
                and daily_slot not in completed_slots
            ):
                completed_slots.add(daily_slot)
                print(json.dumps({"job": "daily", "result": run_daily()}, ensure_ascii=False, default=str), flush=True)
            if (
                now.weekday() == weekly_day
                and minute == weekly_at
                and weekly_slot not in completed_slots
            ):
                completed_slots.add(weekly_slot)
                print(json.dumps({"job": "weekly", "result": run_weekly()}, ensure_ascii=False, default=str), flush=True)
        except Exception as error:  # noqa: BLE001 - scheduler must stay alive for the next run
            print(
                json.dumps(
                    {"job": "scheduler", "status": "FAILED", "error": str(error)},
                    ensure_ascii=False,
                ),
                flush=True,
            )
        completed_slots = {
            slot for slot in completed_slots if slot.endswith(now.date().isoformat())
        }
        time.sleep(30)


if __name__ == "__main__":
    main()
