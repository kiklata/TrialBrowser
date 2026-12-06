"""
Bulk import of drug-target relationships from ChEMBL into TrialBrowser.

Fetches all mechanism records where:
  - max_phase >= 2 (clinically active)
  - disease_efficacy = 1 (target is linked to disease efficacy)

Then resolves:
  - Target details (gene symbol, name) via /target endpoint
  - Drug details (INN, synonyms) via /molecule endpoint

Inserts into: targets, drugs, drug_targets, drug_synonyms, trial_drugs

Usage:
    cd backend
    python -m pipeline.import_chembl_targets
"""
from __future__ import annotations

import logging
import time
from typing import Iterator

import httpx
import psycopg

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("import_chembl")

DATABASE_URL = "postgresql://trial:trial123@localhost:5432/trialbrowser"
CHEMBL_BASE = "https://www.ebi.ac.uk/chembl/api/data"


# ── ChEMBL API helpers ────────────────────────────────────

def chembl_get(path: str, params: dict | None = None, retries: int = 5) -> dict:
    url = f"{CHEMBL_BASE}/{path}"
    for attempt in range(retries):
        try:
            r = httpx.get(url, params={"format": "json", **(params or {})}, timeout=60)
            r.raise_for_status()
            return r.json()
        except Exception as e:
            if attempt == retries - 1:
                raise
            time.sleep(2 ** attempt)
    return {}


def paginate(path: str, key: str, params: dict | None = None, limit: int = 1000) -> Iterator[dict]:
    offset = 0
    while True:
        data = chembl_get(path, {**(params or {}), "limit": limit, "offset": offset})
        items = data.get(key, [])
        yield from items
        if len(items) < limit:
            break
        offset += limit
        time.sleep(0.2)


# ── Fetch all relevant mechanism records ─────────────────

def fetch_mechanisms() -> list[dict]:
    log.info("Fetching ChEMBL mechanism records (max_phase>=2, disease_efficacy=1)…")
    mechs = list(paginate("mechanism", "mechanisms", {
        "max_phase__gte": 2,
        "disease_efficacy": 1,
    }))
    log.info("  %d mechanism records", len(mechs))
    return mechs


# ── Resolve target details ────────────────────────────────

def fetch_targets(target_ids: set[str]) -> dict[str, dict]:
    """Return {chembl_id: {gene_symbol, name}} for all given target IDs."""
    log.info("Fetching %d target records from ChEMBL…", len(target_ids))
    result: dict[str, dict] = {}
    ids = list(target_ids)
    # ChEMBL supports filtering by chembl_id__in (comma-separated, up to ~200 at a time)
    CHUNK = 100
    for i in range(0, len(ids), CHUNK):
        chunk = ids[i:i + CHUNK]
        data = chembl_get("target", {
            "target_chembl_id__in": ",".join(chunk),
            "limit": CHUNK,
        })
        for t in data.get("targets", []):
            cid = t.get("target_chembl_id")
            if not cid:
                continue
            # gene symbol from target_components
            gene_symbol = None
            comps = t.get("target_components", [])
            for comp in comps:
                for syn in comp.get("target_component_synonyms", []):
                    if syn.get("syn_type") == "GENE_SYMBOL":
                        gene_symbol = syn.get("component_synonym")
                        break
                if gene_symbol:
                    break
            result[cid] = {
                "chembl_id": cid,
                "name": t.get("pref_name", ""),
                "gene_symbol": gene_symbol or t.get("pref_name", ""),
                "target_type": t.get("target_type", ""),
            }
        time.sleep(0.2)
        if (i // CHUNK) % 10 == 0:
            log.info("  targets resolved: %d / %d", len(result), len(ids))
    log.info("  targets resolved: %d", len(result))
    return result


# ── Resolve drug details ──────────────────────────────────

def fetch_drugs(drug_ids: set[str]) -> dict[str, dict]:
    """Return {chembl_id: {name, synonyms[]}} for all given molecule IDs."""
    log.info("Fetching %d drug records from ChEMBL…", len(drug_ids))
    result: dict[str, dict] = {}
    ids = list(drug_ids)
    CHUNK = 100
    for i in range(0, len(ids), CHUNK):
        chunk = ids[i:i + CHUNK]
        data = chembl_get("molecule", {
            "molecule_chembl_id__in": ",".join(chunk),
            "limit": CHUNK,
        })
        for m in data.get("molecules", []):
            cid = m.get("molecule_chembl_id")
            if not cid:
                continue
            # Preferred name = INN
            pref = (m.get("pref_name") or "").strip()
            if not pref:
                continue
            synonyms: set[str] = {pref}
            # molecule_synonyms list
            for s in m.get("molecule_synonyms", []):
                syn = (s.get("molecule_synonym") or "").strip()
                if syn:
                    synonyms.add(syn)
            # molecule_hierarchy parent name
            hier = m.get("molecule_hierarchy") or {}
            if hier.get("parent_chembl_id") != cid:
                # it's a salt/variant — record the parent name as synonym too
                pass
            result[cid] = {
                "chembl_id": cid,
                "name": pref,
                "synonyms": list(synonyms),
            }
        time.sleep(0.2)
        if (i // CHUNK) % 10 == 0:
            log.info("  drugs resolved: %d / %d", len(result), len(ids))
    log.info("  drugs resolved: %d", len(result))
    return result


# ── Write to PostgreSQL ───────────────────────────────────

def load(mechs: list[dict], target_map: dict, drug_map: dict) -> None:
    conn = psycopg.connect(DATABASE_URL)
    cur = conn.cursor()

    # 1. Insert targets
    log.info("Inserting targets…")
    for t in target_map.values():
        cur.execute("""
            INSERT INTO targets (chembl_id, name, gene_symbol)
            VALUES (%s, %s, %s)
            ON CONFLICT (chembl_id) DO UPDATE SET
                name = EXCLUDED.name,
                gene_symbol = EXCLUDED.gene_symbol
        """, (t["chembl_id"], t["name"], t["gene_symbol"]))
    conn.commit()
    cur.execute("SELECT COUNT(*) FROM targets")
    log.info("  targets table: %d rows", cur.fetchone()[0])

    # 2. Insert drugs + synonyms
    log.info("Inserting drugs and synonyms…")
    for d in drug_map.values():
        cur.execute("""
            INSERT INTO drugs (chembl_id, name)
            VALUES (%s, %s)
            ON CONFLICT (chembl_id) DO UPDATE SET name = EXCLUDED.name
            RETURNING id
        """, (d["chembl_id"], d["name"]))
        row = cur.fetchone()
        if not row:
            cur.execute("SELECT id FROM drugs WHERE chembl_id = %s", (d["chembl_id"],))
            row = cur.fetchone()
        drug_id = row[0]

        for syn in d["synonyms"]:
            cur.execute("""
                INSERT INTO drug_synonyms (drug_id, synonym)
                VALUES (%s, %s)
                ON CONFLICT DO NOTHING
            """, (drug_id, syn))
    conn.commit()
    cur.execute("SELECT COUNT(*) FROM drugs")
    log.info("  drugs table: %d rows", cur.fetchone()[0])
    cur.execute("SELECT COUNT(*) FROM drug_synonyms")
    log.info("  drug_synonyms table: %d rows", cur.fetchone()[0])

    # 3. Insert drug_targets
    log.info("Inserting drug_targets…")
    n_links = 0
    for mech in mechs:
        tc = mech.get("target_chembl_id")
        dc = mech.get("parent_molecule_chembl_id")
        if tc not in target_map or dc not in drug_map:
            continue
        # Resolve IDs
        cur.execute("SELECT id FROM targets WHERE chembl_id = %s", (tc,))
        t_row = cur.fetchone()
        cur.execute("SELECT id FROM drugs WHERE chembl_id = %s", (dc,))
        d_row = cur.fetchone()
        if not t_row or not d_row:
            continue
        cur.execute("""
            INSERT INTO drug_targets (drug_id, target_id)
            VALUES (%s, %s)
            ON CONFLICT DO NOTHING
        """, (d_row[0], t_row[0]))
        n_links += 1
    conn.commit()
    cur.execute("SELECT COUNT(*) FROM drug_targets")
    log.info("  drug_targets table: %d rows (inserted %d)", cur.fetchone()[0], n_links)

    # 4. Rebuild trial_drugs
    log.info("Rebuilding trial_drugs (name + synonym matching)…")
    cur.execute("TRUNCATE trial_drugs")
    # Step 1: exact + suffix match (index-assisted, fast)
    cur.execute("""
        INSERT INTO trial_drugs (nct_id, drug_id)
        SELECT DISTINCT i.nct_id, ds.drug_id
        FROM interventions i
        JOIN drug_synonyms ds
          ON lower(i.name) = lower(ds.synonym)
          OR lower(i.name) = lower(ds.synonym || ' injection')
          OR lower(i.name) = lower(ds.synonym || ' tablet')
          OR lower(i.name) = lower(ds.synonym || ' oral')
          OR lower(i.name) = lower(ds.synonym || ' subcutaneous')
        WHERE i.is_noise = FALSE OR i.is_noise IS NULL
        ON CONFLICT DO NOTHING
    """)
    conn.commit()
    # Step 2: prefix match — "Tamoxifen 40mg", "Pembrolizumab (MK-3475)" etc.
    cur.execute("""
        INSERT INTO trial_drugs (nct_id, drug_id)
        SELECT DISTINCT i.nct_id, ds.drug_id
        FROM interventions i
        JOIN drug_synonyms ds
          ON lower(i.name) LIKE lower(ds.synonym) || ' %'
          OR lower(i.name) LIKE lower(ds.synonym) || '(%'
        WHERE (i.is_noise = FALSE OR i.is_noise IS NULL)
          AND length(ds.synonym) >= 5
        ON CONFLICT DO NOTHING
    """)
    conn.commit()
    cur.execute("SELECT COUNT(*) FROM trial_drugs")
    log.info("  trial_drugs table: %d rows", cur.fetchone()[0])

    cur.close()
    conn.close()


def main():
    t0 = time.time()

    # 1. Fetch all mechanism records
    mechs = fetch_mechanisms()

    # Collect distinct target and drug IDs
    target_ids = {m["target_chembl_id"] for m in mechs if m.get("target_chembl_id")}
    drug_ids   = {m["parent_molecule_chembl_id"] for m in mechs if m.get("parent_molecule_chembl_id")}
    log.info("Distinct targets: %d, drugs: %d", len(target_ids), len(drug_ids))

    # 2. Resolve details
    target_map = fetch_targets(target_ids)
    drug_map   = fetch_drugs(drug_ids)

    # 3. Write to DB
    load(mechs, target_map, drug_map)

    log.info("ALL DONE in %.1f minutes", (time.time() - t0) / 60)


if __name__ == "__main__":
    main()
