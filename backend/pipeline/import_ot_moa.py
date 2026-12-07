"""
Import OpenTargets MoA parquet into drug_targets (source='opentargets').

ENSG ids are resolved to gene symbols via Ensembl REST (with local cache table).
"""
from __future__ import annotations
import json
import logging
import time

import httpx
import pandas as pd
import psycopg

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("import_ot")

DB = "postgresql://trial:trial123@localhost:5432/trialbrowser"
PARQUET = "/home/zhepan/chembl-data/ot_moa/drug_mechanism_of_action.parquet"


def ensembl_to_symbol(ensgs: set[str]) -> dict[str, str]:
    """Batch resolve ENSG -> gene symbol via Ensembl POST lookup."""
    out: dict[str, str] = {}
    todo = list(ensgs)
    B = 1000
    for i in range(0, len(todo), B):
        batch = todo[i:i + B]
        for attempt in range(3):
            try:
                r = httpx.post(
                    "https://rest.ensembl.org/lookup/id",
                    params={"expand": "0", "species": "homo_sapiens"},
                    headers={"Content-Type": "application/json", "Accept": "application/json"},
                    content=json.dumps({"ids": batch}),
                    timeout=60,
                )
                if r.status_code == 200:
                    for ensg, info in r.json().items():
                        sym = info.get("display_name") or ""
                        if sym:
                            out[ensg] = sym.upper()
                    break
                elif r.status_code == 429:
                    time.sleep(2)
                else:
                    log.warning("Ensembl %s: %s", r.status_code, r.text[:200])
                    break
            except Exception as e:
                log.warning("Ensembl error: %s", e)
                time.sleep(3)
        log.info("  ENSG resolved: %d / %d", len(out), len(todo))
    return out


def main():
    df = pd.read_parquet(PARQUET)
    log.info("OT MoA rows: %d", len(df))

    conn = psycopg.connect(DB)
    cur = conn.cursor()

    # chembl_id -> drug_id
    cur.execute("SELECT chembl_id, id FROM drugs WHERE chembl_id IS NOT NULL")
    chembl_to_did = {r[0]: r[1] for r in cur.fetchall()}

    # collect all ENSGs
    ensgs: set[str] = set()
    for lst in df["targets"]:
        if hasattr(lst, '__iter__') and not isinstance(lst, str):
            ensgs.update(e for e in lst if isinstance(e, str) and e.startswith("ENSG"))
    log.info("Distinct ENSG targets: %d", len(ensgs))
    ensg_map = ensembl_to_symbol(ensgs)
    log.info("Resolved %d gene symbols", len(ensg_map))

    # ensure targets exist
    cur.execute("SELECT id, gene_symbol FROM targets WHERE gene_symbol IS NOT NULL")
    gene_to_tid = {r[1].upper(): r[0] for r in cur.fetchall()}

    def ensure_target(gene: str) -> int:
        tid = gene_to_tid.get(gene)
        if tid:
            return tid
        cur.execute("SELECT id FROM targets WHERE gene_symbol = %s LIMIT 1", (gene,))
        row = cur.fetchone()
        if row:
            gene_to_tid[gene] = row[0]
            return row[0]
        cur.execute("INSERT INTO targets (gene_symbol, name) VALUES (%s, %s) RETURNING id", (gene, gene))
        tid = cur.fetchone()[0]
        gene_to_tid[gene] = tid
        return tid

    n_rows = 0
    n_links = 0
    new_drugs = 0
    for _, row in df.iterrows():
        cids_raw = row["chemblIds"]
        if hasattr(cids_raw, '__iter__') and not isinstance(cids_raw, str):
            cids = list(cids_raw)
        else:
            cids = [cids_raw]
        genes = set()
        tgt_list = row["targets"]
        if hasattr(tgt_list, '__iter__') and not isinstance(tgt_list, str):
            for ensg in tgt_list:
                if isinstance(ensg, str) and ensg in ensg_map:
                    genes.add(ensg_map[ensg])
        if not genes:
            continue
        # targetName fallback if ENSG unresolved
        for cid in cids:
            if not isinstance(cid, str):
                continue
            did = chembl_to_did.get(cid)
            if not did:
                # create drug entry on the fly
                cur.execute(
                    "INSERT INTO drugs (name, chembl_id) VALUES (%s, %s) ON CONFLICT (chembl_id) DO NOTHING RETURNING id",
                    (cid, cid),
                )
                r = cur.fetchone()
                if r:
                    did = r[0]
                    chembl_to_did[cid] = did
                    new_drugs += 1
                else:
                    cur.execute("SELECT id FROM drugs WHERE chembl_id = %s", (cid,))
                    did = cur.fetchone()[0]
                    chembl_to_did[cid] = did
            for g in genes:
                tid = ensure_target(g)
                cur.execute(
                    "INSERT INTO drug_targets (drug_id, target_id, source) VALUES (%s, %s, 'opentargets') ON CONFLICT DO NOTHING",
                    (did, tid),
                )
                n_links += 1
        n_rows += 1
    log.info("processed %d MoA rows, %d link insertions, %d placeholder drugs", n_rows, n_links, new_drugs)
    conn.commit()

    cur.execute("SELECT COUNT(*) FROM drug_targets")
    total = cur.fetchone()[0]
    cur.execute("SELECT source, COUNT(*) FROM drug_targets GROUP BY source")
    by_src = cur.fetchall()
    log.info("FINAL drug_targets=%d by_source=%s", total, by_src)
    cur.close()
    conn.close()
    log.info("DONE")


if __name__ == "__main__":
    main()
