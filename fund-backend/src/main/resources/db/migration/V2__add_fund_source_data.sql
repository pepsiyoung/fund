CREATE TABLE fund_share_class (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    fund_id BIGINT NOT NULL REFERENCES fund_entity(id),
    share_code VARCHAR(16) NOT NULL UNIQUE,
    share_name VARCHAR(160) NOT NULL,
    share_type VARCHAR(16),
    inception_date DATE,
    termination_date DATE,
    management_fee NUMERIC(10, 6),
    custody_fee NUMERIC(10, 6),
    sales_service_fee NUMERIC(10, 6),
    active BOOLEAN NOT NULL DEFAULT TRUE,
    source VARCHAR(40) NOT NULL,
    source_updated_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_fund_share_class_fund
    ON fund_share_class(fund_id);

CREATE TABLE fund_nav_daily (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    share_id BIGINT NOT NULL REFERENCES fund_share_class(id),
    nav_date DATE NOT NULL,
    unit_nav NUMERIC(18, 8) NOT NULL,
    accumulated_nav NUMERIC(18, 8),
    adjusted_nav NUMERIC(18, 8) NOT NULL,
    daily_return NUMERIC(18, 8),
    subscription_status VARCHAR(40),
    redemption_status VARCHAR(40),
    source VARCHAR(40) NOT NULL,
    source_published_at TIMESTAMPTZ,
    ingested_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_fund_nav_daily UNIQUE (share_id, nav_date)
);

CREATE INDEX idx_fund_nav_daily_share_date
    ON fund_nav_daily(share_id, nav_date DESC);

CREATE TABLE fund_import_run (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    provider VARCHAR(40) NOT NULL,
    job_type VARCHAR(40) NOT NULL,
    status VARCHAR(24) NOT NULL,
    requested_count INTEGER NOT NULL DEFAULT 0,
    success_count INTEGER NOT NULL DEFAULT 0,
    failure_count INTEGER NOT NULL DEFAULT 0,
    data_through DATE,
    error_message TEXT,
    started_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    finished_at TIMESTAMPTZ
);

CREATE INDEX idx_fund_import_run_started
    ON fund_import_run(started_at DESC);
