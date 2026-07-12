from __future__ import annotations

from collections.abc import Iterable
from datetime import date
from typing import Any

import pandas as pd
from sqlalchemy import Engine, create_engine, text

from fund_pipeline.config import Settings


class FundRepository:
    def __init__(self, settings: Settings) -> None:
        self.engine: Engine = create_engine(settings.sqlalchemy_url(), pool_pre_ping=True)

    def create_import_run(self, provider: str, job_type: str, requested_count: int) -> int:
        with self.engine.begin() as connection:
            return int(
                connection.execute(
                    text(
                        """
                        INSERT INTO fund_import_run(provider, job_type, status, requested_count)
                        VALUES (:provider, :job_type, 'RUNNING', :requested_count)
                        RETURNING id
                        """
                    ),
                    {
                        "provider": provider,
                        "job_type": job_type,
                        "requested_count": requested_count,
                    },
                ).scalar_one()
            )

    def finish_import_run(
        self,
        run_id: int,
        success_count: int,
        failure_count: int,
        data_through: date | None = None,
        error_message: str | None = None,
    ) -> None:
        status = "SUCCESS" if failure_count == 0 else "PARTIAL"
        if error_message and success_count == 0:
            status = "FAILED"
        with self.engine.begin() as connection:
            connection.execute(
                text(
                    """
                    UPDATE fund_import_run
                    SET status = :status,
                        success_count = :success_count,
                        failure_count = :failure_count,
                        data_through = :data_through,
                        error_message = :error_message,
                        finished_at = CURRENT_TIMESTAMP
                    WHERE id = :run_id
                    """
                ),
                {
                    "run_id": run_id,
                    "status": status,
                    "success_count": success_count,
                    "failure_count": failure_count,
                    "data_through": data_through,
                    "error_message": error_message,
                },
            )

    def upsert_master(self, funds: pd.DataFrame, provider: str) -> tuple[int, int]:
        entity_count = 0
        share_count = 0
        with self.engine.begin() as connection:
            for entity_key, group in funds.groupby("entity_key", sort=False):
                primary = group.sort_values(["primary_priority", "share_code"]).iloc[0]
                fund_id = connection.execute(
                    text(
                        """
                        INSERT INTO fund_entity(
                            fund_code, name, category, primary_share_code, lifecycle_status
                        ) VALUES (
                            :fund_code, :name, :category, :primary_share_code, 'ACTIVE'
                        )
                        ON CONFLICT (fund_code) DO UPDATE SET
                            name = EXCLUDED.name,
                            category = EXCLUDED.category,
                            primary_share_code = EXCLUDED.primary_share_code,
                            lifecycle_status = 'ACTIVE',
                            updated_at = CURRENT_TIMESTAMP
                        RETURNING id
                        """
                    ),
                    {
                        "fund_code": primary["share_code"],
                        "name": primary["entity_name"],
                        "category": primary["category"],
                        "primary_share_code": primary["share_code"],
                    },
                ).scalar_one()
                entity_count += 1

                for row in group.to_dict("records"):
                    connection.execute(
                        text(
                            """
                            INSERT INTO fund_share_class(
                                fund_id, share_code, share_name, share_type, active, source,
                                source_updated_at
                            ) VALUES (
                                :fund_id, :share_code, :share_name, :share_type, TRUE, :source,
                                CURRENT_TIMESTAMP
                            )
                            ON CONFLICT (share_code) DO UPDATE SET
                                fund_id = EXCLUDED.fund_id,
                                share_name = EXCLUDED.share_name,
                                share_type = EXCLUDED.share_type,
                                active = TRUE,
                                source = EXCLUDED.source,
                                source_updated_at = CURRENT_TIMESTAMP,
                                updated_at = CURRENT_TIMESTAMP
                            """
                        ),
                        {
                            "fund_id": fund_id,
                            "share_code": row["share_code"],
                            "share_name": row["share_name"],
                            "share_type": _none_if_na(row.get("share_type")),
                            "source": provider,
                        },
                    )
                    share_count += 1
        return entity_count, share_count

    def primary_shares(self, limit: int) -> list[str]:
        with self.engine.connect() as connection:
            return list(
                connection.execute(
                    text(
                        """
                        SELECT primary_share_code
                        FROM fund_entity
                        WHERE lifecycle_status = 'ACTIVE'
                        ORDER BY fund_code
                        LIMIT :limit
                        """
                    ),
                    {"limit": limit},
                ).scalars()
            )

    def upsert_nav(self, nav: pd.DataFrame, provider: str) -> int:
        if nav.empty:
            return 0
        share_code = str(nav.iloc[0]["share_code"])
        records = []
        for row in nav.to_dict("records"):
            records.append(
                {
                    "share_code": share_code,
                    "nav_date": row["nav_date"].date()
                    if hasattr(row["nav_date"], "date")
                    else row["nav_date"],
                    "unit_nav": _none_if_na(row["unit_nav"]),
                    "accumulated_nav": _none_if_na(row["accumulated_nav"]),
                    "adjusted_nav": _none_if_na(row["adjusted_nav"]),
                    "daily_return": _none_if_na(row["daily_return"]),
                    "subscription_status": _none_if_na(row["subscription_status"]),
                    "redemption_status": _none_if_na(row["redemption_status"]),
                    "source": provider,
                }
            )

        with self.engine.begin() as connection:
            share_id = connection.execute(
                text("SELECT id FROM fund_share_class WHERE share_code = :share_code"),
                {"share_code": share_code},
            ).scalar_one()
            for record in records:
                record["share_id"] = share_id
            connection.execute(
                text(
                    """
                    INSERT INTO fund_nav_daily(
                        share_id, nav_date, unit_nav, accumulated_nav, adjusted_nav,
                        daily_return, subscription_status, redemption_status, source
                    ) VALUES (
                        :share_id, :nav_date, :unit_nav, :accumulated_nav, :adjusted_nav,
                        :daily_return, :subscription_status, :redemption_status, :source
                    )
                    ON CONFLICT (share_id, nav_date) DO UPDATE SET
                        unit_nav = EXCLUDED.unit_nav,
                        accumulated_nav = EXCLUDED.accumulated_nav,
                        adjusted_nav = EXCLUDED.adjusted_nav,
                        daily_return = EXCLUDED.daily_return,
                        subscription_status = EXCLUDED.subscription_status,
                        redemption_status = EXCLUDED.redemption_status,
                        source = EXCLUDED.source,
                        ingested_at = CURRENT_TIMESTAMP
                    """
                ),
                records,
            )
        return len(records)

    def load_primary_nav(self, fund_limit: int | None = None) -> pd.DataFrame:
        limit_clause = "LIMIT :limit" if fund_limit else ""
        query = text(
            f"""
            WITH selected_funds AS (
                SELECT id, fund_code, primary_share_code
                FROM fund_entity
                WHERE lifecycle_status = 'ACTIVE'
                ORDER BY fund_code
                {limit_clause}
            )
            SELECT f.id AS fund_id,
                   f.fund_code,
                   n.nav_date,
                   n.adjusted_nav
            FROM selected_funds f
            JOIN fund_share_class s ON s.share_code = f.primary_share_code
            JOIN fund_nav_daily n ON n.share_id = s.id
            ORDER BY f.id, n.nav_date
            """
        )
        params = {"limit": fund_limit} if fund_limit else {}
        return pd.read_sql(query, self.engine, params=params, parse_dates=["nav_date"])

    def replace_weekly_snapshots(
        self,
        fund_id: int,
        rows: Iterable[dict[str, Any]],
    ) -> int:
        records = list(rows)
        if not records:
            return 0
        for record in records:
            record["fund_id"] = fund_id
        with self.engine.begin() as connection:
            connection.execute(
                text("UPDATE fund_weekly_snapshot SET is_latest = FALSE WHERE fund_id = :fund_id"),
                {"fund_id": fund_id},
            )
            connection.execute(
                text(
                    """
                    INSERT INTO fund_weekly_snapshot(
                        fund_id, week_date, adjusted_nav, return_4w, return_13w,
                        return_26w, return_52w, distance_52w_high, current_drawdown,
                        ma_13w, ma_26w, ma_52w, trend_state, state_reason,
                        research_score, is_latest, data_version, rule_version
                    ) VALUES (
                        :fund_id, :week_date, :adjusted_nav, :return_4w, :return_13w,
                        :return_26w, :return_52w, :distance_52w_high, :current_drawdown,
                        :ma_13w, :ma_26w, :ma_52w, :trend_state, :state_reason,
                        :research_score, FALSE, :data_version, :rule_version
                    )
                    ON CONFLICT (fund_id, week_date) DO UPDATE SET
                        adjusted_nav = EXCLUDED.adjusted_nav,
                        return_4w = EXCLUDED.return_4w,
                        return_13w = EXCLUDED.return_13w,
                        return_26w = EXCLUDED.return_26w,
                        return_52w = EXCLUDED.return_52w,
                        distance_52w_high = EXCLUDED.distance_52w_high,
                        current_drawdown = EXCLUDED.current_drawdown,
                        ma_13w = EXCLUDED.ma_13w,
                        ma_26w = EXCLUDED.ma_26w,
                        ma_52w = EXCLUDED.ma_52w,
                        trend_state = EXCLUDED.trend_state,
                        state_reason = EXCLUDED.state_reason,
                        research_score = EXCLUDED.research_score,
                        data_version = EXCLUDED.data_version,
                        rule_version = EXCLUDED.rule_version,
                        generated_at = CURRENT_TIMESTAMP
                    """
                ),
                records,
            )
            connection.execute(
                text(
                    """
                    UPDATE fund_weekly_snapshot
                    SET is_latest = TRUE
                    WHERE fund_id = :fund_id
                      AND week_date = (
                          SELECT MAX(week_date)
                          FROM fund_weekly_snapshot
                          WHERE fund_id = :fund_id
                      )
                    """
                ),
                {"fund_id": fund_id},
            )
        return len(records)

    def publish_dataset_status(self, data_version: str) -> None:
        with self.engine.begin() as connection:
            connection.execute(
                text(
                    """
                    UPDATE research_dataset_status
                    SET status = CASE WHEN EXISTS (
                            SELECT 1 FROM fund_weekly_snapshot WHERE is_latest = TRUE
                        ) THEN 'READY' ELSE 'EMPTY' END,
                        data_through = (
                            SELECT MAX(week_date) FROM fund_weekly_snapshot WHERE is_latest = TRUE
                        ),
                        data_version = :data_version,
                        fund_count = (SELECT COUNT(*) FROM fund_entity),
                        eligible_count = (
                            SELECT COUNT(*) FROM fund_weekly_snapshot WHERE is_latest = TRUE
                        ),
                        message = CASE WHEN EXISTS (
                            SELECT 1 FROM fund_weekly_snapshot WHERE is_latest = TRUE
                        ) THEN '基金周频研究快照已生成' ELSE '等待导入足够的历史净值' END,
                        updated_at = CURRENT_TIMESTAMP
                    WHERE id = 1
                    """
                ),
                {"data_version": data_version},
            )


def _none_if_na(value: Any) -> Any:
    return None if pd.isna(value) else value
