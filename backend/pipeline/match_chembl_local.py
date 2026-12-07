"""
Match all unmatched intervention names against a local ChEMBL SQLite dump.

Steps:
  1. Load ChEMBL molecule_dictionary (chembl_id, pref_name, max_phase) and
     molecule_synonyms (synonym -> molregno)
  2. For each unmatched CT.gov name, try exact match on pref_name then synonym
     (case-insensitive)
  3. Output TSV: ct_name, chembl_id, pref_name, max_phase
  4. Import script then inserts into drugs/drug_synonyms and links trials

Usage: python -m pipeline.match_chembl_local <chembl_sqlite_path> <names_tsv>
"""
from __future__ import annotations
import csv
import sqlite3
import sys
import logging

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("match_local")


def main():
    chembl_db = sys.argv[1]  # path to chembl sqlite
    names_tsv = sys.argv[2]  # name \t freq
    out_tsv = sys.argv[3]

    # Load candidate names (lowercased)
    names: dict[str, int] = {}
    with open(names_tsv, encoding="utf-8") as f:
        for line in f:
            parts = line.rstrip("\n").split("\t")
            if len(parts) >= 2:
                names[parts[0].lower()] = int(parts[1])
    log.info("Loaded %d unmatched names", len(names))

    con = sqlite3.connect(chembl_db)
    cur = con.cursor()

    # Build lookup: lowercase name -> (chembl_id, pref_name, max_phase)
    # Prefer molecules that are parents of their hierarchy and have max_phase >= 1
    lookup: dict[str, tuple[str, str, int]] = {}
    score = {}  # name -> priority (lower better)

    def add(name: str | None, chembl_id: str, pref: str | None, phase, is_parent: bool, is_drug: bool):
        if not name:
            return
        key = name.strip().lower()
        if len(key) < 3 or key not in names:
            return
        pri = 0 if (is_drug and is_parent) else (1 if is_parent else 2)
        if key not in lookup or pri < score[key]:
            lookup[key] = (chembl_id, pref or chembl_id, int(phase or 0))
            score[key] = pri

    log.info("Scanning molecule_dictionary (pref_names)…")
    cur.execute("""
        SELECT md.molregno, md.chembl_id, md.pref_name, md.max_phase,
               (mh.parent_molregno IS NULL OR mh.parent_molregno = md.molregno) AS is_parent
        FROM molecule_dictionary md
        LEFT JOIN molecule_hierarchy mh ON mh.molregno = md.molregno
        WHERE md.pref_name IS NOT NULL
    """)
    n = 0
    for molregno, chembl_id, pref, phase, is_parent in cur.fetchall():
        add(pref, chembl_id, pref, phase, is_parent, (phase or 0) >= 1)
        n += 1
    log.info("  %d molecules, %d pref_name hits", n, len(lookup))

    log.info("Scanning molecule_synonyms…")
    cur.execute("""
        SELECT ms.synonyms, md.chembl_id, md.pref_name, md.max_phase,
               (mh.parent_molregno IS NULL OR mh.parent_molregno = md.molregno) AS is_parent
        FROM molecule_synonyms ms
        JOIN molecule_dictionary md ON md.molregno = ms.molregno
        LEFT JOIN molecule_hierarchy mh ON mh.molregno = md.molregno
    """)
    n = 0
    for syn, chembl_id, pref, phase, is_parent in cur.fetchall():
        add(syn, chembl_id, pref, phase, is_parent, (phase or 0) >= 1)
        n += 1
        if n % 2_000_000 == 0:
            log.info("  %d synonyms scanned, lookup size %d", n, len(lookup))
    log.info("  %d synonyms, lookup size %d", n, len(lookup))

    # Match
    matched = 0
    with open(out_tsv, "w", encoding="utf-8") as f:
        w = csv.writer(f, delimiter="\t")
        for name, freq in names.items():
            if name in lookup:
                chembl_id, pref, phase = lookup[name]
                w.writerow([name, freq, chembl_id, pref, phase])
                matched += 1

    log.info("Matched %d / %d names (%.1f%%)", matched, len(names), 100 * matched / max(1, len(names)))
    con.close()


if __name__ == "__main__":
    main()
