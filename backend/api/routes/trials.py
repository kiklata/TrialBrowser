"""
/api/trials  — paginated trial list via proper relational model
Supports target= or drug= or sponsor= filter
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


@router.get("/trials")
def trials(
    target:    str | None = Query(None, description="Gene symbol, e.g. 'GLP1R'"),
    drug:      str | None = Query(None, description="Drug name, e.g. 'semaglutide'"),
    sponsor:   str | None = Query(None, description="Partial sponsor name"),
    phase:     str | None = Query(None),
    status:    str | None = Query(None),
    search:    str | None = Query(None, description="Full-text search in title"),
    sort:      str = Query("completion", description="nct_id | completion | enrollment | title | status | phase"),
    sort_dir:  str = Query("desc", description="asc | desc"),
    page:      int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    if not target and not drug and not sponsor and not search:
        return {"total": 0, "page": page, "page_size": page_size, "items": []}

    phase_filter = _normalise_phase(phase)
    params: dict = {"offset": (page - 1) * page_size, "page_size": page_size}
    extra_clauses = []

    # Base join — depends on what filter is provided
    if target:
        base_join = """
            FROM targets tg
            JOIN drug_targets dt ON dt.target_id = tg.id
            JOIN trial_drugs td  ON td.drug_id   = dt.drug_id
            JOIN trials t        ON t.nct_id     = td.nct_id
        """
        extra_clauses.append("lower(tg.gene_symbol) = lower(:target)")
        params["target"] = target
    elif drug:
        base_join = """
            FROM drugs d
            JOIN trial_drugs td ON td.drug_id = d.id
            JOIN trials t       ON t.nct_id   = td.nct_id
        """
        extra_clauses.append("lower(d.name) = lower(:drug)")
        params["drug"] = drug
    else:
        base_join = "FROM trials t"

    if phase_filter:
        extra_clauses.append("t.phase = :phase")
        params["phase"] = phase_filter
    if status:
        extra_clauses.append("upper(t.status) = upper(:status)")
        params["status"] = status
    if sponsor:
        extra_clauses.append("t.lead_sponsor ILIKE :sponsor")
        params["sponsor"] = f"%{sponsor}%"
    if search:
        # Multi-strategy search:
        # 1. FTS over trial_search (dual dictionary: english + simple for codes/names)
        # 2. Direct NCT ID match (partial, case-insensitive)
        # 3. ILIKE fallback on title and sponsor
        extra_clauses.append("""(
            t.nct_id IN (
                SELECT nct_id FROM trial_search
                WHERE vec @@ (
                    websearch_to_tsquery('english', :search)
                    || websearch_to_tsquery('simple', :search)
                )
            )
            OR t.nct_id ILIKE :search_ilike
            OR t.title ILIKE :search_ilike
            OR t.lead_sponsor ILIKE :search_ilike
        )""")
        params["search"] = search
        params["search_ilike"] = f"%{search}%"

    where = ("WHERE " + " AND ".join(extra_clauses)) if extra_clauses else ""

    # Build ORDER BY
    _sort_cols = {
        "completion": "primary_completion_date",
        "enrollment":  "enrollment",
        "title":       "title",
        "status":      "status",
        "phase":       "phase",
        "nct_id":      "nct_id",
    }
    _dir = "DESC" if sort_dir.lower() != "asc" else "ASC"
    _col = _sort_cols.get(sort, "primary_completion_date")

    total = db.execute(text(f"""
        SELECT count(DISTINCT t.nct_id) {base_join} {where}
    """), params).scalar()

    rows = db.execute(text(f"""
        SELECT * FROM (
            SELECT DISTINCT ON (t.nct_id)
                t.nct_id,
                t.title,
                t.phase,
                t.status,
                t.lead_sponsor,
                t.primary_completion_date,
                t.enrollment,
                (
                    SELECT array_agg(DISTINCT d2.name)
                    FROM trial_drugs td2
                    JOIN drugs d2 ON d2.id = td2.drug_id
                    WHERE td2.nct_id = t.nct_id
                ) AS drugs,
                (
                    SELECT array_agg(DISTINCT tg2.gene_symbol)
                    FROM trial_drugs td2
                    JOIN drug_targets dt2 ON dt2.drug_id = td2.drug_id
                    JOIN targets tg2 ON tg2.id = dt2.target_id
                    WHERE td2.nct_id = t.nct_id
                ) AS targets
            {base_join} {where}
            ORDER BY t.nct_id
        ) ranked
        ORDER BY {_col} {_dir} NULLS LAST
        LIMIT :page_size OFFSET :offset
    """), params).mappings().all()

    items = []
    for r in rows:
        d = dict(r)
        if d.get("primary_completion_date"):
            d["primary_completion_date"] = str(d["primary_completion_date"])
        d["drugs"]   = d.get("drugs")   or []
        d["targets"] = d.get("targets") or []
        items.append(d)

    return {"total": total, "page": page, "page_size": page_size, "items": items}
