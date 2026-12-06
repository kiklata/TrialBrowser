-- Widen full-text search: title + sponsor + conditions + keywords
-- Run AFTER the full download completes.

-- 1. Drop the old generated column (title/sponsor/phase/status only)
DROP INDEX IF EXISTS trials_search_idx;
ALTER TABLE trials DROP COLUMN IF EXISTS search_vec;

-- 2. Materialized view aggregating all searchable text per trial
DROP MATERIALIZED VIEW IF EXISTS trial_search;
CREATE MATERIALIZED VIEW trial_search AS
SELECT
    t.nct_id,
    to_tsvector('english', ' ' ||
        coalesce(t.title, '') || ' ' ||
        coalesce(t.lead_sponsor, '') || ' ' ||
        coalesce(t.phase, '') || ' ' ||
        coalesce(t.status, '') || ' ' ||
        coalesce(string_agg(DISTINCT c.condition, ' '), '') || ' ' ||
        coalesce(string_agg(DISTINCT k.keyword, ' '), '')
    ) AS vec
FROM trials t
LEFT JOIN conditions c ON c.nct_id = t.nct_id
LEFT JOIN keywords   k ON k.nct_id = t.nct_id
GROUP BY t.nct_id, t.title, t.lead_sponsor, t.phase, t.status;

-- 3. Indexes: GIN for the tsvector, unique for CONCURRENTLY refresh
CREATE UNIQUE INDEX trial_search_nct_idx ON trial_search (nct_id);
CREATE INDEX trial_search_vec_idx ON trial_search USING GIN (vec);
