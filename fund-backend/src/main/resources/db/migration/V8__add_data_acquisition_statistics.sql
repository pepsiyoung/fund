CREATE TABLE data_acquisition_statistics (
    id SMALLINT PRIMARY KEY DEFAULT 1,
    fund_count BIGINT NOT NULL DEFAULT 0,
    nav_row_count BIGINT NOT NULL DEFAULT 0,
    metadata_snapshot_count BIGINT NOT NULL DEFAULT 0,
    revision_count BIGINT NOT NULL DEFAULT 0,
    earliest_nav_date DATE,
    latest_nav_date DATE,
    last_checked_at TIMESTAMPTZ,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT ck_data_acquisition_statistics_singleton CHECK (id = 1)
);

INSERT INTO data_acquisition_statistics(
    id, fund_count, nav_row_count, metadata_snapshot_count, revision_count,
    earliest_nav_date, latest_nav_date, last_checked_at
)
SELECT 1,
       (SELECT COUNT(*) FROM fund_entity),
       COUNT(*),
       (SELECT COUNT(*) FROM fund_metadata_snapshot),
       (SELECT COUNT(*) FROM fund_nav_revision),
       MIN(nav_date), MAX(nav_date), MAX(last_checked_at)
FROM fund_nav_daily;
