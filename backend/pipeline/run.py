"""
Pipeline entry point.

Usage:
    # Full load for a specific query
    python -m pipeline.run --query "GLP1R"

    # Incremental sync (studies updated in last N days)
    python -m pipeline.run --since 2026-11-01

    # Both
    python -m pipeline.run --query "semaglutide" --since 2026-11-01
"""
from __future__ import annotations

import argparse
import logging
import os
import sys
from datetime import date, timedelta

from dotenv import load_dotenv
from sqlalchemy.orm import Session

load_dotenv()

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from db.models import get_engine, create_tables
from pipeline.fetch import fetch_all
from pipeline.load import bulk_load

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger(__name__)


def main() -> None:
    parser = argparse.ArgumentParser(description="Sync ClinicalTrials.gov → PostgreSQL")
    parser.add_argument("--query", help="Free-text query, e.g. 'GLP1R'")
    parser.add_argument(
        "--since",
        help="Only fetch studies updated on/after this date (YYYY-MM-DD). "
             "Defaults to yesterday for incremental mode.",
    )
    parser.add_argument(
        "--db-url",
        default=os.getenv("DATABASE_URL", "postgresql://localhost/trialbrowser"),
        help="SQLAlchemy database URL",
    )
    args = parser.parse_args()

    updated_since: date | None = None
    if args.since:
        updated_since = date.fromisoformat(args.since)

    engine = get_engine(args.db_url)
    create_tables(engine)
    logger.info("Tables ready. Starting fetch…")

    studies = fetch_all(query=args.query, updated_since=updated_since)

    with Session(engine) as session:
        total = bulk_load(session, studies, topic=args.query)

    logger.info("Pipeline complete. %d studies loaded.", total)


if __name__ == "__main__":
    main()
