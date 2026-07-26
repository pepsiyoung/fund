from unittest.mock import Mock

from fund_pipeline import scheduler


def test_daily_job_only_consumes_persisted_data(monkeypatch):
    pipeline = Mock()
    pipeline.evaluate_universe.return_value = {"funds": 10}
    pipeline.build_daily_risk.return_value = {"snapshots": 10}
    monkeypatch.setattr(scheduler, "_pipeline", lambda: pipeline)
    monkeypatch.setattr(scheduler, "_limit_from_env", lambda: None)

    result = scheduler.run_daily()

    assert result == {
        "universe": {"funds": 10},
        "daily_risk": {"snapshots": 10},
    }
    pipeline.sync_master.assert_not_called()
    pipeline.sync_metadata.assert_not_called()
    pipeline.sync_nav.assert_not_called()


def test_weekly_job_does_not_repeat_external_collection(monkeypatch):
    pipeline = Mock()
    pipeline.evaluate_universe.return_value = {"funds": 10}
    pipeline.build_weekly.return_value = {"snapshots": 10}
    pipeline.build_model_dataset.return_value = {"features": 100}
    pipeline.build_model_predictions.return_value = {"status": "SKIPPED"}
    monkeypatch.setattr(scheduler, "_pipeline", lambda: pipeline)
    monkeypatch.setattr(scheduler, "_limit_from_env", lambda: None)

    result = scheduler.run_weekly()

    assert result["weekly"] == {"snapshots": 10}
    assert result["model_dataset"] == {"features": 100}
    pipeline.sync_master.assert_not_called()
    pipeline.sync_metadata.assert_not_called()
    pipeline.sync_nav.assert_not_called()
    pipeline.build_daily_risk.assert_not_called()
