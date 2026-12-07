"""
Load flattened study dicts (from fetch.py) into PostgreSQL.
Upserts on nct_id so re-runs are safe.
"""
from __future__ import annotations

import logging
from datetime import date, datetime
from typing import Iterable

from sqlalchemy import text
from sqlalchemy.orm import Session

logger = logging.getLogger(__name__)


def _parse_date(val: str | None) -> date | None:
    if not val:
        return None
    for fmt in ("%Y-%m-%d", "%Y-%m"):
        try:
            return datetime.strptime(val, fmt).date()
        except ValueError:
            continue
    return None


def upsert_study(session: Session, study: dict) -> None:
    nct_id = study.get("nct_id")
    if not nct_id:
        return

    # 1. Upsert main trial row
    session.execute(text("""
        INSERT INTO trials
            (nct_id, title, phase, status, lead_sponsor, study_type,
             enrollment, primary_completion_date, start_date,
             first_posted_date, last_updated_date)
        VALUES
            (:nct_id, :title, :phase, :status, :lead_sponsor, :study_type,
             :enrollment, :primary_completion_date, :start_date,
             :first_posted_date, :last_updated_date)
        ON CONFLICT (nct_id) DO UPDATE SET
            title                   = EXCLUDED.title,
            phase                   = EXCLUDED.phase,
            status                  = EXCLUDED.status,
            lead_sponsor            = EXCLUDED.lead_sponsor,
            study_type              = EXCLUDED.study_type,
            enrollment              = EXCLUDED.enrollment,
            primary_completion_date = EXCLUDED.primary_completion_date,
            start_date              = EXCLUDED.start_date,
            first_posted_date       = EXCLUDED.first_posted_date,
            last_updated_date       = EXCLUDED.last_updated_date
    """), {
        "nct_id":                   nct_id,
        "title":                    study.get("title"),
        "phase":                    study.get("phase"),
        "status":                   study.get("status"),
        "lead_sponsor":             study.get("lead_sponsor"),
        "study_type":               study.get("study_type"),
        "enrollment":               study.get("enrollment"),
        "primary_completion_date":  _parse_date(study.get("primary_completion_date")),
        "start_date":               _parse_date(study.get("start_date")),
        "first_posted_date":        _parse_date(study.get("first_posted_date")),
        "last_updated_date":        _parse_date(study.get("last_updated_date")),
    })

    # 2. Replace child rows: delete first, then insert
    for table in ("interventions", "conditions", "keywords", "collaborators", "study_ids", "investigators"):
        session.execute(text(f"DELETE FROM {table} WHERE nct_id = :nct_id"), {"nct_id": nct_id})

    for iv in study.get("interventions", []):
        if iv.get("name"):
            session.execute(text("""
                INSERT INTO interventions (nct_id, name, type)
                VALUES (:nct_id, :name, :type)
                ON CONFLICT DO NOTHING
            """), {"nct_id": nct_id, "name": iv["name"], "type": iv.get("type")})

    for cond in study.get("conditions", []):
        if cond:
            session.execute(text("""
                INSERT INTO conditions (nct_id, condition)
                VALUES (:nct_id, :condition)
                ON CONFLICT DO NOTHING
            """), {"nct_id": nct_id, "condition": cond})

    for kw in study.get("keywords", []):
        if kw:
            session.execute(text("""
                INSERT INTO keywords (nct_id, keyword)
                VALUES (:nct_id, :keyword)
                ON CONFLICT DO NOTHING
            """), {"nct_id": nct_id, "keyword": kw})

    for collab in study.get("collaborators", []):
        if collab:
            session.execute(text("""
                INSERT INTO collaborators (nct_id, name)
                VALUES (:nct_id, :name)
                ON CONFLICT DO NOTHING
            """), {"nct_id": nct_id, "name": collab})

    # Sponsor protocol ID and secondary IDs
    org_id = study.get("org_study_id")
    if org_id:
        session.execute(text("""
            INSERT INTO study_ids (nct_id, id_type, value)
            VALUES (:nct_id, 'ORG', :value)
            ON CONFLICT DO NOTHING
        """), {"nct_id": nct_id, "value": org_id})

    for sec_id in study.get("secondary_ids", []):
        if sec_id:
            session.execute(text("""
                INSERT INTO study_ids (nct_id, id_type, value)
                VALUES (:nct_id, 'SECONDARY', :value)
                ON CONFLICT DO NOTHING
            """), {"nct_id": nct_id, "value": sec_id})

    # Principal investigators / overall officials
    for inv in study.get("investigators", []):
        if inv.get("name"):
            session.execute(text("""
                INSERT INTO investigators (nct_id, name, role)
                VALUES (:nct_id, :name, :role)
                ON CONFLICT DO NOTHING
            """), {"nct_id": nct_id, "name": inv["name"], "role": inv.get("role")})


def bulk_load(
    session: Session,
    studies: Iterable[dict],
    topic: str | None = None,
    commit_every: int = 500,
) -> int:
    count = 0
    for study in studies:
        upsert_study(session, study)
        if topic and study.get("nct_id"):
            session.execute(text("""
                INSERT INTO topics (nct_id, topic)
                VALUES (:nct_id, :topic)
                ON CONFLICT DO NOTHING
            """), {"nct_id": study["nct_id"], "topic": topic})
        count += 1
        if count % commit_every == 0:
            session.commit()
            logger.info("Committed %d studies", count)
    session.commit()
    logger.info("Done. Total: %d studies", count)
    return count
