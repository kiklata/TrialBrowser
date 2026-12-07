-- Widen full-text search: title + sponsor + conditions + keywords
--   + interventions + collaborators + study IDs (protocol numbers)
--   + investigators (PI names)
-- Dual dictionary: 'english' for natural language (stemmed),
--   'simple' for codes/IDs/names (exact tokens, no stemming).
-- Run AFTER a full download or backfill to rebuild the materialized view.

DROP INDEX IF EXISTS trial_search_vec_idx;
DROP INDEX IF EXISTS trial_search_nct_idx;
DROP MATERIALIZED VIEW IF EXISTS trial_search;

CREATE MATERIALIZED VIEW trial_search AS
SELECT
    t.nct_id,
    to_tsvector('english',
        coalesce(t.title, '') || ' ' ||
        coalesce(t.lead_sponsor, '') || ' ' ||
        coalesce((SELECT string_agg(condition, ' ') FROM conditions WHERE nct_id = t.nct_id), '') || ' ' ||
        coalesce((SELECT string_agg(keyword, ' ') FROM keywords WHERE nct_id = t.nct_id), '') || ' ' ||
        coalesce((SELECT string_agg(name, ' ') FROM interventions WHERE nct_id = t.nct_id), '') || ' ' ||
        coalesce((SELECT string_agg(name, ' ') FROM collaborators WHERE nct_id = t.nct_id), '')
    ) ||
    to_tsvector('simple',
        t.nct_id || ' ' ||
        coalesce((SELECT string_agg(value, ' ') FROM study_ids WHERE nct_id = t.nct_id), '') || ' ' ||
        coalesce((SELECT string_agg(name, ' ') FROM investigators WHERE nct_id = t.nct_id), '') || ' ' ||
        coalesce((SELECT string_agg(name, ' ') FROM interventions WHERE nct_id = t.nct_id), '') || ' ' ||
        coalesce((SELECT string_agg(name, ' ') FROM collaborators WHERE nct_id = t.nct_id), '')
    ) AS vec
FROM trials t;

CREATE UNIQUE INDEX trial_search_nct_idx ON trial_search (nct_id);
CREATE INDEX trial_search_vec_idx ON trial_search USING GIN (vec);
