"""
SQLAlchemy models for TrialBrowser.
"""
from __future__ import annotations

from datetime import date
from sqlalchemy import (
    Column, Date, ForeignKey, Integer, String, Text,
    UniqueConstraint, create_engine
)
from sqlalchemy.orm import DeclarativeBase, relationship, Session


class Base(DeclarativeBase):
    pass


class Trial(Base):
    __tablename__ = "trials"

    nct_id              = Column(String(20), primary_key=True)
    title               = Column(Text)
    phase               = Column(String(20))        # PHASE1 … PHASE4, PHASE2_3, NA
    status              = Column(String(40))        # RECRUITING, COMPLETED, etc.
    lead_sponsor        = Column(Text)
    study_type          = Column(String(40))        # INTERVENTIONAL, OBSERVATIONAL
    enrollment          = Column(Integer)
    primary_completion_date = Column(Date)
    start_date          = Column(Date)
    first_posted_date   = Column(Date)
    last_updated_date   = Column(Date)

    interventions   = relationship("Intervention",  back_populates="trial", cascade="all, delete-orphan")
    conditions      = relationship("Condition",     back_populates="trial", cascade="all, delete-orphan")
    keywords        = relationship("Keyword",       back_populates="trial", cascade="all, delete-orphan")
    collaborators   = relationship("Collaborator",  back_populates="trial", cascade="all, delete-orphan")


class Intervention(Base):
    __tablename__ = "interventions"
    __table_args__ = (UniqueConstraint("nct_id", "name"),)

    id      = Column(Integer, primary_key=True, autoincrement=True)
    nct_id  = Column(String(20), ForeignKey("trials.nct_id", ondelete="CASCADE"), nullable=False)
    name    = Column(Text, nullable=False)
    type    = Column(String(40))    # DRUG, BIOLOGICAL, DEVICE, …

    trial = relationship("Trial", back_populates="interventions")


class Condition(Base):
    __tablename__ = "conditions"
    __table_args__ = (UniqueConstraint("nct_id", "condition"),)

    id          = Column(Integer, primary_key=True, autoincrement=True)
    nct_id      = Column(String(20), ForeignKey("trials.nct_id", ondelete="CASCADE"), nullable=False)
    condition   = Column(Text, nullable=False)
    mesh_term   = Column(Text)

    trial = relationship("Trial", back_populates="conditions")


class Keyword(Base):
    __tablename__ = "keywords"
    __table_args__ = (UniqueConstraint("nct_id", "keyword"),)

    id      = Column(Integer, primary_key=True, autoincrement=True)
    nct_id  = Column(String(20), ForeignKey("trials.nct_id", ondelete="CASCADE"), nullable=False)
    keyword = Column(Text, nullable=False)

    trial = relationship("Trial", back_populates="keywords")


class Collaborator(Base):
    __tablename__ = "collaborators"
    __table_args__ = (UniqueConstraint("nct_id", "name"),)

    id      = Column(Integer, primary_key=True, autoincrement=True)
    nct_id  = Column(String(20), ForeignKey("trials.nct_id", ondelete="CASCADE"), nullable=False)
    name    = Column(Text, nullable=False)

    trial = relationship("Trial", back_populates="collaborators")


class StudyId(Base):
    """Sponsor protocol numbers and secondary IDs (e.g. FDRT-BC017, 2021-001234-56)."""
    __tablename__ = "study_ids"
    __table_args__ = (UniqueConstraint("nct_id", "value"),)

    id      = Column(Integer, primary_key=True, autoincrement=True)
    nct_id  = Column(String(20), ForeignKey("trials.nct_id", ondelete="CASCADE"), nullable=False)
    id_type = Column(String(40))   # ORG, SECONDARY, OTHER
    value   = Column(Text, nullable=False)


class Investigator(Base):
    """Principal investigators and overall officials (e.g. Xiaoli Yu)."""
    __tablename__ = "investigators"
    __table_args__ = (UniqueConstraint("nct_id", "name"),)

    id      = Column(Integer, primary_key=True, autoincrement=True)
    nct_id  = Column(String(20), ForeignKey("trials.nct_id", ondelete="CASCADE"), nullable=False)
    name    = Column(Text, nullable=False)
    role    = Column(String(60))


def get_engine(db_url: str):
    return create_engine(db_url, pool_pre_ping=True)


def create_tables(engine):
    Base.metadata.create_all(engine)
