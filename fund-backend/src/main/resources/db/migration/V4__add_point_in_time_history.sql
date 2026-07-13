ALTER TABLE fund_nav_daily
    ADD COLUMN last_checked_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    ADD COLUMN revised_at TIMESTAMPTZ;

CREATE TABLE fund_nav_revision (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    nav_id BIGINT NOT NULL REFERENCES fund_nav_daily(id),
    share_id BIGINT NOT NULL REFERENCES fund_share_class(id),
    nav_date DATE NOT NULL,
    old_unit_nav NUMERIC(18, 8) NOT NULL,
    new_unit_nav NUMERIC(18, 8) NOT NULL,
    old_accumulated_nav NUMERIC(18, 8),
    new_accumulated_nav NUMERIC(18, 8),
    old_adjusted_nav NUMERIC(18, 8) NOT NULL,
    new_adjusted_nav NUMERIC(18, 8) NOT NULL,
    detected_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_fund_nav_revision_share_date
    ON fund_nav_revision(share_id, nav_date DESC);

CREATE OR REPLACE FUNCTION audit_fund_nav_revision()
RETURNS TRIGGER AS $$
BEGIN
    IF OLD.unit_nav IS DISTINCT FROM NEW.unit_nav
       OR OLD.accumulated_nav IS DISTINCT FROM NEW.accumulated_nav
       OR OLD.adjusted_nav IS DISTINCT FROM NEW.adjusted_nav THEN
        INSERT INTO fund_nav_revision(
            nav_id, share_id, nav_date,
            old_unit_nav, new_unit_nav,
            old_accumulated_nav, new_accumulated_nav,
            old_adjusted_nav, new_adjusted_nav
        ) VALUES (
            OLD.id, OLD.share_id, OLD.nav_date,
            OLD.unit_nav, NEW.unit_nav,
            OLD.accumulated_nav, NEW.accumulated_nav,
            OLD.adjusted_nav, NEW.adjusted_nav
        );
        NEW.revised_at = CURRENT_TIMESTAMP;
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_audit_fund_nav_revision
BEFORE UPDATE ON fund_nav_daily
FOR EACH ROW EXECUTE FUNCTION audit_fund_nav_revision();

CREATE TABLE fund_metadata_snapshot (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    fund_id BIGINT NOT NULL REFERENCES fund_entity(id),
    observation_date DATE NOT NULL,
    fund_manager VARCHAR(120),
    fund_company VARCHAR(160),
    scale_cny NUMERIC(20, 2),
    benchmark VARCHAR(500),
    subscription_status VARCHAR(40),
    redemption_status VARCHAR(40),
    source VARCHAR(40) NOT NULL,
    observed_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_fund_metadata_snapshot
        UNIQUE (fund_id, observation_date, source)
);

CREATE INDEX idx_fund_metadata_snapshot_fund_date
    ON fund_metadata_snapshot(fund_id, observation_date DESC);

INSERT INTO fund_metadata_snapshot(
    fund_id, observation_date, fund_manager, fund_company, scale_cny,
    benchmark, subscription_status, redemption_status, source, observed_at
)
SELECT id,
       COALESCE(metadata_observed_at::DATE, CURRENT_DATE),
       fund_manager,
       fund_company,
       latest_scale_cny,
       benchmark,
       current_subscription_status,
       current_redemption_status,
       COALESCE(metadata_source, 'legacy-import'),
       COALESCE(metadata_observed_at, CURRENT_TIMESTAMP)
FROM fund_entity
WHERE metadata_observed_at IS NOT NULL;

CREATE TABLE fund_daily_risk_snapshot (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    fund_id BIGINT NOT NULL REFERENCES fund_entity(id),
    nav_date DATE NOT NULL,
    adjusted_nav NUMERIC(18, 8) NOT NULL,
    return_1d NUMERIC(18, 8),
    return_5d NUMERIC(18, 8),
    current_drawdown NUMERIC(18, 8),
    volatility_20d NUMERIC(18, 8),
    alert_level VARCHAR(16) NOT NULL,
    alert_reason VARCHAR(500) NOT NULL,
    is_latest BOOLEAN NOT NULL DEFAULT FALSE,
    data_version VARCHAR(80) NOT NULL,
    rule_version VARCHAR(40) NOT NULL,
    generated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_fund_daily_risk_snapshot UNIQUE (fund_id, nav_date)
);

CREATE UNIQUE INDEX uq_fund_daily_risk_latest
    ON fund_daily_risk_snapshot(fund_id)
    WHERE is_latest = TRUE;

CREATE INDEX idx_fund_daily_risk_alert
    ON fund_daily_risk_snapshot(alert_level, is_latest);

CREATE TABLE research_candidate_snapshot (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    fund_id BIGINT NOT NULL REFERENCES fund_entity(id),
    snapshot_date DATE NOT NULL,
    trend_state VARCHAR(24) NOT NULL,
    research_score NUMERIC(8, 4),
    state_reason VARCHAR(500) NOT NULL,
    data_version VARCHAR(80) NOT NULL,
    rule_version VARCHAR(40) NOT NULL,
    published_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_research_candidate_snapshot
        UNIQUE (fund_id, snapshot_date, rule_version)
);

CREATE INDEX idx_research_candidate_snapshot_date
    ON research_candidate_snapshot(snapshot_date DESC, trend_state);

CREATE TABLE fund_state_transition (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    fund_id BIGINT NOT NULL REFERENCES fund_entity(id),
    change_date DATE NOT NULL,
    from_state VARCHAR(24) NOT NULL,
    to_state VARCHAR(24) NOT NULL,
    change_reason VARCHAR(500) NOT NULL,
    data_version VARCHAR(80) NOT NULL,
    rule_version VARCHAR(40) NOT NULL,
    generated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_fund_state_transition
        UNIQUE (fund_id, change_date, rule_version)
);

CREATE INDEX idx_fund_state_transition_date
    ON fund_state_transition(change_date DESC, id DESC);
