CREATE TABLE model_training_run (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    status VARCHAR(24) NOT NULL DEFAULT 'QUEUED',
    minimum_positive_samples INTEGER NOT NULL DEFAULT 200,
    sample_count INTEGER,
    positive_sample_count INTEGER,
    model_version VARCHAR(100) REFERENCES research_model_registry(model_version),
    metrics JSONB,
    error_message VARCHAR(2000),
    requested_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    started_at TIMESTAMPTZ,
    finished_at TIMESTAMPTZ,
    CONSTRAINT ck_model_training_run_status
        CHECK (status IN ('QUEUED', 'RUNNING', 'SUCCESS', 'FAILED')),
    CONSTRAINT ck_model_training_run_minimum_positive
        CHECK (minimum_positive_samples >= 20)
);

CREATE INDEX idx_model_training_run_status
    ON model_training_run(status, requested_at);

CREATE UNIQUE INDEX uq_model_training_run_active
    ON model_training_run((TRUE))
    WHERE status IN ('QUEUED', 'RUNNING');
