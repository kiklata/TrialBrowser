"""
Resolve unmatched intervention names against ChEMBL molecules API.

Reads candidate names, queries ChEMBL for each (name -> CHEMBL molecule),
and writes matched entries to a TSV for DB import.

Rate: ~2-3 req/s with parallelism => 17k names in ~2h.
Faster path: use the /api/data/molecule filter by pref_name in batches.
"""
import httpx
import time
import sys
import json
from concurrent.futures import ThreadPoolExecutor, as_completed

CANDIDATES = "/home/zhepan/.claude/jobs/2a77cf10/tmp/candidate_drugs.tsv"
OUTPUT = "/home/zhepan/.claude/jobs/2a77cf10/tmp/matched_molecules.tsv"

def load_candidates():
    cands = []
    with open(CANDIDATES) as f:
        for line in f:
            parts = line.strip().split("|")
            if len(parts) == 2:
                cands.append((parts[0], int(parts[1])))
    return cands

def query_chembl(name: str, trial_count: int):
    """Query ChEMBL for a molecule by preferred name or synonym."""
    try:
        # Try pref_name first
        r = httpx.get(
            "https://www.ebi.ac.uk/chembl/api/data/molecule.json",
            params={"pref_name__iexact": name, "limit": 1},
            timeout=20,
        )
        if r.status_code == 200:
            mols = r.json().get("molecules", [])
            if mols:
                m = mols[0]
                return (name, trial_count, m.get("molecule_chembl_id"),
                        m.get("pref_name"), m.get("max_phase"))

        # Then try synonym search
        r2 = httpx.get(
            "https://www.ebi.ac.uk/chembl/api/data/molecule.json",
            params={"molecule_synonyms__molecule_synonym__iexact": name, "limit": 5},
            timeout=20,
        )
        if r2.status_code == 200:
            mols = r2.json().get("molecules", [])
            if mols:
                # Prefer parent molecules
                for m in mols:
                    if m.get("molecule_hierarchy", {}).get("parent_chembl_id") == m.get("molecule_chembl_id"):
                        return (name, trial_count, m.get("molecule_chembl_id"),
                                m.get("pref_name"), m.get("max_phase"))
                m = mols[0]
                return (name, trial_count, m.get("molecule_chembl_id"),
                        m.get("pref_name"), m.get("max_phase"))
        return None
    except Exception:
        return None


def main():
    cands = load_candidates()
    print(f"Loaded {len(cands)} candidates", flush=True)

    matched = []
    n_done = 0
    t0 = time.time()

    # Load already-matched names to skip
    import psycopg
    conn = psycopg.connect("postgresql://trial:trial123@localhost:5432/trialbrowser")
    cur = conn.cursor()
    cur.execute("SELECT lower(synonym) FROM drug_synonyms")
    known = {r[0] for r in cur.fetchall()}
    cur.execute("SELECT lower(name) FROM drugs")
    known |= {r[0] for r in cur.fetchall()}
    conn.close()

    todo = [(n, c) for n, c in cands if n.lower() not in known]
    print(f"Skipping {len(cands)-len(todo)} already-known; querying {len(todo)}", flush=True)

    def work(item):
        name, cnt = item
        time.sleep(0.05)  # light throttle
        return query_chembl(name, cnt)

    with ThreadPoolExecutor(max_workers=8) as ex:
        futures = {ex.submit(work, item): item for item in todo}
        for fut in as_completed(futures):
            n_done += 1
            res = fut.result()
            if res:
                matched.append(res)
            if n_done % 500 == 0:
                rate = n_done / (time.time() - t0)
                print(f"  {n_done}/{len(todo)} done, {len(matched)} matched "
                      f"({rate:.0f}/s, {(len(todo)-n_done)/rate/60:.0f} min left)", flush=True)

    with open(OUTPUT, "w") as f:
        for row in matched:
            f.write("\t".join(str(x) for x in row) + "\n")

    print(f"Matched {len(matched)} of {len(todo)} — saved to {OUTPUT}", flush=True)
    print(f"Total time: {(time.time()-t0)/60:.1f} min", flush=True)


if __name__ == "__main__":
    main()
