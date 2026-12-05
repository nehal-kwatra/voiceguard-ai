CREATE TABLE IF NOT EXISTS audit_results (
    call_id UUID PRIMARY KEY,
    status VARCHAR(32) NOT NULL CHECK (status IN ('accepted', 'completed', 'failed')),
    policy_version VARCHAR(128) NOT NULL,
    risk_score SMALLINT NOT NULL CHECK (risk_score BETWEEN 0 AND 100),
    result JSONB NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL
);

CREATE INDEX IF NOT EXISTS audit_results_processed_at_idx ON audit_results (processed_at);

CREATE TABLE IF NOT EXISTS processing_jobs (
    call_id UUID PRIMARY KEY,
    status VARCHAR(32) NOT NULL CHECK (status IN ('accepted', 'processing', 'completed', 'failed')),
    call_payload JSONB NOT NULL,
    attempts INTEGER NOT NULL DEFAULT 0 CHECK (attempts >= 0),
    error TEXT,
    updated_at TIMESTAMPTZ NOT NULL
);

CREATE TABLE IF NOT EXISTS alerts (
    alert_id UUID PRIMARY KEY,
    call_id UUID NOT NULL REFERENCES audit_results(call_id),
    violation_code VARCHAR(128) NOT NULL,
    severity VARCHAR(32) NOT NULL CHECK (severity IN ('high', 'critical')),
    evidence JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    UNIQUE (call_id, violation_code)
);

CREATE INDEX IF NOT EXISTS alerts_created_at_idx ON alerts (created_at);

CREATE TABLE IF NOT EXISTS alert_deliveries (
    alert_id UUID NOT NULL REFERENCES alerts(alert_id),
    target VARCHAR(512) NOT NULL,
    status VARCHAR(32) NOT NULL CHECK (status IN ('pending', 'delivered', 'failed')),
    attempts INTEGER NOT NULL DEFAULT 0 CHECK (attempts >= 0),
    last_error TEXT,
    updated_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (alert_id, target)
);
