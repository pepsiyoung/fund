CREATE TABLE research_model_registry (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    model_version VARCHAR(100) NOT NULL UNIQUE,
    feature_version VARCHAR(80) NOT NULL,
    label_version VARCHAR(80) NOT NULL,
    status VARCHAR(24) NOT NULL DEFAULT 'SHADOW',
    trained_through DATE NOT NULL,
    artifact_path VARCHAR(1000) NOT NULL,
    artifact_sha256 VARCHAR(64) NOT NULL,
    thresholds JSONB NOT NULL,
    metrics JSONB NOT NULL,
    promotion_eligible BOOLEAN NOT NULL DEFAULT FALSE,
    approved_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT ck_research_model_status
        CHECK (status IN ('SHADOW', 'APPROVED', 'REJECTED', 'ARCHIVED'))
);

CREATE INDEX idx_research_model_registry_status
    ON research_model_registry(status, created_at DESC);

CREATE TABLE fund_model_feature_snapshot (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    fund_id BIGINT NOT NULL REFERENCES fund_entity(id),
    week_date DATE NOT NULL,
    feature_values JSONB NOT NULL,
    audit_passed BOOLEAN NOT NULL,
    audit_reasons JSONB NOT NULL,
    feature_version VARCHAR(80) NOT NULL,
    data_version VARCHAR(80) NOT NULL,
    generated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_fund_model_feature_snapshot
        UNIQUE (fund_id, week_date, feature_version)
);

CREATE INDEX idx_fund_model_feature_date
    ON fund_model_feature_snapshot(week_date DESC, audit_passed);

CREATE TABLE fund_wave_label (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    fund_id BIGINT NOT NULL REFERENCES fund_entity(id),
    week_date DATE NOT NULL,
    safe_m1 BOOLEAN,
    safe_m1_mature BOOLEAN NOT NULL,
    m2 BOOLEAN,
    m2_mature BOOLEAN NOT NULL,
    m3 BOOLEAN,
    m3_mature BOOLEAN NOT NULL,
    drawdown_12_before_m1 BOOLEAN,
    target_weeks_m1 INTEGER,
    label_version VARCHAR(80) NOT NULL,
    data_version VARCHAR(80) NOT NULL,
    generated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_fund_wave_label UNIQUE (fund_id, week_date, label_version)
);

CREATE INDEX idx_fund_wave_label_training
    ON fund_wave_label(safe_m1_mature, week_date DESC);

CREATE TABLE fund_model_prediction (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    fund_id BIGINT NOT NULL REFERENCES fund_entity(id),
    prediction_date DATE NOT NULL,
    safe_m1_probability NUMERIC(10, 8) NOT NULL,
    drawdown_12_probability NUMERIC(10, 8) NOT NULL,
    m2_probability NUMERIC(10, 8),
    m3_probability NUMERIC(10, 8),
    model_state VARCHAR(24) NOT NULL,
    model_state_reason VARCHAR(500) NOT NULL,
    decision_source VARCHAR(16) NOT NULL DEFAULT 'RULE',
    top_drivers JSONB NOT NULL,
    model_version VARCHAR(100) NOT NULL REFERENCES research_model_registry(model_version),
    feature_version VARCHAR(80) NOT NULL,
    data_version VARCHAR(80) NOT NULL,
    is_latest BOOLEAN NOT NULL DEFAULT FALSE,
    generated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_fund_model_prediction
        UNIQUE (fund_id, prediction_date, model_version),
    CONSTRAINT ck_fund_model_decision_source
        CHECK (decision_source IN ('RULE', 'MODEL'))
);

CREATE UNIQUE INDEX uq_fund_model_prediction_latest
    ON fund_model_prediction(fund_id)
    WHERE is_latest = TRUE;

CREATE INDEX idx_fund_model_prediction_state
    ON fund_model_prediction(model_state, is_latest);
