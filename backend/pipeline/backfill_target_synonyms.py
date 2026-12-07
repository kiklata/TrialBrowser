"""
Backfill target_synonyms from ChEMBL target_component_synonyms.
Fetches all 2107 targets in batches of 100, stores synonyms including
common aliases like BCMA (TNFRSF17), PD-1 (PDCD1), HER2 (ERBB2), etc.

Usage:
    cd backend
    python3 -m pipeline.backfill_target_synonyms
"""
from __future__ import annotations
import logging, time
import httpx
import psycopg

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("backfill_target_synonyms")

DB   = "postgresql://trial:trial123@localhost:5432/trialbrowser"
BASE = "https://www.ebi.ac.uk/chembl/api/data"
CHUNK = 100


def fetch_synonyms_batch(chembl_ids: list[str]) -> dict[str, list[dict]]:
    """Return {chembl_id: [{synonym, syn_type}, ...]} for a batch of target IDs."""
    for attempt in range(5):
        try:
            r = httpx.get(f"{BASE}/target", params={
                "target_chembl_id__in": ",".join(chembl_ids),
                "limit": len(chembl_ids),
                "format": "json",
            }, timeout=90)
            r.raise_for_status()
            result: dict[str, list[dict]] = {}
            for t in r.json().get("targets", []):
                cid = t.get("target_chembl_id")
                if not cid:
                    continue
                syns: list[dict] = []
                for comp in t.get("target_components", []):
                    for s in comp.get("target_component_synonyms", []):
                        syn = (s.get("component_synonym") or "").strip()
                        if syn:
                            syns.append({"synonym": syn, "syn_type": s.get("syn_type", "")})
                result[cid] = syns
            return result
        except Exception as e:
            log.warning("Attempt %d failed: %s", attempt + 1, e)
            time.sleep(2 ** attempt)
    return {}


def main():
    conn = psycopg.connect(DB)
    cur  = conn.cursor()

    cur.execute("SELECT id, chembl_id FROM targets WHERE chembl_id IS NOT NULL ORDER BY id")
    rows = cur.fetchall()
    log.info("Backfilling synonyms for %d targets", len(rows))

    total = 0
    for i in range(0, len(rows), CHUNK):
        batch = rows[i : i + CHUNK]
        id_map = {chembl_id: tid for tid, chembl_id in batch}
        syns_map = fetch_synonyms_batch(list(id_map.keys()))

        for chembl_id, syns in syns_map.items():
            tid = id_map.get(chembl_id)
            if not tid:
                continue
            for s in syns:
                cur.execute("""
                    INSERT INTO target_synonyms (target_id, synonym, syn_type)
                    VALUES (%s, %s, %s)
                    ON CONFLICT DO NOTHING
                """, (tid, s["synonym"], s["syn_type"]))
                total += 1

        conn.commit()
        log.info("  %d / %d  |  rows inserted so far: %d",
                 min(i + CHUNK, len(rows)), len(rows), total)
        time.sleep(0.3)

    log.info("DONE — %d target_synonym rows inserted", total)
    cur.close()
    conn.close()


if __name__ == "__main__":
    main()
