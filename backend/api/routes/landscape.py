"""
/api/landscape  — drug × phase matrix via proper drug_targets relationship

query param can be:
  - gene symbol:  GLP1R
  - drug name:    semaglutide
  - sponsor name: ?sponsor=Novo Nordisk
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy import text
from sqlalchemy.orm import Session

from api.deps import get_db

router = APIRouter()


@router.get("/landscape")
def landscape(
    target: str | None = Query(None, description="Gene symbol, e.g. 'GLP1R'"),
    drug:   str | None = Query(None, description="Drug name, e.g. 'semaglutide'"),
    limit:  int = Query(25, ge=1, le=100),
    db: Session = Depends(get_db),
):
    """
    Drug × phase matrix.
    Filter by target (all drugs hitting that target) OR by drug (that drug's trials).
    """
    if not target and not drug:
        return []

    if target:
        # All drugs that target this gene → all their trials
        rows = db.execute(text("""
            SELECT
                d.name                                                              AS drug,
                COUNT(*) FILTER (WHERE t.phase = 'PHASE1')                        AS phase1,
                COUNT(*) FILTER (WHERE t.phase IN ('PHASE2','PHASE2_3'))          AS phase2,
                COUNT(*) FILTER (WHERE t.phase = 'PHASE3' OR t.phase = 'PHASE2_3') AS phase3,
                COUNT(*) FILTER (WHERE t.phase = 'PHASE4')                        AS phase4,
                COUNT(*) FILTER (WHERE (t.phase IS NULL OR t.phase = 'NA')
                                  AND t.study_type != 'OBSERVATIONAL')            AS no_phase,
                COUNT(*) FILTER (WHERE t.study_type = 'OBSERVATIONAL')            AS observational,
                COUNT(*)                                                           AS total
            FROM targets tg
            JOIN drug_targets dt ON dt.target_id = tg.id
            JOIN drugs d         ON d.id          = dt.drug_id
            JOIN trial_drugs td  ON td.drug_id    = d.id
            JOIN trials t        ON t.nct_id      = td.nct_id
            WHERE lower(tg.gene_symbol) = lower(:target)
            GROUP BY d.name
            ORDER BY total DESC
            LIMIT :limit
        """), {"target": target, "limit": limit}).mappings().all()

    else:
        # Single drug: show its trials broken down by phase
        rows = db.execute(text("""
            SELECT
                d.name                                                              AS drug,
                COUNT(*) FILTER (WHERE t.phase = 'PHASE1')                        AS phase1,
                COUNT(*) FILTER (WHERE t.phase IN ('PHASE2','PHASE2_3'))          AS phase2,
                COUNT(*) FILTER (WHERE t.phase = 'PHASE3' OR t.phase = 'PHASE2_3') AS phase3,
                COUNT(*) FILTER (WHERE t.phase = 'PHASE4')                        AS phase4,
                COUNT(*) FILTER (WHERE (t.phase IS NULL OR t.phase = 'NA')
                                  AND t.study_type != 'OBSERVATIONAL')            AS no_phase,
                COUNT(*) FILTER (WHERE t.study_type = 'OBSERVATIONAL')            AS observational,
                COUNT(*)                                                           AS total
            FROM drugs d
            JOIN trial_drugs td ON td.drug_id = d.id
            JOIN trials t       ON t.nct_id   = td.nct_id
            WHERE lower(d.name) = lower(:drug)
            GROUP BY d.name
            ORDER BY total DESC
            LIMIT :limit
        """), {"drug": drug, "limit": limit}).mappings().all()

    return [dict(r) for r in rows]
