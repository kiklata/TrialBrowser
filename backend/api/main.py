"""
FastAPI application entry point.
"""
from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from api.routes import landscape, sponsors, readouts, trials, targets, cgt
from api.routes.sponsor_detail import router as sponsor_detail_router

app = FastAPI(
    title="TrialBrowser API",
    description="Clinical trial landscape data powered by ClinicalTrials.gov",
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["GET"],
    allow_headers=["*"],
)

app.include_router(landscape.router,       prefix="/api")
app.include_router(sponsors.router,        prefix="/api")
app.include_router(readouts.router,        prefix="/api")
app.include_router(trials.router,          prefix="/api")
app.include_router(targets.router,         prefix="/api")
app.include_router(sponsor_detail_router,  prefix="/api")
app.include_router(cgt.router,             prefix="/api")


@app.get("/health")
def health():
    return {"status": "ok"}
