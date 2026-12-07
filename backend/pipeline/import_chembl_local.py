"""
Import locally-matched ChEMBL molecules + rebuild drug_targets cleanly.

Steps:
  1. Insert new drugs (from matched TSV) + synonyms
  2. TRUNCATE drug_targets (removes keyword-inference pollution)
  3. Rebuild ALL drug_targets from ChEMBL SQLite drug_mechanism
     (gene symbols via component_synonyms) — source='chembl'
  4. Print stats

Usage:
  python -m pipeline.import_chembl_local <matched_tsv> <chembl_sqlite>
"""
from __future__ import annotations
import csv
import sqlite3
import sys
import logging
import psycopg

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("import_local")

DB = "postgresql://trial:trial123@localhost:5432/trialbrowser"


def main():
    matched_tsv, chembl_db = sys.argv[1], sys.argv[2]

    # ---- 1. load matched TSV ----
    names_for: dict[str, list[str]] = {}   # chembl_id -> CT names
    mol_info: dict[str, tuple[str, int]] = {}  # chembl_id -> (pref_name, max_phase)
    with open(matched_tsv, encoding="utf-8") as f:
        for ct_name, freq, chembl_id, pref_name, phase in csv.reader(f, delimiter="\t"):
            names_for.setdefault(chembl_id, []).append(ct_name)
            if chembl_id not in mol_info:
                mol_info[chembl_id] = (pref_name, int(phase or 0))
    log.info("%d distinct molecules matched, %d CT names", len(mol_info), sum(len(v) for v in names_for.values()))

    conn = psycopg.connect(DB)
    cur = conn.cursor()

    cur.execute("SELECT chembl_id, id FROM drugs WHERE chembl_id IS NOT NULL")
    chembl_to_id = {r[0]: r[1] for r in cur.fetchall()}
    cur.execute("SELECT lower(name) FROM drugs UNION SELECT lower(synonym) FROM drug_synonyms")
    existing_names = {r[0] for r in cur.fetchall()}

    # insert new drugs
    new_drugs = 0
    for cid, (pref, phase) in mol_info.items():
        if cid in chembl_to_id:
            continue
        display = pref if pref and pref.lower() not in existing_names else cid
        cur.execute(
            "INSERT INTO drugs (name, chembl_id) VALUES (%s, %s) RETURNING id",
            (display, cid),
        )
        chembl_to_id[cid] = cur.fetchone()[0]
        existing_names.add(display.lower())
        new_drugs += 1
    log.info("%d new drugs inserted", new_drugs)

    # insert synonyms
    n_syn = 0
    for cid, ctnames in names_for.items():
        did = chembl_to_id.get(cid)
        if not did:
            continue
        for nm in ctnames:
            if nm.lower() in existing_names:
                continue
            cur.execute(
                "INSERT INTO drug_synonyms (drug_id, synonym) VALUES (%s, %s) ON CONFLICT DO NOTHING",
                (did, nm),
            )
            existing_names.add(nm.lower())
            n_syn += 1
    log.info("%d new synonyms inserted", n_syn)

    # ---- 2. wipe polluted drug_targets ----
    cur.execute("TRUNCATE drug_targets")
    log.info("drug_targets truncated (removing keyword pollution)")

    # ---- 3. rebuild from ChEMBL drug_mechanism ----
    con = sqlite3.connect(chembl_db)
    # tid -> gene symbols (human targets only)
    tid_genes: dict[int, set[str]] = {}
    for tid, syn in con.execute("""
        SELECT tc.tid, cs.component_synonym
        FROM target_components tc
        JOIN component_sequences cseq ON cseq.component_id = tc.component_id
        JOIN component_synonyms cs ON cs.component_id = cseq.component_id
        WHERE cs.syn_type = 'GENE_SYMBOL'
    """):
        tid_genes.setdefault(tid, set()).add(syn.upper())

    # molregno -> chembl_id for molecules we know about (all in drugs table)
    molregno_cid: dict[int, str] = {}
    for molregno, cid in con.execute("SELECT molregno, chembl_id FROM molecule_dictionary"):
        molregno_cid[molregno] = cid
    con.close()

    # gene -> target id in our DB (create missing)
    cur.execute("SELECT id, gene_symbol FROM targets WHERE gene_symbol IS NOT NULL")
    gene_to_tid = {r[1].upper(): r[0] for r in cur.fetchall()}

    def ensure_target(gene: str) -> int | None:
        tid = gene_to_tid.get(gene)
        if tid:
            return tid
        cur.execute("SELECT id FROM targets WHERE gene_symbol = %s LIMIT 1", (gene,))
        row = cur.fetchone()
        if row:
            gene_to_tid[gene] = row[0]
            return row[0]
        cur.execute(
            "INSERT INTO targets (gene_symbol, name) VALUES (%s, %s) RETURNING id",
            (gene, gene),
        )
        tid = cur.fetchone()[0]
        gene_to_tid[gene] = tid
        return tid

    n_dt = 0
    # stream drug_mechanism
    con = sqlite3.connect(chembl_db)
    for molregno, tid in con.execute("SELECT molregno, tid FROM drug_mechanism"):
        cid = molregno_cid.get(molregno)
        did = chembl_to_id.get(cid)
        if not did:
            continue
        for gene in tid_genes.get(tid, ()):
            tgt = ensure_target(gene)
            if not tgt:
                continue
            cur.execute(
                "INSERT INTO drug_targets (drug_id, target_id, source) VALUES (%s, %s, 'chembl') ON CONFLICT DO NOTHING",
                (did, tgt),
            )
            n_dt += 1
    con.close()
    log.info("drug_targets rebuilt: %d link insertions (source=chembl)", n_dt)

    conn.commit()

    cur.execute("SELECT COUNT(*) FROM drugs")
    drugs_n = cur.fetchone()[0]
    cur.execute("SELECT COUNT(*) FROM drug_targets")
    dt_n = cur.fetchone()[0]
    cur.execute("SELECT COUNT(*) FROM targets")
    tg_n = cur.fetchone()[0]
    log.info("FINAL: drugs=%d targets=%d drug_targets=%d", drugs_n, tg_n, dt_n)

    cur.close()
    conn.close()
    log.info("DONE")


if __name__ == "__main__":
    main()
