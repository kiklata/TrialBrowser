"""
/api/readouts  — primary completion counts by year
Supports target= or drug= filter via new relational model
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


@router.get("/readouts")
def readouts(
    target:    str | None = Query(None, description="Gene symbol, e.g. 'GLP1R'"),
    drug:      str | None = Query(None, description="Drug name, e.g. 'semaglutide'"),
    phase:     str | None = Query(None),
    year_from: int = Query(2008, ge=2000),
    year_to:   int = Query(2032, le=2040),
    db: Session = Depends(get_db),
):
    if not target and not drug:
        return []

    phase_filter = _normalise_phase(phase)
    phase_clause = "AND t.phase = :phase" if phase_filter else ""

    if target:
        rows = db.execute(text(f"""
            SELECT
                EXTRACT(YEAR FROM t.primary_completion_date)::int AS year,
                count(DISTINCT t.nct_id) AS count
            FROM targets tg
            JOIN drug_targets dt ON dt.target_id = tg.id
            JOIN trial_drugs td  ON td.drug_id   = dt.drug_id
            JOIN trials t        ON t.nct_id     = td.nct_id
            WHERE lower(tg.gene_symbol) = lower(:target)
              AND t.primary_completion_date IS NOT NULL
              {phase_clause}
              AND EXTRACT(YEAR FROM t.primary_completion_date) BETWEEN :y_from AND :y_to
            GROUP BY year ORDER BY year
        """), {"target": target, "phase": phase_filter, "y_from": year_from, "y_to": year_to}).mappings().all()
    else:
        rows = db.execute(text(f"""
            SELECT
                EXTRACT(YEAR FROM t.primary_completion_date)::int AS year,
                count(DISTINCT t.nct_id) AS count
            FROM drugs d
            JOIN trial_drugs td ON td.drug_id = d.id
            JOIN trials t       ON t.nct_id   = td.nct_id
            WHERE lower(d.name) = lower(:drug)
              AND t.primary_completion_date IS NOT NULL
              {phase_clause}
              AND EXTRACT(YEAR FROM t.primary_completion_date) BETWEEN :y_from AND :y_to
            GROUP BY year ORDER BY year
        """), {"drug": drug, "phase": phase_filter, "y_from": year_from, "y_to": year_to}).mappings().all()

    return [dict(r) for r in rows]
