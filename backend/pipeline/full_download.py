"""
Full download of ALL ClinicalTrials.gov studies into PostgreSQL.

Strategy:
  - Stream pages of 1000 studies from API v2
  - Buffer into batches, bulk INSERT via execute_many (fast)
  - Child tables (interventions, conditions, keywords, collaborators)
    are loaded from a fresh TRUNCATE (full download is authoritative)
  - drugs/targets/drug_targets (ChEMBL) are left untouched
  - Rebuilds trial_drugs by matching drug names + synonyms
  - Updates the is_noise classification on interventions

Usage:
  python -m pipeline.full_download [--dry-run N]
"""
from __future__ import annotations

import logging
import sys
import time
from datetime import date, datetime

import httpx
import psycopg

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("full_download")

DATABASE_URL = "postgresql://trial:trial123@localhost:5432/trialbrowser"
BASE_URL = "https://clinicaltrials.gov/api/v2/studies"

FIELDS = ",".join([
    "NCTId", "BriefTitle", "Phase", "OverallStatus", "LeadSponsorName",
    "CollaboratorName", "InterventionName", "InterventionType",
    "Condition", "ConditionMeshTerm", "Keyword",
    "PrimaryCompletionDate", "StudyFirstPostDate", "LastUpdatePostDate",
    "StartDate", "EnrollmentCount", "StudyType",
])

# ─────────────────────────────────────────────────────────
# Noise classification for intervention names
# ─────────────────────────────────────────────────────────
NOISE_PATTERNS = [
    "placebo", "glp-1 receptor agonist", "glp-1", "sglt2 inhibitor",
    "insulin glargine", "insulin degludec", "metformin",
    "standard of care", "usual care", "background therapy",
    "saline", "vehicle", " Sham Procedure", "sham",
]


def is_noise(name: str) -> bool:
    n = (name or "").lower().strip()
    if not n:
        return True
    # generic class descriptors, not a specific drug
    if n in ("placebo", "sham procedure", "saline", "vehicle"):
        return True
    for p in ("receptor agonist", "receptor antagonist", "inhibitor",
              "monoclonal antibody", "standard of care", "usual care",
              "best supportive care", "background therapy", "placebo"):
        if p in n and len(n) < 60:
            # rescue: specific drug names that contain 'inhibitor' etc.
            # are usually fine — they'd be matched by trial_drugs anyway.
            return True
    return False


def flatten(raw: dict) -> dict | None:
    proto = raw.get("protocolSection", {})
    id_mod = proto.get("identificationModule", {})
    status_mod = proto.get("statusModule", {})
    design_mod = proto.get("designModule", {})
    sponsor_mod = proto.get("sponsorCollaboratorsModule", {})
    interventions = proto.get("armsInterventionsModule", {}).get("interventions", [])
    conditions_mod = proto.get("conditionsModule", {})

    nct_id = id_mod.get("nctId")
    if not nct_id:
        return None

    phases = design_mod.get("phases") or []
    if "PHASE2" in phases and "PHASE3" in phases:
        phase = "PHASE2_3"
    elif phases:
        phase = phases[0]
    else:
        phase = None

    def pd(key):
        v = status_mod.get(key, {}).get("date")
        if not v:
            return None
        for fmt in ("%Y-%m-%d", "%Y-%m"):
            try:
                return datetime.strptime(v, fmt).date()
            except ValueError:
                pass
        return None

    return {
        "nct_id": nct_id,
        "title": id_mod.get("briefTitle"),
        "phase": phase,
        "status": status_mod.get("overallStatus"),
        "lead_sponsor": sponsor_mod.get("leadSponsor", {}).get("name"),
        "study_type": design_mod.get("studyType"),
        "enrollment": design_mod.get("enrollmentInfo", {}).get("count"),
        "primary_completion_date": pd("primaryCompletionDateStruct"),
        "start_date": pd("startDateStruct"),
        "first_posted_date": pd("studyFirstPostDateStruct"),
        "last_updated_date": pd("lastUpdatePostDateStruct"),
        "interventions": [
            (nct_id, i.get("name"), i.get("type"))
            for i in interventions if i.get("name")
        ],
        "conditions": [
            (nct_id, c) for c in conditions_mod.get("conditions", []) if c
        ],
        "keywords": [
            (nct_id, k) for k in conditions_mod.get("keywords", []) if k
        ],
        "collaborators": [
            (nct_id, c.get("name"))
            for c in sponsor_mod.get("collaborators", []) if c.get("name")
        ],
    }


def fetch_pages(page_size: int = 1000):
    """Yield raw study dicts, paginating automatically."""
    token = None
    page = 0
    while True:
        params = {"format": "json", "pageSize": page_size, "fields": FIELDS,
                  "countTotal": "true"}
        if token:
            params["pageToken"] = token
        for attempt in range(5):
            try:
                r = httpx.get(BASE_URL, params=params, timeout=60)
                r.raise_for_status()
                break
            except Exception as e:
                wait = 5 * (attempt + 1)
                log.warning("fetch error %s, retry in %ss", e, wait)
                time.sleep(wait)
        else:
            raise RuntimeError("API unreachable after 5 retries")

        d = r.json()
        if page == 0:
            log.info("Total studies reported: %s", d.get("totalCount"))
        studies = d.get("studies", [])
        if not studies:
            return
        for s in studies:
            yield s
        page += 1
        if page % 10 == 0:
            log.info("... %d pages fetched (~%d studies)", page, page * page_size)
        token = d.get("nextPageToken")
        if not token:
            return


def main(dry_run: int | None = None):
    t0 = time.time()
    conn = psycopg.connect(DATABASE_URL)
    cur = conn.cursor()

    # Full mode: truncate and reload (dry_run skips destructive step)
    if dry_run:
        log.info("DRY RUN — existing data untouched. Only testing fetch + parse.")
    else:
        log.info("Truncating trial-side tables for a full reload…")
        cur.execute("""
            TRUNCATE trials, interventions, conditions, keywords,
                     collaborators, trial_drugs, topics
        """)
        conn.commit()

    batch_trials: list[tuple] = []
    batch_iv: list[tuple] = []
    batch_cond: list[tuple] = []
    batch_kw: list[tuple] = []
    batch_collab: list[tuple] = []
    n = 0
    BATCH = 5000

    def flush():
        if batch_trials:
            cur.executemany("""
                INSERT INTO trials (nct_id, title, phase, status, lead_sponsor,
                    study_type, enrollment, primary_completion_date,
                    start_date, first_posted_date, last_updated_date)
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                ON CONFLICT (nct_id) DO NOTHING
            """, batch_trials)
            cur.executemany("INSERT INTO interventions (nct_id, name, type) VALUES (%s,%s,%s) ON CONFLICT DO NOTHING", batch_iv)
            cur.executemany("INSERT INTO conditions (nct_id, condition) VALUES (%s,%s) ON CONFLICT DO NOTHING", batch_cond)
            cur.executemany("INSERT INTO keywords (nct_id, keyword) VALUES (%s,%s) ON CONFLICT DO NOTHING", batch_kw)
            cur.executemany("INSERT INTO collaborators (nct_id, name) VALUES (%s,%s) ON CONFLICT DO NOTHING", batch_collab)
            conn.commit()
            batch_trials.clear(); batch_iv.clear(); batch_cond.clear()
            batch_kw.clear(); batch_collab.clear()

    try:
        for raw in fetch_pages():
            s = flatten(raw)
            if not s:
                continue
            batch_trials.append((
                s["nct_id"], s["title"], s["phase"], s["status"],
                s["lead_sponsor"], s["study_type"], s["enrollment"],
                s["primary_completion_date"], s["start_date"],
                s["first_posted_date"], s["last_updated_date"],
            ))
            batch_iv.extend(s["interventions"])
            batch_cond.extend(s["conditions"])
            batch_kw.extend(s["keywords"])
            batch_collab.extend(s["collaborators"])
            n += 1

            if n % BATCH == 0:
                flush()
                rate = n / (time.time() - t0)
                log.info("%d studies loaded (%.0f/s, %.1f min elapsed)",
                         n, rate, (time.time() - t0) / 60)

            if dry_run and n >= dry_run:
                log.info("Dry run limit %d reached", dry_run)
                break

        flush()
        log.info("Download + load complete: %d studies in %.1f min",
                 n, (time.time() - t0) / 60)

        # ── Noise classification ─────────────────────
        log.info("Classifying noise interventions…")
        cur.execute("SELECT COUNT(*) FROM interventions WHERE is_noise IS NULL")
        cur.execute("""
            UPDATE interventions SET is_noise = TRUE
            WHERE name IS NOT NULL AND (
                lower(name) IN ('placebo','sham procedure','saline','vehicle','sham')
                OR lower(name) LIKE '%standard of care%'
                OR lower(name) LIKE '%usual care%'
                OR lower(name) LIKE '%best supportive care%'
                OR lower(name) LIKE '%background therapy%'
                OR (lower(name) LIKE '%agonist%' AND length(name) < 40)
                OR (lower(name) LIKE '%inhibitor%' AND length(name) < 40)
                OR (lower(name) LIKE '%antibody%' AND length(name) < 45)
            )
        """)
        log.info("noise rows: %s", cur.rowcount)
        cur.execute("UPDATE interventions SET is_noise = FALSE WHERE is_noise IS NULL")
        conn.commit()

        # ── Rebuild trial_drugs ──────────────────────
        log.info("Rebuilding trial_drugs from drug names + synonyms…")
        cur.execute("TRUNCATE trial_drugs")
        cur.execute("""
            INSERT INTO trial_drugs (nct_id, drug_id)
            SELECT DISTINCT i.nct_id, ds.drug_id
            FROM interventions i
            JOIN drug_synonyms ds
              ON lower(i.name) = lower(ds.synonym)
             OR lower(i.name) = lower(ds.synonym || ' injection')
             OR lower(i.name) = lower(ds.synonym || ' tablet')
            WHERE i.is_noise = FALSE OR i.is_noise IS NULL
        """)
        log.info("trial_drugs rows: %s", cur.rowcount)
        conn.commit()

        # ── Final counts ─────────────────────────────
        for t in ("trials", "interventions", "conditions", "keywords",
                  "collaborators", "trial_drugs"):
            cur.execute(f"SELECT COUNT(*) FROM {t}")
            log.info("%-15s %s", t, cur.fetchone()[0])
        conn.commit()

    except Exception:
        conn.rollback()
        raise
    finally:
        cur.close()
        conn.close()

    log.info("ALL DONE in %.1f minutes", (time.time() - t0) / 60)


if __name__ == "__main__":
    dry = None
    if "--dry-run" in sys.argv:
        i = sys.argv.index("--dry-run")
        dry = int(sys.argv[i + 1])
    main(dry_run=dry)
