"""
Backfill study_ids (protocol/sponsor IDs) and investigators (PI names)
for all trials already in the database.

Fetches OrgStudyId, SecondaryId, OverallOfficialName from ClinicalTrials.gov
in batches of 500, then stores them in study_ids and investigators tables.

Usage:
    cd backend
    uv run python -m pipeline.backfill_study_ids
"""
from __future__ import annotations
import logging, time
import httpx
import psycopg

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("backfill_study_ids")

DB   = "postgresql://trial:trial123@localhost:5432/trialbrowser"
BASE = "https://clinicaltrials.gov/api/v2/studies"
BATCH = 500


def fetch_batch(nct_ids: list[str]) -> list[dict]:
    """Return list of {nct_id, org_study_id, secondary_ids, investigators} dicts."""
    ids_expr = " OR ".join(nct_ids)
    params = {
        "format":   "json",
        "pageSize": len(nct_ids),
        "fields":   "NCTId,OrgStudyId,SecondaryId,OverallOfficialName,OverallOfficialRole",
        "query.id": ids_expr,
    }
    for attempt in range(3):
        try:
            r = httpx.get(BASE, params=params, timeout=60)
            if r.status_code == 200:
                results = []
                for study in r.json().get("studies", []):
                    ps   = study.get("protocolSection", {})
                    id_m = ps.get("identificationModule", {})
                    cl_m = ps.get("contactsLocationsModule", {})
                    nct  = id_m.get("nctId", "")
                    if not nct:
                        continue
                    org_id = id_m.get("orgStudyIdInfo", {}).get("id")
                    sec_ids = [s["id"] for s in id_m.get("secondaryIdInfos", []) if s.get("id")]
                    officials = [
                        {"name": o["name"], "role": o.get("role")}
                        for o in cl_m.get("overallOfficials", [])
                        if o.get("name")
                    ]
                    results.append({
                        "nct_id":        nct,
                        "org_study_id":  org_id,
                        "secondary_ids": sec_ids,
                        "investigators": officials,
                    })
                return results
            elif r.status_code == 429:
                time.sleep(5 * (attempt + 1))
        except Exception as e:
            log.warning("Batch error attempt %d: %s", attempt, e)
            time.sleep(3)
    return []


def main():
    conn = psycopg.connect(DB)
    cur  = conn.cursor()

    # Only backfill trials that don't have study_ids yet
    cur.execute("""
        SELECT nct_id FROM trials
        WHERE nct_id NOT IN (SELECT DISTINCT nct_id FROM study_ids)
        ORDER BY nct_id
    """)
    todo = [r[0] for r in cur.fetchall()]
    log.info("%d trials need study_ids / investigators backfill", len(todo))

    total_ids = 0
    total_inv = 0

    for i in range(0, len(todo), BATCH):
        batch = todo[i : i + BATCH]
        records = fetch_batch(batch)

        for rec in records:
            nct = rec["nct_id"]
            if rec["org_study_id"]:
                cur.execute(
                    "INSERT INTO study_ids (nct_id, id_type, value) VALUES (%s, 'ORG', %s) ON CONFLICT DO NOTHING",
                    (nct, rec["org_study_id"]),
                )
                total_ids += 1
            for sid in rec["secondary_ids"]:
                cur.execute(
                    "INSERT INTO study_ids (nct_id, id_type, value) VALUES (%s, 'SECONDARY', %s) ON CONFLICT DO NOTHING",
                    (nct, sid),
                )
                total_ids += 1
            for inv in rec["investigators"]:
                cur.execute(
                    "INSERT INTO investigators (nct_id, name, role) VALUES (%s, %s, %s) ON CONFLICT DO NOTHING",
                    (nct, inv["name"], inv.get("role")),
                )
                total_inv += 1

        conn.commit()
        done = min(i + BATCH, len(todo))
        log.info("  %d / %d  |  ids=%d  investigators=%d", done, len(todo), total_ids, total_inv)
        time.sleep(0.3)   # polite rate limit

    log.info("DONE — %d study_id rows, %d investigator rows inserted", total_ids, total_inv)
    cur.close()
    conn.close()


if __name__ == "__main__":
    main()
