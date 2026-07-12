from __future__ import annotations

from datetime import date

import pandas as pd

from fund_pipeline.features import (
    calculate_weekly_features,
    make_data_version,
    snapshot_records,
)
from fund_pipeline.eligibility import evaluate_fund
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

    def sync_nav(self, limit: int) -> dict:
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

    def sync_metadata(self, limit: int) -> dict:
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

    def build_weekly(self, fund_limit: int | None = None) -> dict:
        daily = self.repository.load_primary_nav(fund_limit)
        data_version = make_data_version()
        processed = 0
        snapshot_count = 0

        for fund_id, group in daily.groupby("fund_id"):
            weekly = calculate_weekly_features(group, data_version)
            snapshot_count += self.repository.replace_weekly_snapshots(
                int(fund_id), snapshot_records(weekly)
            )
            processed += 1

        self.repository.publish_dataset_status(data_version)
        return {
            "funds": processed,
            "snapshots": snapshot_count,
            "data_version": data_version,
        }
