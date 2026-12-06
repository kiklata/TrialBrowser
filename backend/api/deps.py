"""
Shared database session dependency for FastAPI.
"""
from __future__ import annotations

import os
from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

load_dotenv()

engine = create_engine(os.getenv("DATABASE_URL"), pool_pre_ping=True)


def get_db():
    with Session(engine) as session:
        yield session
