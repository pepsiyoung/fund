ALTER TABLE model_training_run
    ADD COLUMN phase VARCHAR(32) NOT NULL DEFAULT 'QUEUED',
    ADD COLUMN progress_percent NUMERIC(5, 2) NOT NULL DEFAULT 0,
    ADD COLUMN current_step VARCHAR(240),
    ADD COLUMN updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP;

CREATE TABLE data_acquisition_run (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    status VARCHAR(24) NOT NULL DEFAULT 'QUEUED',
    phase VARCHAR(32) NOT NULL DEFAULT 'QUEUED',
    request_source VARCHAR(16) NOT NULL DEFAULT 'MANUAL',
    total_funds INTEGER NOT NULL DEFAULT 0,
    processed_funds INTEGER NOT NULL DEFAULT 0,
    success_funds INTEGER NOT NULL DEFAULT 0,
    failed_funds INTEGER NOT NULL DEFAULT 0,
    rows_received BIGINT NOT NULL DEFAULT 0,
    rows_inserted BIGINT NOT NULL DEFAULT 0,
    rows_updated BIGINT NOT NULL DEFAULT 0,
    rows_unchanged BIGINT NOT NULL DEFAULT 0,
    current_fund_code VARCHAR(20),
    current_fund_name VARCHAR(200),
    earliest_nav_date DATE,
    latest_nav_date DATE,
    error_message TEXT,
    requested_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    started_at TIMESTAMPTZ,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    finished_at TIMESTAMPTZ,
    CONSTRAINT ck_data_acquisition_status CHECK (
        status IN ('QUEUED', 'RUNNING', 'PAUSE_REQUESTED', 'PAUSED', 'SUCCESS', 'FAILED')
    ),
    CONSTRAINT ck_data_acquisition_source CHECK (request_source IN ('MANUAL', 'SCHEDULED'))
);

CREATE UNIQUE INDEX uq_data_acquisition_active
    ON data_acquisition_run ((TRUE))
    WHERE status IN ('QUEUED', 'RUNNING', 'PAUSE_REQUESTED', 'PAUSED');

CREATE INDEX idx_data_acquisition_requested
    ON data_acquisition_run(requested_at DESC);

CREATE TABLE data_acquisition_item (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    run_id BIGINT NOT NULL REFERENCES data_acquisition_run(id) ON DELETE CASCADE,
    fund_id BIGINT NOT NULL REFERENCES fund_entity(id),
    fund_code VARCHAR(20) NOT NULL,
    fund_name VARCHAR(200) NOT NULL,
    status VARCHAR(16) NOT NULL DEFAULT 'PENDING',
    rows_received INTEGER NOT NULL DEFAULT 0,
    rows_inserted INTEGER NOT NULL DEFAULT 0,
    rows_updated INTEGER NOT NULL DEFAULT 0,
    rows_unchanged INTEGER NOT NULL DEFAULT 0,
    earliest_nav_date DATE,
    latest_nav_date DATE,
    error_message TEXT,
    started_at TIMESTAMPTZ,
    finished_at TIMESTAMPTZ,
    CONSTRAINT uq_data_acquisition_item UNIQUE (run_id, fund_id),
    CONSTRAINT ck_data_acquisition_item_status CHECK (
        status IN ('PENDING', 'RUNNING', 'SUCCESS', 'FAILED')
    )
);

CREATE INDEX idx_data_acquisition_item_pending
    ON data_acquisition_item(run_id, status, id);
