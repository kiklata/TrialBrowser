"""
Backfill trial_countries from ClinicalTrials.gov API v2.

Fetches LocationCountry for all trials in batches of 1000.
Only fetches nct_ids not already in trial_countries.
"""
from __future__ import annotations
import logging, time
import httpx
import psycopg

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("backfill_countries")

DB = "postgresql://trial:trial123@localhost:5432/trialbrowser"
BASE = "https://clinicaltrials.gov/api/v2/studies"


def fetch_batch(nct_ids: list[str]) -> dict[str, list[str]]:
    """Fetch countries for a batch of NCT IDs. Returns {nct_id: [country, ...]}"""
    ids_expr = " OR ".join(nct_ids)
    params = {
        "format": "json",
        "pageSize": len(nct_ids),
        "fields": "NCTId,LocationCountry",
        "query.id": ids_expr,
    }
    for attempt in range(3):
        try:
            r = httpx.get(BASE, params=params, timeout=60)
            if r.status_code == 200:
                result: dict[str, list[str]] = {}
                for study in r.json().get("studies", []):
                    ps = study.get("protocolSection", {})
                    nct = ps.get("identificationModule", {}).get("nctId", "")
                    locs = ps.get("contactsLocationsModule", {}).get("locations", [])
                    countries = list({loc["country"] for loc in locs if "country" in loc})
                    if nct and countries:
                        result[nct] = countries
                return result
            elif r.status_code == 429:
                time.sleep(5 * (attempt + 1))
        except Exception as e:
            log.warning("Batch error attempt %d: %s", attempt, e)
            time.sleep(3)
    return {}


def main():
    conn = psycopg.connect(DB)
    cur = conn.cursor()

    # Get all nct_ids not yet in trial_countries
    cur.execute("""
        SELECT nct_id FROM trials
        WHERE nct_id NOT IN (SELECT DISTINCT nct_id FROM trial_countries)
        ORDER BY nct_id
    """)
    todo = [r[0] for r in cur.fetchall()]
    log.info("%d trials need country backfill", len(todo))

    BATCH = 500
    total_inserted = 0
    for i in range(0, len(todo), BATCH):
        batch = todo[i:i + BATCH]
        countries = fetch_batch(batch)
        rows = [(nct, c) for nct, cs in countries.items() for c in cs]
        if rows:
            cur.executemany(
                "INSERT INTO trial_countries (nct_id, country) VALUES (%s, %s) ON CONFLICT DO NOTHING",
                rows,
            )
            conn.commit()
            total_inserted += len(rows)
        if (i // BATCH) % 10 == 0:
            log.info("  %d / %d batches done, %d rows inserted", i // BATCH + 1, len(todo) // BATCH + 1, total_inserted)
        time.sleep(0.3)  # polite rate limit

    log.info("DONE — %d trial_country rows inserted", total_inserted)
    cur.execute("SELECT COUNT(*) FROM trial_countries")
    log.info("trial_countries total: %d", cur.fetchone()[0])
    cur.close()
    conn.close()


if __name__ == "__main__":
    main()
