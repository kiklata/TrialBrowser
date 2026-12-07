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
        WITH per_target AS (
            SELECT
                tg.id,
                tg.gene_symbol,
                tg.name                                     AS full_name,
                tg.family,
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
            GROUP BY tg.id, tg.gene_symbol, tg.name, tg.family
        ),
        -- For targets belonging to a family, pick the representative with most trials
        family_rep AS (
            SELECT DISTINCT ON (family)
                family,
                id AS rep_id
            FROM per_target
            WHERE family IS NOT NULL
            ORDER BY family, trial_count DESC
        )
        SELECT
            pt.gene_symbol  AS topic,
            pt.full_name,
            pt.family,
            pt.drug_count,
            pt.trial_count,
            pt.phase3_count,
            pt.recruiting_count,
            pt.top_drug,
            -- subunit_count: how many targets share this family
            (SELECT count(*) FROM per_target pt2 WHERE pt2.family = pt.family) AS subunit_count,
            -- member_genes: list of all subunit symbols (only for family members)
            (SELECT array_agg(pt2.gene_symbol ORDER BY pt2.gene_symbol)
             FROM per_target pt2 WHERE pt2.family = pt.family) AS member_genes
        FROM per_target pt
        WHERE pt.family IS NULL   -- standalone targets always shown
           OR pt.id = (SELECT rep_id FROM family_rep fr WHERE fr.family = pt.family)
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
