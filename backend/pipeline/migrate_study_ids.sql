-- Migration: add study_ids (protocol numbers) and investigators (PI names)
-- Needed so searches like "FDRT-BC017" or "xiaoli Yu" can match NCT06088056.

CREATE TABLE IF NOT EXISTS study_ids (
    id      SERIAL PRIMARY KEY,
    nct_id  VARCHAR(20) NOT NULL REFERENCES trials(nct_id) ON DELETE CASCADE,
    id_type VARCHAR(40),
    value   TEXT NOT NULL,
    UNIQUE (nct_id, value)
);

CREATE TABLE IF NOT EXISTS investigators (
    id      SERIAL PRIMARY KEY,
    nct_id  VARCHAR(20) NOT NULL REFERENCES trials(nct_id) ON DELETE CASCADE,
    name    TEXT NOT NULL,
    role    VARCHAR(60),
    UNIQUE (nct_id, name)
);

CREATE INDEX IF NOT EXISTS study_ids_nct_idx ON study_ids (nct_id);
CREATE INDEX IF NOT EXISTS investigators_nct_idx ON investigators (nct_id);
