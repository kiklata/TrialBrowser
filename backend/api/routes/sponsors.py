"""
/api/sponsors/search  — find sponsors by name, with their drug/target breakdown
/api/sponsors         — sponsor ranking within a target or drug
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy import text
from sqlalchemy.orm import Session

from api.deps import get_db

router = APIRouter()


@router.get("/sponsors/top")
def top_sponsors(
    limit: int = Query(5, ge=1, le=100),
    db: Session = Depends(get_db),
):
    """Top sponsors by trial count — for the Sponsors tab landing page."""
    rows = db.execute(text("""
        SELECT
            t.lead_sponsor                                     AS sponsor,
            count(DISTINCT t.nct_id)                          AS trial_count,
            count(DISTINCT t.nct_id) FILTER (WHERE t.phase = 'PHASE3')        AS phase3_count,
            count(DISTINCT t.nct_id) FILTER (WHERE t.status = 'RECRUITING')   AS recruiting_count,
            (SELECT count(DISTINCT d.id) FROM drugs d
             JOIN trial_drugs td ON td.drug_id = d.id
             WHERE td.nct_id IN (SELECT t2.nct_id FROM trials t2 WHERE t2.lead_sponsor = t.lead_sponsor)
            ) AS drug_count
        FROM trials t
        WHERE t.lead_sponsor IS NOT NULL
        GROUP BY t.lead_sponsor
        ORDER BY trial_count DESC
        LIMIT :limit
    """), {"limit": limit}).mappings().all()
    return [dict(r) for r in rows]


@router.get("/sponsors/search")
def search_sponsors(
    name:   str = Query(..., description="Partial sponsor name, e.g. 'Sanofi'"),
    limit:  int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    """Find sponsors by name. Returns trial counts + which drugs/targets they run."""
    pattern = f"%{name}%"
    rows = db.execute(text("""
        SELECT
            t.lead_sponsor                                                      AS sponsor,
            count(DISTINCT t.nct_id)                                           AS trial_count,
            count(DISTINCT t.nct_id) FILTER (WHERE t.phase = 'PHASE3')        AS phase3_count,
            count(DISTINCT t.nct_id) FILTER (WHERE t.status = 'RECRUITING')   AS recruiting_count,
            array_agg(DISTINCT d.name)  FILTER (WHERE d.name IS NOT NULL)     AS drugs,
            array_agg(DISTINCT tg.gene_symbol) FILTER (WHERE tg.gene_symbol IS NOT NULL) AS targets
        FROM trials t
        LEFT JOIN trial_drugs td  ON td.nct_id   = t.nct_id
        LEFT JOIN drugs d         ON d.id         = td.drug_id
        LEFT JOIN drug_targets dt ON dt.drug_id   = d.id
        LEFT JOIN targets tg      ON tg.id        = dt.target_id
        WHERE t.lead_sponsor ILIKE :pattern
        GROUP BY t.lead_sponsor
        ORDER BY trial_count DESC
        LIMIT :limit
    """), {"pattern": pattern, "limit": limit}).mappings().all()

    return [dict(r) for r in rows]


@router.get("/sponsors")
def sponsors(
    target: str | None = Query(None, description="Gene symbol, e.g. 'GLP1R'"),
    drug:   str | None = Query(None, description="Drug name, e.g. 'semaglutide'"),
    phase:  str | None = Query(None),
    limit:  int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    """Sponsor ranking within a target or drug context."""
    if not target and not drug:
        return []

    phase_filter: str | None = None
    if phase:
        p = phase.upper().strip()
        phase_filter = p if p.startswith("PHASE") else f"PHASE{p.replace('/', '_')}"
    phase_clause = "AND t.phase = :phase" if phase_filter else ""

    if target:
        rows = db.execute(text(f"""
            SELECT t.lead_sponsor AS sponsor, count(DISTINCT t.nct_id) AS trial_count
            FROM targets tg
            JOIN drug_targets dt ON dt.target_id = tg.id
            JOIN trial_drugs td  ON td.drug_id   = dt.drug_id
            JOIN trials t        ON t.nct_id     = td.nct_id
            WHERE lower(tg.gene_symbol) = lower(:target)
              AND t.lead_sponsor IS NOT NULL
              {phase_clause}
            GROUP BY t.lead_sponsor
            ORDER BY trial_count DESC
            LIMIT :limit
        """), {"target": target, "phase": phase_filter, "limit": limit}).mappings().all()
    else:
        rows = db.execute(text(f"""
            SELECT t.lead_sponsor AS sponsor, count(DISTINCT t.nct_id) AS trial_count
            FROM drugs d
            JOIN trial_drugs td ON td.drug_id = d.id
            JOIN trials t       ON t.nct_id   = td.nct_id
            WHERE lower(d.name) = lower(:drug)
              AND t.lead_sponsor IS NOT NULL
              {phase_clause}
            GROUP BY t.lead_sponsor
            ORDER BY trial_count DESC
            LIMIT :limit
        """), {"drug": drug, "phase": phase_filter, "limit": limit}).mappings().all()

    return [dict(r) for r in rows]
