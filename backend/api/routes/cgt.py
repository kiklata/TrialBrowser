"""
/api/cgt/stats    — modality breakdown for CGT landing page
/api/cgt/targets  — target antigen breakdown within a modality
/api/cgt/trials   — paginated trial list filtered by modality/target
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy import text
from sqlalchemy.orm import Session

from api.deps import get_db

router = APIRouter()

SORT_COLS = {
    "completion": "primary_completion_date",
    "enrollment": "enrollment",
    "title":      "title",
    "status":     "status",
    "phase":      "phase",
    "nct_id":     "nct_id",
}


@router.get("/cgt/stats")
def cgt_stats(db: Session = Depends(get_db)):
    """Modality-level breakdown with category + cell_type for two-level landing page."""
    rows = db.execute(text("""
        SELECT
            category,
            cell_type,
            modality,
            sum(trial_count)      AS trial_count,
            sum(phase3_count)     AS phase3_count,
            sum(recruiting_count) AS recruiting_count,
            sum(phase1_count)     AS phase1_count,
            sum(phase2_count)     AS phase2_count,
            (
                SELECT target_antigen
                FROM mv_cgt m2
                WHERE m2.modality = mv_cgt.modality
                  AND m2.target_antigen IS NOT NULL
                ORDER BY m2.trial_count DESC
                LIMIT 1
            ) AS top_target
        FROM mv_cgt
        GROUP BY category, cell_type, modality
        ORDER BY
            CASE category
                WHEN 'Cell Therapy'    THEN 1
                WHEN 'Gene Therapy'    THEN 2
                WHEN 'RNA Therapy'     THEN 3
                WHEN 'Oncolytic Virus' THEN 4
                ELSE 5
            END,
            cell_type NULLS LAST,
            trial_count DESC
    """)).mappings().all()
    return [dict(r) for r in rows]


@router.get("/cgt/targets")
def cgt_targets(
    modality: str = Query(..., description="e.g. 'CAR-T'"),
    db: Session = Depends(get_db),
):
    """Target antigen breakdown within a modality."""
    rows = db.execute(text("""
        SELECT
            target_antigen,
            trial_count,
            phase3_count,
            recruiting_count,
            phase1_count,
            phase2_count
        FROM mv_cgt
        WHERE modality = :modality
          AND target_antigen IS NOT NULL
        ORDER BY trial_count DESC
        LIMIT 30
    """), {"modality": modality}).mappings().all()
    return [dict(r) for r in rows]


@router.get("/cgt/trials")
def cgt_trials(
    modality:  str | None = Query(None),
    target:    str | None = Query(None, description="Target antigen, e.g. CD19"),
    search:    str | None = Query(None),
    phase:     str | None = Query(None),
    status:    str | None = Query(None),
    sponsor:   str | None = Query(None),
    page:      int = Query(1,  ge=1),
    page_size: int = Query(20, ge=1, le=100),
    sort:      str = Query("completion"),
    sort_dir:  str = Query("desc"),
    db: Session = Depends(get_db),
):
    """Paginated trial list for a CGT modality / target antigen."""
    _col = SORT_COLS.get(sort, "primary_completion_date")
    _dir = "ASC" if sort_dir.lower() == "asc" else "DESC"

    filters = ["ca.nct_id IS NOT NULL"]
    params: dict = {"limit": page_size, "offset": (page - 1) * page_size}

    if modality:
        filters.append("ca.modality = :modality")
        params["modality"] = modality
    if target:
        filters.append("ca.target_antigen = :target")
        params["target"] = target
    if phase:
        p = phase.upper().strip()
        if not p.startswith("PHASE"):
            p = f"PHASE{p.replace('/', '_')}"
        filters.append("t.phase = :phase")
        params["phase"] = p
    if status:
        filters.append("t.status = :status")
        params["status"] = status.upper()
    if sponsor:
        filters.append("t.lead_sponsor ILIKE :sponsor")
        params["sponsor"] = f"%{sponsor}%"
    if search:
        filters.append("(t.title ILIKE :search OR t.nct_id ILIKE :search)")
        params["search"] = f"%{search}%"

    where = "WHERE " + " AND ".join(filters)

    count_sql = f"""
        SELECT count(DISTINCT t.nct_id)
        FROM cgt_annotations ca
        JOIN trials t ON t.nct_id = ca.nct_id
        {where}
    """
    total = db.execute(text(count_sql), params).scalar() or 0

    items_sql = f"""
        SELECT * FROM (
            SELECT DISTINCT ON (t.nct_id)
                t.nct_id, t.title, t.phase, t.status, t.lead_sponsor,
                t.primary_completion_date, t.enrollment,
                ca.modality, ca.target_antigen
            FROM cgt_annotations ca
            JOIN trials t ON t.nct_id = ca.nct_id
            {where}
            ORDER BY t.nct_id
        ) ranked
        ORDER BY {_col} {_dir} NULLS LAST
        LIMIT :limit OFFSET :offset
    """
    rows = db.execute(text(items_sql), params).mappings().all()

    # Fetch drugs for each trial
    nct_ids = [r["nct_id"] for r in rows]
    drugs_map: dict[str, list[str]] = {n: [] for n in nct_ids}
    if nct_ids:
        drug_rows = db.execute(text("""
            SELECT td.nct_id, d.name
            FROM trial_drugs td
            JOIN drugs d ON d.id = td.drug_id
            WHERE td.nct_id = ANY(:ids)
            ORDER BY td.nct_id, d.name
        """), {"ids": nct_ids}).fetchall()
        for nct_id, dname in drug_rows:
            drugs_map[nct_id].append(dname)

    items = []
    for r in rows:
        d = dict(r)
        d["drugs"] = drugs_map.get(r["nct_id"], [])
        items.append(d)

    return {"total": total, "page": page, "page_size": page_size, "items": items}
