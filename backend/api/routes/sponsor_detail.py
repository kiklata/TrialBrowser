"""
/api/sponsors/detail  — full sponsor profile: stats + top drugs + phase breakdown
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy import text
from sqlalchemy.orm import Session

from api.deps import get_db

router = APIRouter()


@router.get("/sponsors/detail")
def sponsor_detail(
    name: str = Query(..., description="Exact or partial sponsor name"),
    db: Session = Depends(get_db),
):
    pattern = f"%{name}%"

    # Summary stats per matching sponsor
    summary = db.execute(text("""
        SELECT
            t.lead_sponsor                                                        AS sponsor,
            count(DISTINCT tg.gene_symbol)                                        AS target_count,
            count(DISTINCT d.name)                                                AS drug_count,
            count(DISTINCT t.nct_id)                                              AS trial_count,
            count(DISTINCT t.nct_id) FILTER (WHERE t.phase = 'PHASE1')           AS phase1,
            count(DISTINCT t.nct_id) FILTER (WHERE t.phase IN ('PHASE2','PHASE2_3')) AS phase2,
            count(DISTINCT t.nct_id) FILTER (WHERE t.phase IN ('PHASE3','PHASE2_3')) AS phase3,
            count(DISTINCT t.nct_id) FILTER (WHERE t.phase = 'PHASE4')           AS phase4,
            count(DISTINCT t.nct_id) FILTER (WHERE t.study_type = 'OBSERVATIONAL') AS observational,
            count(DISTINCT t.nct_id) FILTER (WHERE (t.phase IS NULL OR t.phase = 'NA')
                AND t.study_type != 'OBSERVATIONAL')                             AS no_phase,
            count(DISTINCT t.nct_id) FILTER (WHERE t.status = 'RECRUITING')     AS recruiting,
            count(DISTINCT t.nct_id) FILTER (WHERE t.status = 'COMPLETED')      AS completed,
            coalesce(array_agg(DISTINCT tg.gene_symbol) FILTER (WHERE tg.gene_symbol IS NOT NULL), '{}') AS targets
        FROM trials t
        LEFT JOIN trial_drugs td  ON td.nct_id  = t.nct_id
        LEFT JOIN drugs d         ON d.id        = td.drug_id
        LEFT JOIN drug_targets dt ON dt.drug_id  = d.id
        LEFT JOIN targets tg      ON tg.id       = dt.target_id
        WHERE t.lead_sponsor ILIKE :pattern
        GROUP BY t.lead_sponsor
        ORDER BY trial_count DESC
        LIMIT 10
    """), {"pattern": pattern}).mappings().all()

    results = []
    for row in summary:
        sponsor_name = row["sponsor"]

        # Top 5 drugs for this sponsor
        top_drugs = db.execute(text("""
            SELECT d.name,
                   count(DISTINCT t.nct_id)                                        AS trial_count,
                   count(DISTINCT t.nct_id) FILTER (WHERE t.phase = 'PHASE3')     AS phase3_count,
                   coalesce(array_agg(DISTINCT tg.gene_symbol)
                       FILTER (WHERE tg.gene_symbol IS NOT NULL), '{}')          AS targets
            FROM trials t
            JOIN trial_drugs td  ON td.nct_id  = t.nct_id
            JOIN drugs d         ON d.id        = td.drug_id
            LEFT JOIN drug_targets dt ON dt.drug_id = d.id
            LEFT JOIN targets tg      ON tg.id = dt.target_id
            WHERE t.lead_sponsor = :sponsor
            GROUP BY d.name
            ORDER BY trial_count DESC
            LIMIT 5
        """), {"sponsor": sponsor_name}).mappings().all()

        # Phase breakdown (for bar chart)
        phases = db.execute(text("""
            SELECT
                coalesce(phase, 'No phase') AS phase,
                count(DISTINCT nct_id) AS count
            FROM trials
            WHERE lead_sponsor = :sponsor
            GROUP BY phase
            ORDER BY count DESC
        """), {"sponsor": sponsor_name}).mappings().all()

        results.append({
            **dict(row),
            "top_drugs": [dict(d) for d in top_drugs],
            "phase_breakdown": [dict(p) for p in phases],
        })

    return results
