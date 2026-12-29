BEGIN;

CREATE TABLE IF NOT EXISTS jobs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid (),
    repo_path TEXT NOT NULL,
    issue_text TEXT NOT NULL,
    test_cmd TEXT NOT NULL DEFAULT 'pytest',
    status TEXT NOT NULL DEFAULT 'QUEUED' CHECK (
        status IN (
            'QUEUED',
            'RUNNING',
            'AWAITING_APPROVAL',
            'COMPLETED',
            'FAILED',
            'TIMED_OUT',
            'BUDGET_EXCEEDED',
            'CANCELLED'
        )
    ),
    step_count INTEGER NOT NULL DEFAULT 0 CHECK (step_count >= 0),
    tokens_used INTEGER NOT NULL DEFAULT 0 CHECK (tokens_used >= 0),
    cost_usd NUMERIC(10, 6) NOT NULL DEFAULT 0 CHECK (cost_usd >= 0),
    final_diff TEXT,
    error_reason TEXT,
    idempotency_key TEXT UNIQUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW (),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW ()
);

CREATE TABLE IF NOT EXISTS job_steps (
    job_id UUID NOT NULL REFERENCES jobs (id) ON DELETE CASCADE,
    step_num INTEGER NOT NULL CHECK (step_num >= 0),
    tool_name TEXT NOT NULL,
    tool_input JSONB,
    tool_output JSONB,
    tokens INTEGER NOT NULL DEFAULT 0 CHECK (tokens >= 0),
    status TEXT NOT NULL CHECK (status IN ('COMPLETED', 'FAILED')),
    created_at TIMESTAMPTZ DEFAULT NOW (),
    UNIQUE (job_id, step_num)
);

COMMIT;