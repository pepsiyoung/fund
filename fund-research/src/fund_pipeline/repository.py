from __future__ import annotations

from collections.abc import Iterable
from datetime import date
import json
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

    def primary_shares(self, limit: int | None = None) -> list[str]:
        limit_clause = "LIMIT :limit" if limit else ""
        with self.engine.connect() as connection:
            return list(
                connection.execute(
                    text(
                        f"""
                        SELECT primary_share_code
                        FROM fund_entity
                        WHERE lifecycle_status = 'ACTIVE'
                        ORDER BY fund_code
                        {limit_clause}
                        """
                    ),
                    {"limit": limit} if limit else {},
                ).scalars()
            )

    def funds_for_metadata(self, limit: int | None = None) -> list[str]:
        return self.primary_shares(limit)

    def upsert_metadata(self, metadata: dict[str, Any], provider: str) -> None:
        inception = metadata.get("inception_date")
        if inception is not None and not pd.isna(inception):
            inception = pd.Timestamp(inception).date()
        else:
            inception = None
        with self.engine.begin() as connection:
            fund_id = connection.execute(
                text(
                    """
                    UPDATE fund_entity
                    SET inception_date = COALESCE(:inception_date, inception_date),
                        fund_manager = :fund_manager,
                        fund_company = :fund_company,
                        latest_scale_cny = :latest_scale_cny,
                        scale_as_of = CURRENT_DATE,
                        benchmark = :benchmark,
                        current_subscription_status = :subscription_status,
                        current_redemption_status = :redemption_status,
                        metadata_source = :provider,
                        metadata_observed_at = CURRENT_TIMESTAMP,
                        updated_at = CURRENT_TIMESTAMP
                    WHERE fund_code = :fund_code
                    RETURNING id
                    """
                ),
                {
                    **metadata,
                    "inception_date": inception,
                    "provider": provider,
                },
            ).scalar_one()
            connection.execute(
                text(
                    """
                    INSERT INTO fund_metadata_snapshot(
                        fund_id, observation_date, fund_manager, fund_company,
                        scale_cny, benchmark, subscription_status,
                        redemption_status, source
                    ) VALUES (
                        :fund_id, CURRENT_DATE, :fund_manager, :fund_company,
                        :latest_scale_cny, :benchmark, :subscription_status,
                        :redemption_status, :provider
                    )
                    ON CONFLICT (fund_id, observation_date, source) DO UPDATE SET
                        fund_manager = EXCLUDED.fund_manager,
                        fund_company = EXCLUDED.fund_company,
                        scale_cny = EXCLUDED.scale_cny,
                        benchmark = EXCLUDED.benchmark,
                        subscription_status = EXCLUDED.subscription_status,
                        redemption_status = EXCLUDED.redemption_status,
                        observed_at = CURRENT_TIMESTAMP
                    """
                ),
                {**metadata, "fund_id": fund_id, "provider": provider},
            )

    def load_eligibility_inputs(self) -> pd.DataFrame:
        return pd.read_sql(
            text(
                """
                SELECT f.id AS fund_id,
                       f.fund_code,
                       f.category,
                       f.lifecycle_status,
                       f.inception_date,
                       f.fund_manager,
                       f.latest_scale_cny,
                       latest_nav.nav_date AS latest_nav_date,
                       COALESCE(latest_nav.subscription_status,
                                f.current_subscription_status) AS subscription_status,
                       COALESCE(latest_nav.redemption_status,
                                f.current_redemption_status) AS redemption_status,
                       COALESCE(coverage.observed_weeks_52, 0) AS observed_weeks_52
                FROM fund_entity f
                LEFT JOIN fund_share_class s ON s.share_code = f.primary_share_code
                LEFT JOIN LATERAL (
                    SELECT n.nav_date, n.subscription_status, n.redemption_status
                    FROM fund_nav_daily n
                    WHERE n.share_id = s.id
                    ORDER BY n.nav_date DESC
                    LIMIT 1
                ) latest_nav ON TRUE
                LEFT JOIN LATERAL (
                    SELECT COUNT(DISTINCT date_trunc('week', n.nav_date)) AS observed_weeks_52
                    FROM fund_nav_daily n
                    WHERE n.share_id = s.id
                      AND n.nav_date > CURRENT_DATE - INTERVAL '52 weeks'
                ) coverage ON TRUE
                ORDER BY f.fund_code
                """
            ),
            self.engine,
            parse_dates=["inception_date", "latest_nav_date"],
        )

    def save_eligibility(self, evaluations: list[dict[str, Any]], data_version: str) -> None:
        if not evaluations:
            return
        records = []
        for evaluation in evaluations:
            record = dict(evaluation)
            record["reasons"] = json.dumps(record["reasons"], ensure_ascii=False)
            record["data_version"] = data_version
            records.append(record)
        with self.engine.begin() as connection:
            connection.execute(
                text(
                    """
                    INSERT INTO research_eligibility_snapshot(
                        fund_id, evaluation_date, eligible, status, reasons,
                        fund_age_weeks, latest_nav_date, observed_weeks_52,
                        latest_scale_cny, subscription_status, redemption_status,
                        rule_version, data_version
                    ) VALUES (
                        :fund_id, :evaluation_date, :eligible, :status, CAST(:reasons AS JSONB),
                        :fund_age_weeks, :latest_nav_date, :observed_weeks_52,
                        :latest_scale_cny, :subscription_status, :redemption_status,
                        :rule_version, :data_version
                    )
                    ON CONFLICT (fund_id, evaluation_date, rule_version) DO UPDATE SET
                        eligible = EXCLUDED.eligible,
                        status = EXCLUDED.status,
                        reasons = EXCLUDED.reasons,
                        fund_age_weeks = EXCLUDED.fund_age_weeks,
                        latest_nav_date = EXCLUDED.latest_nav_date,
                        observed_weeks_52 = EXCLUDED.observed_weeks_52,
                        latest_scale_cny = EXCLUDED.latest_scale_cny,
                        subscription_status = EXCLUDED.subscription_status,
                        redemption_status = EXCLUDED.redemption_status,
                        data_version = EXCLUDED.data_version,
                        generated_at = CURRENT_TIMESTAMP
                    """
                ),
                records,
            )
            connection.execute(
                text(
                    """
                    UPDATE fund_entity f
                    SET current_eligible = e.eligible,
                        eligibility_status = e.status,
                        eligibility_reason = e.reason_text,
                        eligibility_checked_at = CURRENT_TIMESTAMP,
                        current_subscription_status = e.subscription_status,
                        current_redemption_status = e.redemption_status,
                        updated_at = CURRENT_TIMESTAMP
                    FROM (VALUES
                        (:fund_id, :eligible, :status, :reason_text,
                         :subscription_status, :redemption_status)
                    ) AS e(fund_id, eligible, status, reason_text,
                           subscription_status, redemption_status)
                    WHERE f.id = e.fund_id
                    """
                ),
                evaluations,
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
                        last_checked_at = CURRENT_TIMESTAMP
                    """
                ),
                records,
            )
        return len(records)

    def replace_daily_risk_snapshots(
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
                text("UPDATE fund_daily_risk_snapshot SET is_latest = FALSE WHERE fund_id = :fund_id"),
                {"fund_id": fund_id},
            )
            connection.execute(
                text(
                    """
                    INSERT INTO fund_daily_risk_snapshot(
                        fund_id, nav_date, adjusted_nav, return_1d, return_5d,
                        current_drawdown, volatility_20d, alert_level, alert_reason,
                        is_latest, data_version, rule_version
                    ) VALUES (
                        :fund_id, :nav_date, :adjusted_nav, :return_1d, :return_5d,
                        :current_drawdown, :volatility_20d, :alert_level, :alert_reason,
                        FALSE, :data_version, :rule_version
                    )
                    ON CONFLICT (fund_id, nav_date) DO UPDATE SET
                        adjusted_nav = EXCLUDED.adjusted_nav,
                        return_1d = EXCLUDED.return_1d,
                        return_5d = EXCLUDED.return_5d,
                        current_drawdown = EXCLUDED.current_drawdown,
                        volatility_20d = EXCLUDED.volatility_20d,
                        alert_level = EXCLUDED.alert_level,
                        alert_reason = EXCLUDED.alert_reason,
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
                    UPDATE fund_daily_risk_snapshot
                    SET is_latest = TRUE
                    WHERE fund_id = :fund_id
                      AND nav_date = (
                          SELECT MAX(nav_date) FROM fund_daily_risk_snapshot
                          WHERE fund_id = :fund_id
                      )
                    """
                ),
                {"fund_id": fund_id},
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
                  AND current_eligible = TRUE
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
                        eligible_count = (SELECT COUNT(*) FROM fund_entity WHERE current_eligible),
                        message = CASE WHEN EXISTS (
                            SELECT 1 FROM fund_weekly_snapshot WHERE is_latest = TRUE
                        ) THEN '基金周频研究快照已生成' ELSE '等待导入足够的历史净值' END,
                        updated_at = CURRENT_TIMESTAMP
                    WHERE id = 1
                    """
                ),
                {"data_version": data_version},
            )

    def publish_candidate_history(self, data_version: str) -> dict[str, int]:
        with self.engine.begin() as connection:
            candidate_count = connection.execute(
                text(
                    """
                    INSERT INTO research_candidate_snapshot(
                        fund_id, snapshot_date, trend_state, research_score,
                        state_reason, data_version, rule_version
                    )
                    SELECT s.fund_id, s.week_date, s.trend_state, s.research_score,
                           s.state_reason, :data_version, s.rule_version
                    FROM fund_weekly_snapshot s
                    JOIN fund_entity f ON f.id = s.fund_id
                    WHERE s.is_latest = TRUE
                      AND f.current_eligible = TRUE
                      AND s.trend_state IN ('PREPARING', 'CONFIRMED', 'HOLDING', 'COOLING')
                    ON CONFLICT (fund_id, snapshot_date, rule_version) DO UPDATE SET
                        trend_state = EXCLUDED.trend_state,
                        research_score = EXCLUDED.research_score,
                        state_reason = EXCLUDED.state_reason,
                        data_version = EXCLUDED.data_version,
                        published_at = CURRENT_TIMESTAMP
                    """
                ),
                {"data_version": data_version},
            ).rowcount
            transition_count = connection.execute(
                text(
                    """
                    WITH ordered AS (
                        SELECT fund_id, week_date, trend_state, state_reason,
                               data_version, rule_version,
                               LAG(trend_state) OVER (
                                   PARTITION BY fund_id, rule_version ORDER BY week_date
                               ) AS previous_state
                        FROM fund_weekly_snapshot
                    )
                    INSERT INTO fund_state_transition(
                        fund_id, change_date, from_state, to_state, change_reason,
                        data_version, rule_version
                    )
                    SELECT fund_id, week_date, previous_state, trend_state, state_reason,
                           data_version, rule_version
                    FROM ordered
                    WHERE previous_state IS NOT NULL
                      AND previous_state <> trend_state
                    ON CONFLICT (fund_id, change_date, rule_version) DO UPDATE SET
                        from_state = EXCLUDED.from_state,
                        to_state = EXCLUDED.to_state,
                        change_reason = EXCLUDED.change_reason,
                        data_version = EXCLUDED.data_version,
                        generated_at = CURRENT_TIMESTAMP
                    """
                )
            ).rowcount
        return {"candidates": candidate_count, "transitions": transition_count}


def _none_if_na(value: Any) -> Any:
    return None if pd.isna(value) else value
