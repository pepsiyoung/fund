from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path
from typing import Callable

import pandas as pd

from fund_pipeline.features import (
    calculate_daily_risk_features,
    calculate_weekly_features,
    daily_risk_records,
    make_data_version,
    snapshot_records,
)
from fund_pipeline.eligibility import evaluate_fund
from fund_pipeline.modeling import (
    FEATURE_VERSION,
    LABEL_VERSION,
    attach_point_in_time_eligibility,
    audit_feature_rows,
    calculate_point_in_time_features,
    feature_records,
    generate_forward_labels,
    label_records,
    load_model_bundle,
    prediction_records,
    save_model_bundle,
    score_features,
    train_model_bundle,
)
from fund_pipeline.normalize import enrich_share_groups
from fund_pipeline.providers.base import FundDataProvider
from fund_pipeline.repository import FundRepository


class FundPipeline:
    def __init__(self, provider: FundDataProvider, repository: FundRepository) -> None:
        self.provider = provider
        self.repository = repository

    def sync_master(self, categories: list[str], limit: int | None = None) -> dict:
        funds = enrich_share_groups(self.provider.list_funds(categories))
        if limit:
            selected_entities = funds["entity_key"].drop_duplicates().head(limit)
            funds = funds[funds["entity_key"].isin(selected_entities)].copy()

        run_id = self.repository.create_import_run(
            self.provider.name, "MASTER", len(funds)
        )
        try:
            entity_count, share_count = self.repository.upsert_master(
                funds, self.provider.name
            )
            self.repository.finish_import_run(run_id, share_count, 0)
            return {
                "entities": entity_count,
                "shares": share_count,
                "run_id": run_id,
            }
        except Exception as error:
            self.repository.finish_import_run(
                run_id, 0, len(funds), error_message=str(error)
            )
            raise

    def sync_nav(self, limit: int | None = None) -> dict:
        share_codes = self.repository.primary_shares(limit)
        run_id = self.repository.create_import_run(
            self.provider.name, "NAV", len(share_codes)
        )
        success_count = 0
        failure_count = 0
        row_count = 0
        latest_date: date | None = None
        errors: list[str] = []

        for code in share_codes:
            try:
                nav = self.provider.fetch_nav(code)
                row_count += self.repository.upsert_nav(nav, self.provider.name)
                success_count += 1
                if not nav.empty:
                    current_latest = pd.Timestamp(nav["nav_date"].max()).date()
                    latest_date = max(latest_date, current_latest) if latest_date else current_latest
            except Exception as error:  # noqa: BLE001 - continue bounded batch
                failure_count += 1
                errors.append(f"{code}: {error}")

        self.repository.finish_import_run(
            run_id,
            success_count,
            failure_count,
            data_through=latest_date,
            error_message="\n".join(errors) if errors else None,
        )
        return {
            "funds": len(share_codes),
            "success": success_count,
            "failure": failure_count,
            "rows": row_count,
            "run_id": run_id,
            "errors": errors,
        }

    def sync_metadata(self, limit: int | None = None) -> dict:
        codes = self.repository.funds_for_metadata(limit)
        run_id = self.repository.create_import_run(
            self.provider.name, "METADATA", len(codes)
        )
        success = 0
        errors: list[str] = []
        for code in codes:
            try:
                metadata = self.provider.fetch_metadata(code)
                self.repository.upsert_metadata(metadata, self.provider.name)
                success += 1
            except Exception as error:  # noqa: BLE001 - continue bounded batch
                errors.append(f"{code}: {error}")
        self.repository.finish_import_run(
            run_id,
            success,
            len(errors),
            error_message="\n".join(errors) if errors else None,
        )
        return {
            "funds": len(codes),
            "success": success,
            "failure": len(errors),
            "run_id": run_id,
            "errors": errors,
        }

    def evaluate_universe(self, evaluation_date: date | None = None) -> dict:
        as_of = evaluation_date or date.today()
        inputs = self.repository.load_eligibility_inputs()
        evaluations = [
            evaluate_fund(row, as_of) for row in inputs.to_dict("records")
        ]
        data_version = f"eligibility-{as_of.isoformat()}"
        self.repository.save_eligibility(evaluations, data_version)
        counts: dict[str, int] = {}
        for evaluation in evaluations:
            status = evaluation["status"]
            counts[status] = counts.get(status, 0) + 1
        return {
            "funds": len(evaluations),
            "counts": counts,
            "rule_version": evaluations[0]["rule_version"] if evaluations else None,
            "data_version": data_version,
        }

    def build_weekly(
        self,
        fund_limit: int | None = None,
        as_of: date | None = None,
    ) -> dict:
        daily = self.repository.load_primary_weekly_nav(fund_limit)
        data_version = make_data_version()
        cutoff = _last_completed_friday(as_of or date.today())
        daily = daily[daily["nav_date"].dt.date <= cutoff]
        processed = 0
        snapshot_count = 0

        for fund_id, group in daily.groupby("fund_id"):
            weekly = calculate_weekly_features(group, data_version)
            snapshot_count += self.repository.replace_weekly_snapshots(
                int(fund_id), snapshot_records(weekly)
            )
            processed += 1

        self.repository.publish_dataset_status(data_version)
        history = self.repository.publish_candidate_history(data_version)
        return {
            "funds": processed,
            "snapshots": snapshot_count,
            "data_version": data_version,
            "data_through": cutoff,
            **history,
        }

    def build_daily_risk(self, fund_limit: int | None = None) -> dict:
        daily = self.repository.load_daily_risk_nav(fund_limit)
        data_version = make_data_version().replace("fund-weekly", "fund-daily")
        processed = 0
        snapshot_count = 0
        for fund_id, group in daily.groupby("fund_id"):
            features = calculate_daily_risk_features(group, data_version)
            features = features.tail(1)
            snapshot_count += self.repository.replace_daily_risk_snapshots(
                int(fund_id), daily_risk_records(features)
            )
            processed += 1
        return {
            "funds": processed,
            "snapshots": snapshot_count,
            "data_version": data_version,
        }

    def build_model_dataset(
        self,
        fund_limit: int | None = None,
        progress_callback: Callable[[float, str], None] | None = None,
    ) -> dict:
        data_version = make_data_version().replace("fund-weekly", "fund-model-dataset")
        if progress_callback:
            progress_callback(7, "读取周频净值与点时元数据")
        features = self._model_features(fund_limit, progress_callback)
        if progress_callback:
            progress_callback(24, "生成未来收益与回撤成熟标签")
        labels = generate_forward_labels(features)
        if progress_callback:
            progress_callback(28, "写入点时特征与成熟标签")
        feature_count, label_count = self.repository.save_model_dataset(
            feature_records(features, data_version),
            label_records(labels, data_version),
        )
        return {
            "features": feature_count,
            "labels": label_count,
            "audited": int(features["audit_passed"].sum()) if not features.empty else 0,
            "feature_version": FEATURE_VERSION,
            "label_version": LABEL_VERSION,
            "data_version": data_version,
        }

    def train_probability_model(
        self,
        artifact_dir: str | Path,
        minimum_positive_samples: int = 200,
    ) -> dict:
        dataset = self.repository.load_model_training_dataset()
        if dataset.empty:
            raise ValueError("model training dataset is empty; run build-model-dataset first")
        eligible_training = dataset[
            dataset["audit_passed"].astype(bool)
            & dataset["safe_m1_mature"].astype(bool)
            & dataset["safe_m1"].notna()
        ]
        training_samples = len(eligible_training)
        positive_samples = int(eligible_training["safe_m1"].astype(bool).sum())
        bundle = train_model_bundle(dataset, minimum_positive_samples)
        destination = Path(artifact_dir) / f"{bundle.model_version}.joblib"
        sha256 = save_model_bundle(bundle, destination)
        self.repository.register_model(
            model_version=bundle.model_version,
            feature_version=bundle.feature_version,
            label_version=LABEL_VERSION,
            trained_through=date.fromisoformat(bundle.trained_through),
            artifact_path=str(destination.resolve()),
            artifact_sha256=sha256,
            thresholds=bundle.thresholds,
            metrics=bundle.metrics,
            promotion_eligible=bundle.promotion_eligible,
        )
        return {
            "model_version": bundle.model_version,
            "status": "SHADOW",
            "promotion_eligible": bundle.promotion_eligible,
            "artifact_path": str(destination.resolve()),
            "artifact_sha256": sha256,
            "metrics": bundle.metrics,
            "training_samples": training_samples,
            "positive_samples": positive_samples,
        }

    def build_model_predictions(self, fund_limit: int | None = None) -> dict:
        registration = self.repository.latest_shadow_model()
        if registration is None:
            return {"status": "SKIPPED", "reason": "没有已注册的影子或正式模型"}
        bundle = load_model_bundle(registration["artifact_path"])
        features = self._model_features(fund_limit)
        eligible = features[features["audit_passed"]].copy()
        if eligible.empty:
            return {"status": "SKIPPED", "reason": "没有通过点时审计的特征"}
        scored = score_features(bundle, eligible)
        decision_source = "MODEL" if registration["status"] == "APPROVED" else "RULE"
        data_version = make_data_version().replace("fund-weekly", "fund-model-score")
        count = self.repository.replace_model_predictions(
            prediction_records(scored, data_version, decision_source)
        )
        return {
            "status": "SUCCESS",
            "predictions": count,
            "model_version": bundle.model_version,
            "decision_source": decision_source,
            "data_version": data_version,
        }

    def approve_probability_model(self, model_version: str) -> dict:
        self.repository.approve_model(model_version)
        return {"model_version": model_version, "status": "APPROVED"}

    def _model_features(
        self,
        fund_limit: int | None,
        progress_callback: Callable[[float, str], None] | None = None,
    ) -> pd.DataFrame:
        nav = self.repository.load_model_nav(fund_limit)
        metadata = self.repository.load_model_metadata()
        if progress_callback:
            progress_callback(10, "计算各基金周频点时特征")

        def report_feature_progress(processed: int, total: int) -> None:
            if progress_callback:
                percent = 10 + (processed / max(total, 1)) * 10
                progress_callback(percent, f"计算点时特征 {processed}/{total} 只基金")

        features = calculate_point_in_time_features(
            nav,
            metadata,
            progress_callback=report_feature_progress,
        )
        if features.empty:
            return features
        if progress_callback:
            progress_callback(21, "合并历史准入状态与规则状态")
        features = attach_point_in_time_eligibility(
            features, self.repository.load_model_eligibility()
        )
        states = self.repository.load_rule_states()
        if not states.empty:
            features = features.merge(states, on=["fund_id", "week_date"], how="left")
        if "rule_state" not in features:
            features["rule_state"] = "OUTSIDE"
        else:
            features["rule_state"] = features["rule_state"].fillna("OUTSIDE")
        if progress_callback:
            progress_callback(23, "执行未来数据泄漏与数据质量审计")
        return audit_feature_rows(features)


def _last_completed_friday(as_of: date) -> date:
    days_since_friday = (as_of.weekday() - 4) % 7
    if days_since_friday == 0 and as_of.weekday() == 4:
        days_since_friday = 7
    return as_of - timedelta(days=days_since_friday)
