"""
/api/readouts  — primary completion counts by year, stacked by phase
/api/regions   — trial counts by country (uses trial_countries)
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy import text
from sqlalchemy.orm import Session

from api.deps import get_db

router = APIRouter()


def _normalise_phase(phase: str | None) -> str | None:
    if not phase:
        return None
    p = phase.upper().strip()
    return p if p.startswith("PHASE") else f"PHASE{p.replace('/', '_')}"


# Shared join: trial set filtered by target or drug
def _trial_set_sql(target: str | None, drug: str | None) -> str:
    if target:
        return """
            FROM targets tg
            JOIN drug_targets dt ON dt.target_id = tg.id
            JOIN trial_drugs td  ON td.drug_id   = dt.drug_id
            JOIN trials t        ON t.nct_id     = td.nct_id
            WHERE lower(tg.gene_symbol) = lower(:target)
        """
    return """
        FROM drugs d
        JOIN trial_drugs td ON td.drug_id = d.id
        JOIN trials t       ON t.nct_id   = td.nct_id
        WHERE lower(d.name) = lower(:drug)
    """


@router.get("/readouts")
def readouts(
    target:    str | None = Query(None, description="Gene symbol, e.g. 'GLP1R'"),
    drug:      str | None = Query(None, description="Drug name, e.g. 'semaglutide'"),
    phase:     str | None = Query(None),
    year_from: int = Query(2008, ge=2000),
    year_to:   int = Query(2032, le=2040),
    db: Session = Depends(get_db),
):
    """Primary completions per year, broken down by phase (for stacked bars)."""
    if not target and not drug:
        return []

    phase_filter = _normalise_phase(phase)
    phase_clause = "AND t.phase = :phase" if phase_filter else ""
    params = {"phase": phase_filter, "y_from": year_from, "y_to": year_to}
    base = _trial_set_sql(target, drug)
    params["target" if target else "drug"] = target or drug

    rows = db.execute(text(f"""
        SELECT
            EXTRACT(YEAR FROM t.primary_completion_date)::int AS year,
            COUNT(DISTINCT t.nct_id) FILTER (WHERE t.phase = 'PHASE1')                        AS phase1,
            COUNT(DISTINCT t.nct_id) FILTER (WHERE t.phase IN ('PHASE2','PHASE2_3'))         AS phase2,
            COUNT(DISTINCT t.nct_id) FILTER (WHERE t.phase = 'PHASE3' OR t.phase = 'PHASE2_3') AS phase3,
            COUNT(DISTINCT t.nct_id) FILTER (WHERE t.phase = 'PHASE4')                        AS phase4,
            COUNT(DISTINCT t.nct_id) FILTER (WHERE (t.phase IS NULL OR t.phase = 'NA')
                                  AND t.study_type != 'OBSERVATIONAL')                        AS no_phase,
            COUNT(DISTINCT t.nct_id) FILTER (WHERE t.study_type = 'OBSERVATIONAL')            AS observational,
            COUNT(DISTINCT t.nct_id)                                                          AS count
        {base}
          AND t.primary_completion_date IS NOT NULL
          {phase_clause}
          AND EXTRACT(YEAR FROM t.primary_completion_date) BETWEEN :y_from AND :y_to
        GROUP BY year ORDER BY year
    """), params).mappings().all()
    return [dict(r) for r in rows]


@router.get("/regions")
def regions(
    target:    str | None = Query(None),
    drug:      str | None = Query(None),
    limit:     int = Query(15, ge=1, le=50),
    db: Session = Depends(get_db),
):
    """Trial counts by country for a target or drug context."""
    if not target and not drug:
        return []
    base = _trial_set_sql(target, drug)
    params: dict = {"target" if target else "drug": target or drug, "limit": limit}

    rows = db.execute(text(f"""
        WITH trial_set AS (
            SELECT DISTINCT t.nct_id
            {base}
        )
        SELECT tc.country,
               COUNT(*) AS count
        FROM trial_countries tc
        JOIN trial_set ts ON ts.nct_id = tc.nct_id
        GROUP BY tc.country
        ORDER BY count DESC
        LIMIT :limit
    """), params).mappings().all()
    return [dict(r) for r in rows]
