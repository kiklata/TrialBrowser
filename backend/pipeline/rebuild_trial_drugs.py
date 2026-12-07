"""
Rebuild trial_drugs quickly in Python (in-memory matching):
  1. exact (case-insensitive) + suffix variants (injection/tablet/capsule/solution)
  2. word-boundary prefix: "<synonym> ..." or "<synonym>(..."
  3. hyphen-stripped variants both ways
Batch-insert via execute_many.
"""
from __future__ import annotations
import logging
import psycopg

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("rebuild_td")

DB = "postgresql://trial:trial123@localhost:5432/trialbrowser"

SUFFIXES = ["", " injection", " tablet", " capsule", " solution", " tablets",
            " capsules", " injection solution", " for injection", " oral"]


def main():
    conn = psycopg.connect(DB)
    cur = conn.cursor()

    # synonyms -> drug ids (lower, plus hyphen-stripped)
    cur.execute("SELECT lower(synonym), drug_id FROM drug_synonyms")
    syn_exact: dict[str, set[int]] = {}
    syn_nohyph: dict[str, set[int]] = {}
    for syn, did in cur.fetchall():
        if len(syn) >= 3:
            syn_exact.setdefault(syn, set()).add(did)
            nh = syn.replace("-", "").replace(" ", "")
            if len(nh) >= 4:
                syn_nohyph.setdefault(nh, set()).add(did)
    # drugs.name too
    cur.execute("SELECT lower(name), id FROM drugs")
    for nm, did in cur.fetchall():
        if len(nm) >= 3:
            syn_exact.setdefault(nm, set()).add(did)
    # prefix index: sorted synonym names >=5 chars for word-boundary prefix matching
    prefixes = sorted(s for s in syn_exact if len(s) >= 5)
    log.info("synonym index: %d exact, %d nohyph, %d prefixes", len(syn_exact), len(syn_nohyph), len(prefixes))

    # prefix sets per drug (avoid rescanning): for each prefix store drug ids
    # Use a simple dict-based approach with set of (prefix)->ids
    pref_ids: dict[str, set[int]] = {}
    for p in prefixes:
        pref_ids[p] = syn_exact[p]

    # distinct intervention names
    cur.execute("""
        SELECT DISTINCT lower(name), nct_id FROM interventions
        WHERE type IN ('DRUG','BIOLOGICAL')
          AND (is_noise = FALSE OR is_noise IS NULL)
          AND length(name) BETWEEN 3 AND 80
    """)
    rows = cur.fetchall()
    log.info("interventions: %d (name, nct) rows", len(rows))

    links: set[tuple[str, int]] = set()
    n_exact = n_pref = n_nohyph = 0
    for name, nct in rows:
        matched: set[int] = set()
        # exact + suffix
        base = name
        for suf in SUFFIXES:
            ids = syn_exact.get(base + suf)
            if ids:
                matched |= ids
        # word-boundary prefix: name starts with synonym + space / (
        # check the longest possible prefix of name
        words = name.split()
        # try full name minus last word, etc. — instead: binary search prefixes
        # simpler: check progressively shorter word-joins of the name
        for k in range(len(words), 0, -1):
            cand = " ".join(words[:k])
            if len(cand) < 5:
                break
            ids = pref_ids.get(cand)
            if ids:
                matched |= ids
                break
        # hyphen-stripped variant (AZD0156 in name -> AZD-0156 synonym)
        nh = base.replace("-", "").replace(" ", "")
        if len(nh) >= 4:
            ids = syn_nohyph.get(nh)
            if ids:
                matched |= ids

        for did in matched:
            if (nct, did) not in links:
                links.add((nct, did))

    log.info("computed %d trial_drug links", len(links))
    cur.execute("TRUNCATE trial_drugs")
    # batch insert
    data = list(links)
    B = 10000
    for i in range(0, len(data), B):
        cur.executemany(
            "INSERT INTO trial_drugs (nct_id, drug_id) VALUES (%s, %s) ON CONFLICT DO NOTHING",
            data[i:i + B],
        )
    conn.commit()
    cur.execute("SELECT COUNT(*) FROM trial_drugs")
    log.info("trial_drugs: %d", cur.fetchone()[0])
    cur.close()
    conn.close()
    log.info("DONE")


if __name__ == "__main__":
    main()
