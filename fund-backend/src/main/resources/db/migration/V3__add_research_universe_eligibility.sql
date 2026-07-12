ALTER TABLE fund_entity
    ADD COLUMN fund_company VARCHAR(160),
    ADD COLUMN latest_scale_cny NUMERIC(20, 2),
    ADD COLUMN scale_as_of DATE,
    ADD COLUMN benchmark VARCHAR(500),
    ADD COLUMN current_subscription_status VARCHAR(40),
    ADD COLUMN current_redemption_status VARCHAR(40),
    ADD COLUMN metadata_source VARCHAR(40),
    ADD COLUMN metadata_observed_at TIMESTAMPTZ,
    ADD COLUMN current_eligible BOOLEAN NOT NULL DEFAULT FALSE,
    ADD COLUMN eligibility_status VARCHAR(24) NOT NULL DEFAULT 'INSUFFICIENT_DATA',
    ADD COLUMN eligibility_reason VARCHAR(1000),
    ADD COLUMN eligibility_checked_at TIMESTAMPTZ;

CREATE TABLE research_eligibility_snapshot (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    fund_id BIGINT NOT NULL REFERENCES fund_entity(id),
    evaluation_date DATE NOT NULL,
    eligible BOOLEAN NOT NULL,
    status VARCHAR(24) NOT NULL,
    reasons JSONB NOT NULL,
    fund_age_weeks INTEGER,
    latest_nav_date DATE,
    observed_weeks_52 INTEGER,
    latest_scale_cny NUMERIC(20, 2),
    subscription_status VARCHAR(40),
    redemption_status VARCHAR(40),
    rule_version VARCHAR(40) NOT NULL,
    data_version VARCHAR(80) NOT NULL,
    generated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_research_eligibility_snapshot
        UNIQUE (fund_id, evaluation_date, rule_version)
);

CREATE INDEX idx_research_eligibility_latest
    ON research_eligibility_snapshot(evaluation_date DESC, eligible);

