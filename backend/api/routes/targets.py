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
        SELECT topic, full_name, family, drug_count, trial_count,
               phase3_count, recruiting_count, top_drug,
               aliases, subunit_count, member_genes
        FROM mv_targets
        ORDER BY trial_count DESC
    """)).mappings().all()
    return [dict(r) for r in rows]


@router.get("/drugs")
def list_drugs(db: Session = Depends(get_db)):
    rows = db.execute(text("""
        SELECT name, chembl_id, mechanism, targets,
               trial_count, phase3_count, recruiting_count, top_sponsor
        FROM mv_drugs
        ORDER BY trial_count DESC
    """)).mappings().all()
    return [dict(r) for r in rows]
