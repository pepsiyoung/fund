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
        return self.upsert_nav_with_stats(nav, provider)["received"]

    def upsert_nav_with_stats(self, nav: pd.DataFrame, provider: str) -> dict[str, int]:
        if nav.empty:
            return {"received": 0, "inserted": 0, "updated": 0, "unchanged": 0}
        share_code = str(nav.iloc[0]["share_code"])
        records = []
        deduplicated = nav.drop_duplicates("nav_date", keep="last")
        for row in deduplicated.to_dict("records"):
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
                    CREATE TEMP TABLE tmp_nav_import (
                        share_id BIGINT NOT NULL,
                        nav_date DATE NOT NULL,
                        unit_nav NUMERIC(18, 8),
                        accumulated_nav NUMERIC(18, 8),
                        adjusted_nav NUMERIC(18, 8),
                        daily_return NUMERIC(18, 8),
                        subscription_status VARCHAR(40),
                        redemption_status VARCHAR(40),
                        source VARCHAR(40) NOT NULL
                    ) ON COMMIT DROP
                    """
                )
            )
            connection.execute(
                text(
                    """
                    INSERT INTO tmp_nav_import(
                        share_id, nav_date, unit_nav, accumulated_nav, adjusted_nav,
                        daily_return, subscription_status, redemption_status, source
                    ) VALUES (
                        :share_id, :nav_date, :unit_nav, :accumulated_nav, :adjusted_nav,
                        :daily_return, :subscription_status, :redemption_status, :source
                    )
                    """
                ),
                records,
            )
            counts = connection.execute(
                text(
                    """
                    SELECT COUNT(*) FILTER (WHERE n.id IS NULL) AS inserted,
                           COUNT(*) FILTER (
                             WHERE n.id IS NOT NULL AND (
                               n.unit_nav IS DISTINCT FROM t.unit_nav OR
                               n.accumulated_nav IS DISTINCT FROM t.accumulated_nav OR
                               n.adjusted_nav IS DISTINCT FROM t.adjusted_nav OR
                               n.daily_return IS DISTINCT FROM t.daily_return OR
                               n.subscription_status IS DISTINCT FROM t.subscription_status OR
                               n.redemption_status IS DISTINCT FROM t.redemption_status
                             )
                           ) AS updated
                    FROM tmp_nav_import t
                    LEFT JOIN fund_nav_daily n
                      ON n.share_id = t.share_id AND n.nav_date = t.nav_date
                    """
                )
            ).mappings().one()
            inserted = int(counts["inserted"] or 0)
            updated = int(counts["updated"] or 0)
            connection.execute(
                text(
                    """
                    INSERT INTO fund_nav_daily(
                        share_id, nav_date, unit_nav, accumulated_nav, adjusted_nav,
                        daily_return, subscription_status, redemption_status, source
                    )
                    SELECT share_id, nav_date, unit_nav, accumulated_nav, adjusted_nav,
                           daily_return, subscription_status, redemption_status, source
                    FROM tmp_nav_import
                    ON CONFLICT (share_id, nav_date) DO UPDATE SET
                        unit_nav = EXCLUDED.unit_nav,
                        accumulated_nav = EXCLUDED.accumulated_nav,
                        adjusted_nav = EXCLUDED.adjusted_nav,
                        daily_return = EXCLUDED.daily_return,
                        subscription_status = EXCLUDED.subscription_status,
                        redemption_status = EXCLUDED.redemption_status,
                        source = EXCLUDED.source,
                        last_checked_at = CURRENT_TIMESTAMP
                    WHERE fund_nav_daily.unit_nav IS DISTINCT FROM EXCLUDED.unit_nav
                       OR fund_nav_daily.accumulated_nav IS DISTINCT FROM EXCLUDED.accumulated_nav
                       OR fund_nav_daily.adjusted_nav IS DISTINCT FROM EXCLUDED.adjusted_nav
                       OR fund_nav_daily.daily_return IS DISTINCT FROM EXCLUDED.daily_return
                       OR fund_nav_daily.subscription_status IS DISTINCT FROM EXCLUDED.subscription_status
                       OR fund_nav_daily.redemption_status IS DISTINCT FROM EXCLUDED.redemption_status
                    """
                )
            )
            unchanged = len(records) - inserted - updated
            if unchanged:
                connection.execute(
                    text(
                        """
                        UPDATE fund_nav_daily n
                        SET last_checked_at = CURRENT_TIMESTAMP
                        FROM tmp_nav_import t
                        WHERE n.share_id = t.share_id AND n.nav_date = t.nav_date
                          AND n.unit_nav IS NOT DISTINCT FROM t.unit_nav
                          AND n.accumulated_nav IS NOT DISTINCT FROM t.accumulated_nav
                          AND n.adjusted_nav IS NOT DISTINCT FROM t.adjusted_nav
                          AND n.daily_return IS NOT DISTINCT FROM t.daily_return
                          AND n.subscription_status IS NOT DISTINCT FROM t.subscription_status
                          AND n.redemption_status IS NOT DISTINCT FROM t.redemption_status
                        """
                    )
                )
        return {
            "received": len(records),
            "inserted": inserted,
            "updated": updated,
            "unchanged": unchanged,
        }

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

    def load_primary_weekly_nav(self, fund_limit: int | None = None) -> pd.DataFrame:
        """Load one point per fund/week for the formal weekly state calculation."""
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
            CROSS JOIN LATERAL (
                SELECT DISTINCT ON (DATE_TRUNC('week', nav_date))
                       nav_date, adjusted_nav
                FROM fund_nav_daily
                WHERE share_id = s.id
                ORDER BY DATE_TRUNC('week', nav_date), nav_date DESC
            ) n
            ORDER BY f.id, n.nav_date
            """
        )
        params = {"limit": fund_limit} if fund_limit else {}
        return pd.read_sql(query, self.engine, params=params, parse_dates=["nav_date"])

    def load_daily_risk_nav(self, fund_limit: int | None = None) -> pd.DataFrame:
        """Load only the 21 observations needed for today's risk snapshot.

        The all-history high is calculated in PostgreSQL so the worker does not
        materialize every historical NAV row in memory.
        """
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
                   recent.nav_date,
                   recent.adjusted_nav,
                   high.historical_high
            FROM selected_funds f
            JOIN fund_share_class s ON s.share_code = f.primary_share_code
            CROSS JOIN LATERAL (
                SELECT MAX(n.adjusted_nav) AS historical_high
                FROM fund_nav_daily n
                WHERE n.share_id = s.id
            ) high
            CROSS JOIN LATERAL (
                SELECT n.nav_date, n.adjusted_nav
                FROM fund_nav_daily n
                WHERE n.share_id = s.id
                ORDER BY n.nav_date DESC
                LIMIT 21
            ) recent
            ORDER BY f.id, recent.nav_date
            """
        )
        params = {"limit": fund_limit} if fund_limit else {}
        return pd.read_sql(query, self.engine, params=params, parse_dates=["nav_date"])

    def load_model_nav(self, fund_limit: int | None = None) -> pd.DataFrame:
        limit_clause = "LIMIT :limit" if fund_limit else ""
        query = text(
            f"""
            WITH selected_funds AS (
                SELECT id, fund_code, category, primary_share_code
                FROM fund_entity
                ORDER BY fund_code
                {limit_clause}
            ), weekly_nav AS (
                SELECT DISTINCT ON (f.id, DATE_TRUNC('week', n.nav_date))
                       f.id AS fund_id,
                       f.fund_code,
                       f.category,
                       n.nav_date,
                       n.adjusted_nav
                FROM selected_funds f
                JOIN fund_share_class s ON s.share_code = f.primary_share_code
                JOIN fund_nav_daily n ON n.share_id = s.id
                ORDER BY f.id, DATE_TRUNC('week', n.nav_date), n.nav_date DESC
            )
            SELECT fund_id, fund_code, category, nav_date, adjusted_nav
            FROM weekly_nav
            ORDER BY fund_id, nav_date
            """
        )
        params = {"limit": fund_limit} if fund_limit else {}
        return pd.read_sql(query, self.engine, params=params, parse_dates=["nav_date"])

    def load_model_metadata(self) -> pd.DataFrame:
        return pd.read_sql(
            text(
                """
                SELECT fund_id, observation_date, fund_manager, scale_cny,
                       subscription_status, redemption_status, observed_at
                FROM fund_metadata_snapshot
                ORDER BY fund_id, observation_date
                """
            ),
            self.engine,
            parse_dates=["observation_date", "observed_at"],
        )

    def load_model_eligibility(self) -> pd.DataFrame:
        return pd.read_sql(
            text(
                """
                SELECT fund_id, evaluation_date, eligible
                FROM research_eligibility_snapshot
                ORDER BY fund_id, evaluation_date
                """
            ),
            self.engine,
            parse_dates=["evaluation_date"],
        )

    def load_rule_states(self) -> pd.DataFrame:
        return pd.read_sql(
            text(
                """
                SELECT fund_id, week_date, trend_state AS rule_state
                FROM fund_weekly_snapshot
                ORDER BY fund_id, week_date
                """
            ),
            self.engine,
            parse_dates=["week_date"],
        )

    def save_model_dataset(
        self,
        features: Iterable[dict[str, Any]],
        labels: Iterable[dict[str, Any]],
    ) -> tuple[int, int]:
        feature_rows = list(features)
        label_rows = list(labels)
        with self.engine.begin() as connection:
            if feature_rows:
                connection.execute(
                    text(
                        """
                        INSERT INTO fund_model_feature_snapshot(
                            fund_id, week_date, feature_values, audit_passed,
                            audit_reasons, feature_version, data_version
                        ) VALUES (
                            :fund_id, :week_date, CAST(:feature_values AS JSONB),
                            :audit_passed, CAST(:audit_reasons AS JSONB),
                            :feature_version, :data_version
                        )
                        ON CONFLICT (fund_id, week_date, feature_version) DO UPDATE SET
                            feature_values = EXCLUDED.feature_values,
                            audit_passed = EXCLUDED.audit_passed,
                            audit_reasons = EXCLUDED.audit_reasons,
                            data_version = EXCLUDED.data_version,
                            generated_at = CURRENT_TIMESTAMP
                        """
                    ),
                    feature_rows,
                )
            if label_rows:
                connection.execute(
                    text(
                        """
                        INSERT INTO fund_wave_label(
                            fund_id, week_date, safe_m1, safe_m1_mature,
                            m2, m2_mature, m3, m3_mature,
                            drawdown_12_before_m1, target_weeks_m1,
                            label_version, data_version
                        ) VALUES (
                            :fund_id, :week_date, :safe_m1, :safe_m1_mature,
                            :m2, :m2_mature, :m3, :m3_mature,
                            :drawdown_12_before_m1, :target_weeks_m1,
                            :label_version, :data_version
                        )
                        ON CONFLICT (fund_id, week_date, label_version) DO UPDATE SET
                            safe_m1 = EXCLUDED.safe_m1,
                            safe_m1_mature = EXCLUDED.safe_m1_mature,
                            m2 = EXCLUDED.m2,
                            m2_mature = EXCLUDED.m2_mature,
                            m3 = EXCLUDED.m3,
                            m3_mature = EXCLUDED.m3_mature,
                            drawdown_12_before_m1 = EXCLUDED.drawdown_12_before_m1,
                            target_weeks_m1 = EXCLUDED.target_weeks_m1,
                            data_version = EXCLUDED.data_version,
                            generated_at = CURRENT_TIMESTAMP
                        """
                    ),
                    label_rows,
                )
        return len(feature_rows), len(label_rows)

    def load_model_training_dataset(self) -> pd.DataFrame:
        frame = pd.read_sql(
            text(
                """
                SELECT f.fund_id, f.week_date, e.category,
                       f.feature_values, f.audit_passed,
                       l.safe_m1, l.safe_m1_mature,
                       l.m2, l.m2_mature, l.m3, l.m3_mature,
                       l.drawdown_12_before_m1, l.target_weeks_m1,
                       s.trend_state AS rule_state
                FROM fund_model_feature_snapshot f
                JOIN fund_wave_label l
                  ON l.fund_id = f.fund_id AND l.week_date = f.week_date
                JOIN fund_entity e ON e.id = f.fund_id
                LEFT JOIN fund_weekly_snapshot s
                  ON s.fund_id = f.fund_id AND s.week_date = f.week_date
                WHERE f.feature_version = (
                    SELECT feature_version FROM fund_model_feature_snapshot
                    ORDER BY generated_at DESC LIMIT 1
                )
                  AND l.label_version = (
                    SELECT label_version FROM fund_wave_label
                    ORDER BY generated_at DESC LIMIT 1
                  )
                """
            ),
            self.engine,
            parse_dates=["week_date"],
        )
        if frame.empty:
            return frame
        values = pd.json_normalize(frame.pop("feature_values"))
        return pd.concat([frame.reset_index(drop=True), values.reset_index(drop=True)], axis=1)

    def register_model(
        self,
        model_version: str,
        feature_version: str,
        label_version: str,
        trained_through: date,
        artifact_path: str,
        artifact_sha256: str,
        thresholds: dict[str, Any],
        metrics: dict[str, Any],
        promotion_eligible: bool,
    ) -> None:
        with self.engine.begin() as connection:
            connection.execute(
                text(
                    """
                    INSERT INTO research_model_registry(
                        model_version, feature_version, label_version, status,
                        trained_through, artifact_path, artifact_sha256,
                        thresholds, metrics, promotion_eligible
                    ) VALUES (
                        :model_version, :feature_version, :label_version, 'SHADOW',
                        :trained_through, :artifact_path, :artifact_sha256,
                        CAST(:thresholds AS JSONB), CAST(:metrics AS JSONB),
                        :promotion_eligible
                    )
                    ON CONFLICT (model_version) DO UPDATE SET
                        artifact_path = EXCLUDED.artifact_path,
                        artifact_sha256 = EXCLUDED.artifact_sha256,
                        thresholds = EXCLUDED.thresholds,
                        metrics = EXCLUDED.metrics,
                        promotion_eligible = EXCLUDED.promotion_eligible
                    """
                ),
                {
                    "model_version": model_version,
                    "feature_version": feature_version,
                    "label_version": label_version,
                    "trained_through": trained_through,
                    "artifact_path": artifact_path,
                    "artifact_sha256": artifact_sha256,
                    "thresholds": json.dumps(thresholds),
                    "metrics": json.dumps(metrics),
                    "promotion_eligible": promotion_eligible,
                },
            )

    def latest_shadow_model(self) -> dict[str, Any] | None:
        with self.engine.connect() as connection:
            row = connection.execute(
                text(
                    """
                    SELECT model_version, artifact_path, status
                    FROM research_model_registry
                    WHERE status IN ('APPROVED', 'SHADOW')
                    ORDER BY CASE status WHEN 'APPROVED' THEN 0 ELSE 1 END, created_at DESC
                    LIMIT 1
                    """
                )
            ).mappings().first()
        return dict(row) if row else None

    def approve_model(self, model_version: str) -> None:
        with self.engine.begin() as connection:
            candidate = connection.execute(
                text(
                    """
                    SELECT promotion_eligible
                    FROM research_model_registry
                    WHERE model_version = :model_version
                    FOR UPDATE
                    """
                ),
                {"model_version": model_version},
            ).mappings().first()
            if candidate is None:
                raise ValueError(f"model is not registered: {model_version}")
            if not candidate["promotion_eligible"]:
                raise ValueError("model has not passed the immutable holdout promotion gates")
            connection.execute(
                text(
                    """
                    UPDATE research_model_registry
                    SET status = 'ARCHIVED'
                    WHERE status = 'APPROVED' AND model_version <> :model_version
                    """
                ),
                {"model_version": model_version},
            )
            connection.execute(
                text(
                    """
                    UPDATE research_model_registry
                    SET status = 'APPROVED', approved_at = CURRENT_TIMESTAMP
                    WHERE model_version = :model_version
                    """
                ),
                {"model_version": model_version},
            )

    def claim_model_training_request(self) -> dict[str, Any] | None:
        with self.engine.begin() as connection:
            row = connection.execute(
                text(
                    """
                    SELECT id, minimum_positive_samples
                    FROM model_training_run
                    WHERE status = 'QUEUED'
                    ORDER BY requested_at
                    FOR UPDATE SKIP LOCKED
                    LIMIT 1
                    """
                )
            ).mappings().first()
            if row is None:
                return None
            connection.execute(
                text(
                    """
                    UPDATE model_training_run
                    SET status = 'RUNNING', phase = 'BUILDING_DATASET', progress_percent = 5,
                        current_step = '刷新点时特征与成熟标签',
                        started_at = CURRENT_TIMESTAMP, updated_at = CURRENT_TIMESTAMP,
                        error_message = NULL
                    WHERE id = :id
                    """
                ),
                {"id": row["id"]},
            )
            return dict(row)

    def update_model_training_progress(
        self, run_id: int, phase: str, percent: float, current_step: str
    ) -> None:
        with self.engine.begin() as connection:
            connection.execute(
                text(
                    """
                    UPDATE model_training_run
                    SET phase = :phase, progress_percent = :percent,
                        current_step = :current_step, updated_at = CURRENT_TIMESTAMP
                    WHERE id = :run_id AND status = 'RUNNING'
                    """
                ),
                {
                    "run_id": run_id,
                    "phase": phase,
                    "percent": percent,
                    "current_step": current_step,
                },
            )

    def recover_interrupted_model_training(self) -> list[int]:
        """Fail runs whose worker disappeared so the UI cannot stay RUNNING forever."""
        reason = (
            "训练服务在任务执行期间重启，当前训练进程已中断；"
            "系统已自动将孤儿任务标记为失败，请重新发起训练。"
        )
        with self.engine.begin() as connection:
            rows = connection.execute(
                text(
                    """
                    UPDATE model_training_run
                    SET status = 'FAILED', phase = 'FAILED',
                        current_step = '训练进程中断', error_message = :reason,
                        updated_at = CURRENT_TIMESTAMP, finished_at = CURRENT_TIMESTAMP
                    WHERE status = 'RUNNING'
                    RETURNING id
                    """
                ),
                {"reason": reason},
            ).scalars().all()
        return [int(run_id) for run_id in rows]

    def enqueue_data_acquisition(self, source: str = "SCHEDULED") -> int | None:
        with self.engine.begin() as connection:
            return connection.execute(
                text(
                    """
                    INSERT INTO data_acquisition_run(status, phase, request_source)
                    SELECT 'QUEUED', 'QUEUED', CAST(:source AS VARCHAR)
                    WHERE CAST(:source AS VARCHAR) <> 'SCHEDULED' OR NOT EXISTS (
                      SELECT 1 FROM data_acquisition_run
                      WHERE requested_at::DATE = CURRENT_DATE
                        AND status <> 'FAILED'
                    )
                    ON CONFLICT DO NOTHING
                    RETURNING id
                    """
                ),
                {"source": source},
            ).scalar_one_or_none()

    def has_active_data_acquisition(self) -> bool:
        with self.engine.connect() as connection:
            return bool(
                connection.execute(
                    text(
                        """
                        SELECT EXISTS (
                          SELECT 1 FROM data_acquisition_run
                          WHERE status IN ('QUEUED', 'RUNNING', 'PAUSE_REQUESTED', 'PAUSED')
                        )
                        """
                    )
                ).scalar_one()
            )

    def claim_data_acquisition_run(self) -> dict[str, Any] | None:
        with self.engine.begin() as connection:
            row = connection.execute(
                text(
                    """
                    SELECT id, total_funds
                    FROM data_acquisition_run
                    WHERE status = 'QUEUED'
                    ORDER BY requested_at
                    FOR UPDATE SKIP LOCKED
                    LIMIT 1
                    """
                )
            ).mappings().first()
            if row is None:
                return None
            phase = "DISCOVERING" if int(row["total_funds"]) == 0 else "FETCHING"
            connection.execute(
                text(
                    """
                    UPDATE data_acquisition_run
                    SET status = 'RUNNING', phase = :phase,
                        started_at = COALESCE(started_at, CURRENT_TIMESTAMP),
                        updated_at = CURRENT_TIMESTAMP
                    WHERE id = :id
                    """
                ),
                {"id": row["id"], "phase": phase},
            )
            return {"id": int(row["id"]), "phase": phase}

    def prepare_data_acquisition_items(self, run_id: int) -> int:
        with self.engine.begin() as connection:
            connection.execute(
                text(
                    """
                    INSERT INTO data_acquisition_item(run_id, fund_id, fund_code, fund_name)
                    SELECT :run_id, id, fund_code, name
                    FROM fund_entity
                    WHERE lifecycle_status = 'ACTIVE'
                      AND category IN ('EQUITY', 'EQUITY_HYBRID', 'INDEX_EQUITY')
                    ON CONFLICT (run_id, fund_id) DO NOTHING
                    """
                ),
                {"run_id": run_id},
            )
            total = int(
                connection.execute(
                    text("SELECT COUNT(*) FROM data_acquisition_item WHERE run_id = :run_id"),
                    {"run_id": run_id},
                ).scalar_one()
            )
            connection.execute(
                text(
                    """
                    UPDATE data_acquisition_run
                    SET total_funds = :total, phase = 'FETCHING', updated_at = CURRENT_TIMESTAMP
                    WHERE id = :run_id
                    """
                ),
                {"run_id": run_id, "total": total},
            )
            if connection.execute(
                text("SELECT to_regclass('data_acquisition_statistics')")
            ).scalar_one_or_none() is not None:
                connection.execute(
                    text(
                        """
                        UPDATE data_acquisition_statistics
                        SET fund_count = (SELECT COUNT(*) FROM fund_entity),
                            updated_at = CURRENT_TIMESTAMP
                        WHERE id = 1
                        """
                    )
                )
            return total

    def next_data_acquisition_item(self, run_id: int) -> dict[str, Any] | None:
        with self.engine.begin() as connection:
            status = connection.execute(
                text("SELECT status FROM data_acquisition_run WHERE id = :run_id FOR UPDATE"),
                {"run_id": run_id},
            ).scalar_one()
            if status == "PAUSE_REQUESTED":
                connection.execute(
                    text(
                        """
                        UPDATE data_acquisition_run
                        SET status = 'PAUSED', phase = 'PAUSED', current_fund_code = NULL,
                            current_fund_name = NULL, updated_at = CURRENT_TIMESTAMP
                        WHERE id = :run_id
                        """
                    ),
                    {"run_id": run_id},
                )
                return None
            if status != "RUNNING":
                return None
            row = connection.execute(
                text(
                    """
                    SELECT id, fund_id, fund_code, fund_name
                    FROM data_acquisition_item
                    WHERE run_id = :run_id AND status = 'PENDING'
                    ORDER BY id
                    FOR UPDATE SKIP LOCKED
                    LIMIT 1
                    """
                ),
                {"run_id": run_id},
            ).mappings().first()
            if row is None:
                return None
            connection.execute(
                text(
                    """
                    UPDATE data_acquisition_item
                    SET status = 'RUNNING', started_at = CURRENT_TIMESTAMP
                    WHERE id = :id
                    """
                ),
                {"id": row["id"]},
            )
            connection.execute(
                text(
                    """
                    UPDATE data_acquisition_run
                    SET current_fund_code = :fund_code, current_fund_name = :fund_name,
                        updated_at = CURRENT_TIMESTAMP
                    WHERE id = :run_id
                    """
                ),
                {"run_id": run_id, "fund_code": row["fund_code"], "fund_name": row["fund_name"]},
            )
            return dict(row)

    def finish_data_acquisition_item(
        self,
        run_id: int,
        item_id: int,
        stats: dict[str, Any] | None = None,
        error_message: str | None = None,
    ) -> None:
        values = stats or {}
        success = error_message is None
        with self.engine.begin() as connection:
            connection.execute(
                text(
                    """
                    UPDATE data_acquisition_item
                    SET status = :status, rows_received = :received, rows_inserted = :inserted,
                        rows_updated = :updated, rows_unchanged = :unchanged,
                        earliest_nav_date = :earliest, latest_nav_date = :latest,
                        error_message = :error, finished_at = CURRENT_TIMESTAMP
                    WHERE id = :item_id AND status = 'RUNNING'
                    """
                ),
                {
                    "item_id": item_id,
                    "status": "SUCCESS" if success else "FAILED",
                    "received": int(values.get("received", 0)),
                    "inserted": int(values.get("inserted", 0)),
                    "updated": int(values.get("updated", 0)),
                    "unchanged": int(values.get("unchanged", 0)),
                    "earliest": values.get("earliest"),
                    "latest": values.get("latest"),
                    "error": error_message[:2000] if error_message else None,
                },
            )
            connection.execute(
                text(
                    """
                    UPDATE data_acquisition_run r
                    SET processed_funds = x.processed,
                        success_funds = x.success,
                        failed_funds = x.failed,
                        rows_received = x.received,
                        rows_inserted = x.inserted,
                        rows_updated = x.updated,
                        rows_unchanged = x.unchanged,
                        earliest_nav_date = x.earliest,
                        latest_nav_date = x.latest,
                        error_message = x.errors,
                        updated_at = CURRENT_TIMESTAMP
                    FROM (
                      SELECT COUNT(*) FILTER (WHERE status IN ('SUCCESS', 'FAILED')) AS processed,
                             COUNT(*) FILTER (WHERE status = 'SUCCESS') AS success,
                             COUNT(*) FILTER (WHERE status = 'FAILED') AS failed,
                             COALESCE(SUM(rows_received), 0) AS received,
                             COALESCE(SUM(rows_inserted), 0) AS inserted,
                             COALESCE(SUM(rows_updated), 0) AS updated,
                             COALESCE(SUM(rows_unchanged), 0) AS unchanged,
                             MIN(earliest_nav_date) AS earliest,
                             MAX(latest_nav_date) AS latest,
                             LEFT(STRING_AGG(error_message, E'\n' ORDER BY id)
                               FILTER (WHERE error_message IS NOT NULL), 4000) AS errors
                      FROM data_acquisition_item WHERE run_id = :run_id
                    ) x
                    WHERE r.id = :run_id
                    """
                ),
                {"run_id": run_id},
            )
            if connection.execute(
                text("SELECT to_regclass('data_acquisition_statistics')")
            ).scalar_one_or_none() is not None:
                connection.execute(
                    text(
                        """
                        UPDATE data_acquisition_statistics
                        SET nav_row_count = nav_row_count + :inserted,
                            metadata_snapshot_count = (SELECT COUNT(*) FROM fund_metadata_snapshot),
                            revision_count = (SELECT COUNT(*) FROM fund_nav_revision),
                            earliest_nav_date = CASE
                              WHEN CAST(:earliest AS DATE) IS NULL THEN earliest_nav_date
                              WHEN earliest_nav_date IS NULL THEN CAST(:earliest AS DATE)
                              ELSE LEAST(earliest_nav_date, CAST(:earliest AS DATE))
                            END,
                            latest_nav_date = CASE
                              WHEN CAST(:latest AS DATE) IS NULL THEN latest_nav_date
                              WHEN latest_nav_date IS NULL THEN CAST(:latest AS DATE)
                              ELSE GREATEST(latest_nav_date, CAST(:latest AS DATE))
                            END,
                            last_checked_at = CURRENT_TIMESTAMP,
                            updated_at = CURRENT_TIMESTAMP
                        WHERE id = 1
                        """
                    ),
                    {
                        "inserted": int(values.get("inserted", 0)),
                        "earliest": values.get("earliest"),
                        "latest": values.get("latest"),
                    },
                )

    def finish_data_acquisition_run(
        self, run_id: int, error_message: str | None = None
    ) -> None:
        with self.engine.begin() as connection:
            if error_message:
                connection.execute(
                    text(
                        """
                        UPDATE data_acquisition_run
                        SET status = 'FAILED', phase = 'FAILED', error_message = :error,
                            current_fund_code = NULL, current_fund_name = NULL,
                            updated_at = CURRENT_TIMESTAMP, finished_at = CURRENT_TIMESTAMP
                        WHERE id = :run_id
                        """
                    ),
                    {"run_id": run_id, "error": error_message[:4000]},
                )
                return
            remaining = int(
                connection.execute(
                    text(
                        """
                        SELECT COUNT(*) FROM data_acquisition_item
                        WHERE run_id = :run_id AND status IN ('PENDING', 'RUNNING')
                        """
                    ),
                    {"run_id": run_id},
                ).scalar_one()
            )
            status = connection.execute(
                text("SELECT status FROM data_acquisition_run WHERE id = :run_id"),
                {"run_id": run_id},
            ).scalar_one()
            if remaining == 0 and status == "RUNNING":
                connection.execute(
                    text(
                        """
                        UPDATE data_acquisition_run
                        SET status = 'SUCCESS', phase = 'COMPLETE',
                            current_fund_code = NULL, current_fund_name = NULL,
                            updated_at = CURRENT_TIMESTAMP, finished_at = CURRENT_TIMESTAMP
                        WHERE id = :run_id
                        """
                    ),
                    {"run_id": run_id},
                )

    def update_data_acquisition_phase(self, run_id: int, phase: str) -> None:
        with self.engine.begin() as connection:
            connection.execute(
                text(
                    """
                    UPDATE data_acquisition_run
                    SET phase = :phase, current_fund_code = NULL, current_fund_name = NULL,
                        updated_at = CURRENT_TIMESTAMP
                    WHERE id = :run_id AND status = 'RUNNING'
                    """
                ),
                {"run_id": run_id, "phase": phase},
            )

    def data_acquisition_status(self, run_id: int) -> str:
        with self.engine.connect() as connection:
            return str(
                connection.execute(
                    text("SELECT status FROM data_acquisition_run WHERE id = :run_id"),
                    {"run_id": run_id},
                ).scalar_one()
            )

    def recover_interrupted_data_acquisition(self) -> None:
        with self.engine.begin() as connection:
            connection.execute(
                text(
                    """
                    UPDATE data_acquisition_item i
                    SET status = 'PENDING', started_at = NULL
                    FROM data_acquisition_run r
                    WHERE i.run_id = r.id AND i.status = 'RUNNING'
                      AND r.status IN ('RUNNING', 'PAUSE_REQUESTED')
                    """
                )
            )
            connection.execute(
                text(
                    """
                    UPDATE data_acquisition_run
                    SET status = CASE WHEN status = 'PAUSE_REQUESTED' THEN 'PAUSED' ELSE 'QUEUED' END,
                        phase = CASE WHEN status = 'PAUSE_REQUESTED' THEN 'PAUSED' ELSE 'FETCHING' END,
                        current_fund_code = NULL, current_fund_name = NULL,
                        updated_at = CURRENT_TIMESTAMP
                    WHERE status IN ('RUNNING', 'PAUSE_REQUESTED')
                    """
                )
            )

    def finish_model_training_request(
        self,
        run_id: int,
        result: dict[str, Any] | None = None,
        error_message: str | None = None,
    ) -> None:
        success = result is not None and error_message is None
        with self.engine.begin() as connection:
            connection.execute(
                text(
                    """
                    UPDATE model_training_run
                    SET status = :status,
                        phase = :phase,
                        progress_percent = :progress,
                        current_step = :current_step,
                        sample_count = :sample_count,
                        positive_sample_count = :positive_sample_count,
                        model_version = :model_version,
                        metrics = CAST(:metrics AS JSONB),
                        error_message = :error_message,
                        updated_at = CURRENT_TIMESTAMP, finished_at = CURRENT_TIMESTAMP
                    WHERE id = :run_id AND status = 'RUNNING'
                    """
                ),
                {
                    "run_id": run_id,
                    "status": "SUCCESS" if success else "FAILED",
                    "phase": "COMPLETE" if success else "FAILED",
                    "progress": 100 if success else 0,
                    "current_step": "训练与留出集评估完成" if success else "训练失败",
                    "sample_count": result.get("training_samples") if result else None,
                    "positive_sample_count": result.get("positive_samples") if result else None,
                    "model_version": result.get("model_version") if result else None,
                    "metrics": json.dumps(result.get("metrics", {})) if result else None,
                    "error_message": error_message[:2000] if error_message else None,
                },
            )

    def replace_model_predictions(self, rows: Iterable[dict[str, Any]]) -> int:
        records = list(rows)
        if not records:
            return 0
        fund_ids = sorted({record["fund_id"] for record in records})
        with self.engine.begin() as connection:
            connection.execute(
                text("UPDATE fund_model_prediction SET is_latest = FALSE WHERE fund_id = ANY(:fund_ids)"),
                {"fund_ids": fund_ids},
            )
            connection.execute(
                text(
                    """
                    INSERT INTO fund_model_prediction(
                        fund_id, prediction_date, safe_m1_probability,
                        drawdown_12_probability, m2_probability, m3_probability,
                        model_state, model_state_reason, decision_source, top_drivers,
                        model_version, feature_version, data_version, is_latest
                    ) VALUES (
                        :fund_id, :prediction_date, :safe_m1_probability,
                        :drawdown_12_probability, :m2_probability, :m3_probability,
                        :model_state, :model_state_reason, :decision_source,
                        CAST(:top_drivers AS JSONB), :model_version, :feature_version,
                        :data_version, FALSE
                    )
                    ON CONFLICT (fund_id, prediction_date, model_version) DO UPDATE SET
                        safe_m1_probability = EXCLUDED.safe_m1_probability,
                        drawdown_12_probability = EXCLUDED.drawdown_12_probability,
                        m2_probability = EXCLUDED.m2_probability,
                        m3_probability = EXCLUDED.m3_probability,
                        model_state = EXCLUDED.model_state,
                        model_state_reason = EXCLUDED.model_state_reason,
                        decision_source = EXCLUDED.decision_source,
                        top_drivers = EXCLUDED.top_drivers,
                        data_version = EXCLUDED.data_version,
                        generated_at = CURRENT_TIMESTAMP
                    """
                ),
                records,
            )
            connection.execute(
                text(
                    """
                    UPDATE fund_model_prediction p
                    SET is_latest = TRUE
                    WHERE p.fund_id = ANY(:fund_ids)
                      AND p.id = (
                          SELECT x.id
                          FROM fund_model_prediction x
                          WHERE x.fund_id = p.fund_id
                          ORDER BY x.prediction_date DESC, x.generated_at DESC
                          LIMIT 1
                      )
                    """
                ),
                {"fund_ids": fund_ids},
            )
        return len(records)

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
