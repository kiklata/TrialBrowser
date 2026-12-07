"""
Extract research codes (AZD0156, GDC-0077, INCB054828...) from ClinicalTrials.gov
keywords and interventions, resolve them against ChEMBL molecule_synonyms,
and add as drug_synonyms so the codes become searchable drug names.

Also renames placeholder drugs (name = CHEMBLxxxx) to their best research code.
"""
from __future__ import annotations
import re
import sqlite3
import logging
import psycopg

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("extract_codes")

DB = "postgresql://trial:trial123@localhost:5432/trialbrowser"
CHEMBL = "/home/zhepan/chembl-data/chembl_37/chembl_37_sqlite/chembl_37.db"

# Research code patterns: prefix + digits/hyphen
CODE_RE = re.compile(r"\b((?:AZD|GDC|LY|INCB|BMS|MK|PF|SAR|RG|LOXO|DS|HLX|SHR|JS001|GB|TQB|FCN|SIM|AK|AMG|ABBV|BI|BAY|CC|CX|E|GSK|JNJ|KRTX|MRTX|NMS|ONO|TAK|VHL|XC|ZD|ENMD|ALT|ARQ|BCD|HM|KL|MIL|MVC|OBI|PBI|RC|SG|TAS|Zan)\-?\d{2,7}[a-z]?)\b", re.IGNORECASE)


def main():
    # 1. collect codes from keywords + interventions
    conn = psycopg.connect(DB)
    cur = conn.cursor()
    codes: dict[str, int] = {}
    for sql in ("SELECT DISTINCT keyword FROM keywords WHERE length(keyword) < 120",
                "SELECT DISTINCT name FROM interventions WHERE is_noise = FALSE OR is_noise IS NULL"):
        cur.execute(sql)
        for (txt,) in cur.fetchall():
            if not txt:
                continue
            for m in CODE_RE.findall(txt):
                c = m.upper().replace("ZD", "ZD")  # normalize ZDxxx -> AZDxxx
                codes[c] = codes.get(c, 0) + 1
    log.info("extracted %d distinct research-code-like tokens", len(codes))

    # 2. resolve against ChEMBL molecule_synonyms (RESEARCH_CODE first, then any)
    con = sqlite3.connect(CHEMBL)
    chembl_lookup: dict[str, tuple[str, str]] = {}  # code -> (chembl_id, pref_name)
    for syn in codes:
        for syn_type in ("RESEARCH_CODE", "OTHER", "INN", "USAN"):
            row = con.execute("""
                SELECT md.chembl_id, md.pref_name FROM molecule_synonyms ms
                JOIN molecule_dictionary md ON md.molregno = ms.molregno
                WHERE upper(replace(ms.synonyms,'-','')) = ?
                  AND ms.syn_type = ? LIMIT 1
            """, (syn.replace("-", ""), syn_type)).fetchone()
            if row:
                chembl_lookup[syn] = row
                break
    con.close()
    log.info("resolved %d codes to ChEMBL molecules", len(chembl_lookup))

    # 3. load our drug ids by chembl_id
    cur.execute("SELECT chembl_id, id, name FROM drugs WHERE chembl_id IS NOT NULL")
    cid_to_drug = {r[0]: (r[1], r[2]) for r in cur.fetchall()}
    cur.execute("SELECT lower(synonym) FROM drug_synonyms")
    have = {r[0] for r in cur.fetchall()}
    cur.execute("SELECT lower(name) FROM drugs")
    have |= {r[0] for r in cur.fetchall()}

    n_syn = 0
    n_rename = 0
    for code, (cid, pref) in chembl_lookup.items():
        entry = cid_to_drug.get(cid)
        if entry:
            did, cur_name = entry
        else:
            # create a new drug for this molecule
            display = (pref or code) if (pref or code).lower() not in have else code
            cur.execute("INSERT INTO drugs (name, chembl_id) VALUES (%s,%s) RETURNING id", (display, cid))
            did = cur.fetchone()[0]
            cid_to_drug[cid] = (did, display)
            have.add(display.lower())
        # rename placeholder name
        if entry and cur_name.startswith("CHEMBL"):
            cur.execute("UPDATE drugs SET name=%s WHERE id=%s", (code, did))
            n_rename += 1
        if code.lower() not in have:
            cur.execute("INSERT INTO drug_synonyms (drug_id, synonym) VALUES (%s,%s) ON CONFLICT DO NOTHING", (did, code))
            have.add(code.lower())
            n_syn += 1

    conn.commit()
    log.info("inserted %d code synonyms, renamed %d placeholder drugs", n_syn, n_rename)

    # stats
    cur.execute("SELECT COUNT(*) FROM drugs")
    log.info("drugs: %d", cur.fetchone()[0])
    cur.close()
    conn.close()
    log.info("DONE")


if __name__ == "__main__":
    main()
