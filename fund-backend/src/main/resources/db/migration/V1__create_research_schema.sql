CREATE TABLE fund_entity (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    fund_code VARCHAR(16) NOT NULL UNIQUE,
    name VARCHAR(160) NOT NULL,
    category VARCHAR(40) NOT NULL,
    primary_share_code VARCHAR(16) NOT NULL,
    inception_date DATE,
    fund_manager VARCHAR(120),
    lifecycle_status VARCHAR(24) NOT NULL DEFAULT 'ACTIVE',
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE fund_weekly_snapshot (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    fund_id BIGINT NOT NULL REFERENCES fund_entity(id),
    week_date DATE NOT NULL,
    adjusted_nav NUMERIC(18, 8) NOT NULL,
    return_4w NUMERIC(18, 8),
    return_13w NUMERIC(18, 8),
    return_26w NUMERIC(18, 8),
    return_52w NUMERIC(18, 8),
    distance_52w_high NUMERIC(18, 8),
    current_drawdown NUMERIC(18, 8),
    ma_13w NUMERIC(18, 8),
    ma_26w NUMERIC(18, 8),
    ma_52w NUMERIC(18, 8),
    trend_state VARCHAR(24) NOT NULL,
    state_reason VARCHAR(500) NOT NULL,
    research_score NUMERIC(8, 4),
    is_latest BOOLEAN NOT NULL DEFAULT FALSE,
    data_version VARCHAR(80) NOT NULL,
    rule_version VARCHAR(40) NOT NULL,
    generated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_fund_weekly_snapshot UNIQUE (fund_id, week_date)
);

CREATE UNIQUE INDEX uq_fund_weekly_snapshot_latest
    ON fund_weekly_snapshot(fund_id)
    WHERE is_latest = TRUE;

CREATE INDEX idx_fund_weekly_snapshot_date
    ON fund_weekly_snapshot(week_date DESC);

CREATE INDEX idx_fund_weekly_snapshot_state
    ON fund_weekly_snapshot(trend_state, is_latest);

CREATE TABLE research_dataset_status (
    id SMALLINT PRIMARY KEY,
    status VARCHAR(24) NOT NULL,
    data_through DATE,
    data_version VARCHAR(80),
    fund_count INTEGER NOT NULL DEFAULT 0,
    eligible_count INTEGER NOT NULL DEFAULT 0,
    message VARCHAR(500),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT ck_research_dataset_singleton CHECK (id = 1)
);

INSERT INTO research_dataset_status (
    id,
    status,
    fund_count,
    eligible_count,
    message
) VALUES (
    1,
    'EMPTY',
    0,
    0,
    '数据库结构已就绪，等待导入基金主数据与复权净值'
);
