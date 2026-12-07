"""
Fetch mechanism_of_action from ChEMBL for all drugs in the DB.
Updates drugs.mechanism in place.

Usage:
    cd backend
    python -m pipeline.fetch_mechanisms
"""
from __future__ import annotations

import time
import sys
import psycopg
import httpx

DB_URL = "postgresql://trial:trial123@localhost:5432/trialbrowser"
CHEMBL_API = "https://www.ebi.ac.uk/chembl/api/data/mechanism.json"
BATCH = 50      # ChEMBL accepts up to ~50 IDs in __in filter
SLEEP  = 0.3    # seconds between requests


def fetch_batch(ids: list[str], client: httpx.Client) -> dict[str, str]:
    """Return {chembl_id: mechanism_of_action} for a batch of IDs."""
    joined = ",".join(ids)
    r = client.get(CHEMBL_API, params={
        "molecule_chembl_id__in": joined,
        "format": "json",
        "limit": len(ids) * 5,   # each drug can have multiple mechanisms
        "offset": 0,
    }, timeout=30)
    r.raise_for_status()
    data = r.json()

    result: dict[str, str] = {}
    for m in data.get("mechanisms", []):
        cid  = m["molecule_chembl_id"]
        moa  = m.get("mechanism_of_action") or ""
        # Keep the entry with disease_efficacy=1 preferentially,
        # otherwise the first one seen.
        if cid not in result or m.get("disease_efficacy") == 1:
            result[cid] = moa
    return result


def main() -> None:
    conn = psycopg.connect(DB_URL)
    cur  = conn.cursor()

    cur.execute("""
        SELECT chembl_id FROM drugs
        WHERE mechanism IS NULL AND chembl_id IS NOT NULL
        ORDER BY chembl_id
    """)
    rows = cur.fetchall()
    ids  = [r[0] for r in rows]
    total = len(ids)
    print(f"Drugs missing mechanism: {total:,}")

    updated = 0
    errors  = 0

    with httpx.Client() as client:
        for start in range(0, total, BATCH):
            batch = ids[start:start + BATCH]
            try:
                mech_map = fetch_batch(batch, client)
            except Exception as e:
                print(f"  [!] batch {start}–{start+len(batch)}: {e}", file=sys.stderr)
                errors += 1
                time.sleep(2)
                continue

            for cid, moa in mech_map.items():
                if moa:
                    cur.execute(
                        "UPDATE drugs SET mechanism = %s WHERE chembl_id = %s",
                        (moa, cid),
                    )
                    updated += 1

            conn.commit()
            done = min(start + BATCH, total)
            print(f"  {done:>5}/{total}  filled this batch: {len(mech_map)}", end="\r")
            time.sleep(SLEEP)

    print()
    print(f"Done. Updated {updated:,} rows, {errors} batch errors.")
    cur.execute("SELECT count(*) FROM drugs WHERE mechanism IS NOT NULL")
    print(f"Drugs with mechanism now: {cur.fetchone()[0]:,} / {total + 17}")
    conn.close()


if __name__ == "__main__":
    main()
