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
    result = {}
    result["universe"] = pipeline.evaluate_universe()
    result["daily_risk"] = pipeline.build_daily_risk(limit)
    return result


def run_weekly() -> dict:
    pipeline = _pipeline()
    limit = _limit_from_env()
    result = {}
    result["universe"] = pipeline.evaluate_universe()
    result["weekly"] = pipeline.build_weekly(limit)
    result["model_dataset"] = pipeline.build_model_dataset(limit)
    result["model_predictions"] = pipeline.build_model_predictions(limit)
    return result


def run_pending_model_training() -> dict | None:
    pipeline = _pipeline()
    if pipeline.repository.has_active_data_acquisition():
        return None
    request = pipeline.repository.claim_model_training_request()
    if request is None:
        return None
    run_id = int(request["id"])
    partial_result: dict = {}
    try:
        dataset = pipeline.build_model_dataset(
            progress_callback=lambda percent, step: pipeline.repository.update_model_training_progress(
                run_id, "BUILDING_DATASET", percent, step
            )
        )
        pipeline.repository.update_model_training_progress(
            run_id, "VALIDATING_DATA", 35, "统计审计通过样本与标签成熟度"
        )
        training = pipeline.repository.load_model_training_dataset()
        if not training.empty:
            usable = training[
                training["audit_passed"].astype(bool)
                & training["safe_m1_mature"].astype(bool)
                & training["safe_m1"].notna()
            ]
            partial_result = {
                "training_samples": len(usable),
                "positive_samples": int(usable["safe_m1"].astype(bool).sum()),
            }
        pipeline.repository.update_model_training_progress(
            run_id, "TRAINING", 50, "训练并校准 LightGBM 收益与风险模型"
        )
        result = pipeline.train_probability_model(
            os.getenv("MODEL_ARTIFACT_DIR", "model-artifacts"),
            int(request["minimum_positive_samples"]),
        )
        pipeline.repository.finish_model_training_request(run_id, result=result)
        return {"run_id": run_id, "dataset": dataset, "result": result}
    except Exception as error:  # noqa: BLE001 - persist failure for the model center
        pipeline.repository.finish_model_training_request(
            run_id, result=partial_result, error_message=str(error)
        )
        return {"run_id": run_id, "status": "FAILED", "error": str(error)}


def run_pending_data_acquisition() -> dict | None:
    pipeline = _pipeline()
    request = pipeline.repository.claim_data_acquisition_run()
    if request is None:
        return None
    run_id = int(request["id"])
    try:
        if request["phase"] == "DISCOVERING":
            pipeline.sync_master(["股票型", "混合型", "指数型"])
            total = pipeline.repository.prepare_data_acquisition_items(run_id)
        else:
            total = None

        while True:
            item = pipeline.repository.next_data_acquisition_item(run_id)
            if item is None:
                break
            code = str(item["fund_code"])
            stats: dict = {}
            try:
                nav = pipeline.provider.fetch_nav(code)
                stats = pipeline.repository.upsert_nav_with_stats(nav, pipeline.provider.name)
                metadata = pipeline.provider.fetch_metadata(code)
                pipeline.repository.upsert_metadata(metadata, pipeline.provider.name)
                if not nav.empty:
                    stats["earliest"] = nav["nav_date"].min().date()
                    stats["latest"] = nav["nav_date"].max().date()
                pipeline.repository.finish_data_acquisition_item(
                    run_id, int(item["id"]), stats=stats
                )
            except Exception as error:  # noqa: BLE001 - one fund must not abort the backfill
                pipeline.repository.finish_data_acquisition_item(
                    run_id, int(item["id"]), stats=stats, error_message=f"{code}: {error}"
                )

        status = pipeline.repository.data_acquisition_status(run_id)
        if status == "PAUSED":
            return {"run_id": run_id, "status": "PAUSED"}
        pipeline.repository.update_data_acquisition_phase(run_id, "FINALIZING")
        pipeline.repository.finish_data_acquisition_run(run_id)
        return {
            "run_id": run_id,
            "status": "SUCCESS",
            "total": total,
        }
    except Exception as error:  # noqa: BLE001 - persist the run failure for UI diagnosis
        pipeline.repository.finish_data_acquisition_run(run_id, str(error))
        return {"run_id": run_id, "status": "FAILED", "error": str(error)}


def main() -> None:
    timezone = ZoneInfo(os.getenv("PIPELINE_TIMEZONE", "Asia/Shanghai"))
    daily_at = os.getenv("PIPELINE_DAILY_AT", "06:30")
    weekly_at = os.getenv("PIPELINE_WEEKLY_AT", "07:00")
    weekly_day = int(os.getenv("PIPELINE_WEEKLY_DAY", "5"))
    sample_sync_at = os.getenv("SAMPLE_SYNC_DAILY_AT", "03:00")
    completed_slots: set[str] = set()
    recovered_training_runs = _pipeline().repository.recover_interrupted_model_training()
    if recovered_training_runs:
        print(
            json.dumps(
                {"job": "model-training-recovery", "failed_run_ids": recovered_training_runs},
                ensure_ascii=False,
            ),
            flush=True,
        )

    while True:
        now = datetime.now(timezone)
        minute = now.strftime("%H:%M")
        daily_slot = f"daily:{now.date().isoformat()}"
        weekly_slot = f"weekly:{now.date().isoformat()}"
        sample_slot = f"sample:{now.date().isoformat()}"
        try:
            training = run_pending_model_training()
            if training is not None:
                print(
                    json.dumps(
                        {"job": "model-training", "result": training},
                        ensure_ascii=False,
                        default=str,
                    ),
                    flush=True,
                )
            if minute >= sample_sync_at and sample_slot not in completed_slots:
                completed_slots.add(sample_slot)
                run_id = _pipeline().repository.enqueue_data_acquisition("SCHEDULED")
                print(
                    json.dumps(
                        {"job": "sample-sync-schedule", "run_id": run_id},
                        ensure_ascii=False,
                    ),
                    flush=True,
                )
            acquisition_active = _pipeline().repository.has_active_data_acquisition()
            if (
                minute >= daily_at
                and daily_slot not in completed_slots
                and not acquisition_active
            ):
                completed_slots.add(daily_slot)
                print(json.dumps({"job": "daily", "result": run_daily()}, ensure_ascii=False, default=str), flush=True)
            if (
                now.weekday() == weekly_day
                and minute >= weekly_at
                and weekly_slot not in completed_slots
                and not acquisition_active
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
