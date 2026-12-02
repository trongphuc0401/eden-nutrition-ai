-- Shared rate-limit counters: every web instance and the report worker count against the same rows.
CREATE TABLE IF NOT EXISTS rate_limit_hits (
    id BIGSERIAL PRIMARY KEY,
    bucket VARCHAR(32) NOT NULL,
    subject VARCHAR(255) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS rate_limit_hits_lookup ON rate_limit_hits (bucket, subject, created_at);
ALTER TABLE rate_limit_hits ENABLE ROW LEVEL SECURITY;

-- Report jobs: owner column so the queue / quota / account deletion do not have to read JSON payloads.
ALTER TABLE report_jobs ADD COLUMN IF NOT EXISTS owner_id VARCHAR(255);
UPDATE report_jobs SET owner_id = payload->>'owner_id' WHERE owner_id IS NULL AND payload ? 'owner_id';
CREATE INDEX IF NOT EXISTS report_jobs_owner_created ON report_jobs (owner_id, created_at);
CREATE INDEX IF NOT EXISTS report_jobs_queue ON report_jobs (status, updated_at) WHERE status IN ('queued', 'running');
-- Where the PDF lives: a local path or an object-storage key.
ALTER TABLE report_jobs ADD COLUMN IF NOT EXISTS pdf_key VARCHAR(512);

-- Privacy consent (Nghị định 13/2023/NĐ-CP: health data is sensitive personal data and needs explicit consent).
ALTER TABLE users ADD COLUMN IF NOT EXISTS privacy_consent_at TIMESTAMPTZ;
ALTER TABLE users ADD COLUMN IF NOT EXISTS privacy_consent_version VARCHAR(32);

-- Bananas, papaya and lime are harvested all year in Vietnam; the workbook only listed peak months,
-- so they were shown as "trái mùa" most of the year.
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM information_schema.columns WHERE table_name = 'ingredient_seasons' AND column_name = 'year_round') THEN
        UPDATE ingredient_seasons s SET year_round = TRUE
          FROM ingredients i
         WHERE s.ingredient_id = i.id
           AND (left(i.name_normalized, 5) = 'chuoi' OR left(i.name_normalized, 5) = 'du du' OR i.name_normalized IN ('chanh', 'chanh ta', 'chanh vang'));
    END IF;
EXCEPTION WHEN undefined_column OR undefined_table THEN
    NULL;  -- older schema: the application-level override still applies
END $$;
