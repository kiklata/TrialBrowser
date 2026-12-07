""""
/api/readouts   — primary completion counts by year, stacked by phase
/api/regions    — trial counts by country (uses trial_countries)
/api/status     — trial status breakdown (recruiting/completed/…)
/api/conditions — top indications for a target or drug
""""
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


# Shared join: trial set filtered by target, drug, or CGT modality
def _trial_set_sql(target: str | None, drug: str | None, cgt_modality: str | None = None, sponsor: str | None = None) -> tuple[str, dict]:
    if cgt_modality:
        return """
            FROM cgt_annotations ca
            JOIN trials t ON t.nct_id = ca.nct_id
            WHERE ca.modality = :cgt_modality
        """, {"cgt_modality": cgt_modality}
    if sponsor:
        return """
            FROM trials t
            WHERE t.lead_sponsor = :sponsor
        """, {"sponsor": sponsor}
    if target:
        return """
            FROM targets tg
            JOIN drug_targets dt ON dt.target_id = tg.id
            JOIN trial_drugs td  ON td.drug_id   = dt.drug_id
            JOIN trials t        ON t.nct_id     = td.nct_id
            WHERE lower(tg.gene_symbol) = lower(:target)
        """, {"target": target}
    return """
        FROM drugs d
        JOIN trial_drugs td ON td.drug_id = d.id
        JOIN trials t       ON t.nct_id   = td.nct_id
        WHERE lower(d.name) = lower(:drug)
    """, {"drug": drug}


@router.get("/readouts")
def readouts(
    target:       str | None = Query(None),
    drug:         str | None = Query(None),
    cgt_modality: str | None = Query(None),
    sponsor:      str | None = Query(None),
    phase:        str | None = Query(None),
    year_from:    int = Query(2008, ge=2000),
    year_to:      int = Query(2032, le=2040),
    db: Session = Depends(get_db),
):
    """Primary completions per year, broken down by phase."""
    if not target and not drug and not cgt_modality and not sponsor:
        return []

    phase_filter = _normalise_phase(phase)
    phase_clause = "AND t.phase = :phase" if phase_filter else ""
    base, params = _trial_set_sql(target, drug, cgt_modality, sponsor)
    params.update({"phase": phase_filter, "y_from": year_from, "y_to": year_to})

    rows = db.execute(text(f"""
        SELECT
            EXTRACT(YEAR FROM t.primary_completion_date)::int AS year,
            COUNT(DISTINCT t.nct_id) FILTER (WHERE t.phase = 'PHASE1')                              AS phase1,
            COUNT(DISTINCT t.nct_id) FILTER (WHERE t.phase IN ('PHASE2','PHASE2_3'))                AS phase2,
            COUNT(DISTINCT t.nct_id) FILTER (WHERE t.phase = 'PHASE3' OR t.phase = 'PHASE2_3')     AS phase3,
            COUNT(DISTINCT t.nct_id) FILTER (WHERE t.phase = 'PHASE4')                              AS phase4,
            COUNT(DISTINCT t.nct_id) FILTER (WHERE (t.phase IS NULL OR t.phase = 'NA')
                                  AND t.study_type != 'OBSERVATIONAL')                              AS no_phase,
            COUNT(DISTINCT t.nct_id) FILTER (WHERE t.study_type = 'OBSERVATIONAL')                  AS observational,
            COUNT(DISTINCT t.nct_id)                                                                AS count
        {base}
          AND t.primary_completion_date IS NOT NULL
          {phase_clause}
          AND EXTRACT(YEAR FROM t.primary_completion_date) BETWEEN :y_from AND :y_to
        GROUP BY year ORDER BY year
    """), params).mappings().all()
    return [dict(r) for r in rows]


@router.get("/regions")
def regions(
    target:       str | None = Query(None),
    drug:         str | None = Query(None),
    cgt_modality: str | None = Query(None),
    limit:        int = Query(15, ge=1, le=50),
    db: Session = Depends(get_db),
):
    """Trial counts by country."""
    if not target and not drug and not cgt_modality:
        return []
    base, params = _trial_set_sql(target, drug, cgt_modality)
    params["limit"] = limit

    rows = db.execute(text(f"""
        WITH trial_set AS (SELECT DISTINCT t.nct_id {base})
        SELECT tc.country, COUNT(*) AS count
        FROM trial_countries tc
        JOIN trial_set ts ON ts.nct_id = tc.nct_id
        GROUP BY tc.country
        ORDER BY count DESC
        LIMIT :limit
    """), params).mappings().all()
    return [dict(r) for r in rows]


@router.get("/status")
def trial_status(
    target: str | None = Query(None),
    drug:   str | None = Query(None),
    db: Session = Depends(get_db),
):
    """Trial status breakdown for a target or drug."""
    if not target and not drug:
        return []
    base, params = _trial_set_sql(target, drug)
    rows = db.execute(text(f"""
        SELECT coalesce(t.status, 'UNKNOWN') AS status,
               count(DISTINCT t.nct_id) AS trial_count
        {base}
        GROUP BY 1
        ORDER BY trial_count DESC
    """), params).mappings().all()
    return [dict(r) for r in rows]


@router.get("/conditions")
def conditions(
    target: str | None = Query(None),
    drug:   str | None = Query(None),
    limit:  int = Query(15, ge=1, le=50),
    db: Session = Depends(get_db),
):
    """Top indications for a target or drug."""
    if not target and not drug:
        return []
    base, params = _trial_set_sql(target, drug)
    params["limit"] = limit
    rows = db.execute(text(f"""
        WITH trial_set AS (SELECT DISTINCT t.nct_id {base})
        SELECT c.condition, COUNT(*) AS trial_count
        FROM conditions c
        JOIN trial_set ts ON ts.nct_id = c.nct_id
        GROUP BY c.condition
        ORDER BY trial_count DESC
        LIMIT :limit
    """), params).mappings().all()
    return [dict(r) for r in rows]


@router.get("/drug_classes")
def drug_classes(
    target: str | None = Query(None),
    db: Session = Depends(get_db),
):
    """Drug mechanism class breakdown for a target (trials per class)."""
    if not target:
        return []
    rows = db.execute(text("""
        SELECT
            coalesce(d.mechanism, 'Unknown') AS class,
            count(DISTINCT d.id)             AS drug_count,
            count(DISTINCT td.nct_id)        AS trial_count
        FROM targets tg
        JOIN drug_targets dt ON dt.target_id = tg.id
        JOIN drugs d         ON d.id = dt.drug_id
        JOIN trial_drugs td  ON td.drug_id = d.id
        WHERE lower(tg.gene_symbol) = lower(:target)
        GROUP BY 1
        ORDER BY trial_count DESC
        LIMIT 12
    """), {"target": target}).mappings().all()
    return [dict(r) for r in rows]


@router.get("/cgt/conditions")
def cgt_conditions(
    modality: str = Query(...),
    limit:    int = Query(15, ge=1, le=50),
    db: Session = Depends(get_db),
):
    """Top conditions/indications for a CGT modality."""
    rows = db.execute(text("""
        SELECT c.condition, COUNT(DISTINCT c.nct_id) AS trial_count
        FROM conditions c
        WHERE c.nct_id IN (
            SELECT DISTINCT nct_id FROM cgt_annotations WHERE modality = :modality
        )
        GROUP BY c.condition
        ORDER BY trial_count DESC
        LIMIT :limit
    """), {"modality": modality, "limit": limit}).mappings().all()
    return [dict(r) for r in rows]


@router.get("/cgt/sponsors")
def cgt_sponsors(
    modality: str = Query(...),
    limit:    int = Query(10, ge=1, le=30),
    db: Session = Depends(get_db),
):
    """Top sponsors for a CGT modality."""
    rows = db.execute(text("""
        SELECT t.lead_sponsor AS sponsor, COUNT(DISTINCT t.nct_id) AS trial_count
        FROM trials t
        WHERE t.nct_id IN (
            SELECT DISTINCT nct_id FROM cgt_annotations WHERE modality = :modality
        )
          AND t.lead_sponsor IS NOT NULL
        GROUP BY t.lead_sponsor
        ORDER BY trial_count DESC
        LIMIT :limit
    """), {"modality": modality, "limit": limit}).mappings().all()
    return [dict(r) for r in rows]


@router.get("/cgt/status")
def cgt_status(
    modality: str = Query(...),
    db: Session = Depends(get_db),
):
    """Trial status breakdown (recruiting/completed/terminated/…) for a CGT modality."""
    rows = db.execute(text("""
        SELECT
            coalesce(t.status, 'UNKNOWN') AS status,
            count(DISTINCT t.nct_id) AS trial_count
        FROM cgt_annotations ca
        JOIN trials t ON t.nct_id = ca.nct_id
        WHERE ca.modality = :modality
        GROUP BY 1
        ORDER BY trial_count DESC
    """), {"modality": modality}).mappings().all()
    return [dict(r) for r in rows]
