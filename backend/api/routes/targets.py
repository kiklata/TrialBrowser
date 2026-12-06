"""
/api/targets  — list canonical targets with drug + trial counts
/api/drugs    — list canonical drugs with target + trial counts
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy import text
from sqlalchemy.orm import Session

from api.deps import get_db

router = APIRouter()


@router.get("/targets")
def list_targets(db: Session = Depends(get_db)):
    rows = db.execute(text("""
        SELECT
            tg.gene_symbol                              AS topic,
            tg.name                                     AS full_name,
            count(DISTINCT d.id)                        AS drug_count,
            count(DISTINCT td.nct_id)                   AS trial_count,
            count(DISTINCT td.nct_id) FILTER (WHERE t.phase = 'PHASE3')      AS phase3_count,
            count(DISTINCT td.nct_id) FILTER (WHERE t.status = 'RECRUITING') AS recruiting_count,
            (
                SELECT d2.name FROM drugs d2
                JOIN drug_targets dt2 ON dt2.drug_id = d2.id
                JOIN trial_drugs td2  ON td2.drug_id = d2.id
                WHERE dt2.target_id = tg.id
                GROUP BY d2.name ORDER BY count(*) DESC LIMIT 1
            ) AS top_drug
        FROM targets tg
        JOIN drug_targets dt ON dt.target_id = tg.id
        JOIN drugs d         ON d.id          = dt.drug_id
        JOIN trial_drugs td  ON td.drug_id    = d.id
        JOIN trials t        ON t.nct_id      = td.nct_id
        GROUP BY tg.id, tg.gene_symbol, tg.name
        ORDER BY trial_count DESC
    """)).mappings().all()
    return [dict(r) for r in rows]


@router.get("/drugs")
def list_drugs(db: Session = Depends(get_db)):
    rows = db.execute(text("""
        SELECT
            d.name,
            d.chembl_id,
            d.mechanism,
            array_agg(DISTINCT tg.gene_symbol) AS targets,
            count(DISTINCT td.nct_id)           AS trial_count,
            count(DISTINCT td.nct_id) FILTER (WHERE t.phase = 'PHASE3')      AS phase3_count,
            count(DISTINCT td.nct_id) FILTER (WHERE t.status = 'RECRUITING') AS recruiting_count,
            (
                SELECT t2.lead_sponsor FROM trials t2
                JOIN trial_drugs td2 ON td2.nct_id = t2.nct_id
                WHERE td2.drug_id = d.id AND t2.lead_sponsor IS NOT NULL
                GROUP BY t2.lead_sponsor ORDER BY count(*) DESC LIMIT 1
            ) AS top_sponsor
        FROM drugs d
        JOIN drug_targets dt ON dt.drug_id   = d.id
        JOIN targets tg      ON tg.id        = dt.target_id
        JOIN trial_drugs td  ON td.drug_id   = d.id
        JOIN trials t        ON t.nct_id     = td.nct_id
        GROUP BY d.id, d.name, d.chembl_id, d.mechanism
        ORDER BY trial_count DESC
    """)).mappings().all()
    return [dict(r) for r in rows]
