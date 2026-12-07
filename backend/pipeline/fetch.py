"""
ClinicalTrials.gov API v2 client.
Docs: https://clinicaltrials.gov/data-api/api
"""
from __future__ import annotations

import time
import logging
from datetime import date
from typing import Generator

import httpx

logger = logging.getLogger(__name__)

BASE_URL = "https://clinicaltrials.gov/api/v2/studies"

# Fields we actually store – keeps response payload small
FIELDS = ",".join([
    "NCTId",
    "OrgStudyId",
    "SecondaryId",
    "BriefTitle",
    "Phase",
    "OverallStatus",
    "LeadSponsorName",
    "CollaboratorName",
    "InterventionName",
    "InterventionType",
    "Condition",
    "ConditionMeshTerm",
    "Keyword",
    "OverallOfficialName",
    "OverallOfficialRole",
    "PrimaryCompletionDate",
    "StudyFirstPostDate",
    "LastUpdatePostDate",
    "StartDate",
    "EnrollmentCount",
    "StudyType",
])


def _get(params: dict, retries: int = 3, backoff: float = 2.0) -> dict:
    """Single GET with retry + exponential backoff."""
    for attempt in range(retries):
        try:
            resp = httpx.get(BASE_URL, params=params, timeout=30)
            resp.raise_for_status()
            return resp.json()
        except (httpx.HTTPStatusError, httpx.RequestError) as exc:
            if attempt == retries - 1:
                raise
            wait = backoff ** attempt
            logger.warning("Request failed (%s), retrying in %.1fs…", exc, wait)
            time.sleep(wait)
    return {}  # unreachable


def fetch_all(
    query: str | None = None,
    updated_since: date | None = None,
    page_size: int = 1000,
) -> Generator[dict, None, None]:
    """
    Yield one study dict at a time, paginating automatically.

    Args:
        query:         Free-text query (e.g. 'GLP1R', 'semaglutide').
                       Maps to the `query.term` parameter.
        updated_since: Only return studies updated on/after this date.
                       Use for incremental syncs.
        page_size:     Records per request (max 1000).
    """
    params: dict = {
        "format": "json",
        "pageSize": page_size,
        "fields": FIELDS,
    }
    if query:
        params["query.term"] = query
    if updated_since:
        params["filter.advanced"] = f"AREA[LastUpdatePostDate]RANGE[{updated_since},{date.today()}]"

    page_token: str | None = None
    total_fetched = 0

    while True:
        if page_token:
            params["pageToken"] = page_token
        elif "pageToken" in params:
            del params["pageToken"]

        data = _get(params)
        studies = data.get("studies", [])

        for study in studies:
            yield _flatten(study)
            total_fetched += 1

        page_token = data.get("nextPageToken")
        logger.info("Fetched %d studies so far…", total_fetched)

        if not page_token:
            break


def _flatten(raw: dict) -> dict:
    """
    Collapse the nested API response into a flat dict
    that maps 1-to-1 with our DB schema.
    """
    proto = raw.get("protocolSection", {})
    id_mod = proto.get("identificationModule", {})
    status_mod = proto.get("statusModule", {})
    design_mod = proto.get("designModule", {})
    sponsor_mod = proto.get("sponsorCollaboratorsModule", {})
    interventions = proto.get("armsInterventionsModule", {}).get("interventions", [])
    conditions_mod = proto.get("conditionsModule", {})
    contacts_mod = proto.get("contactsLocationsModule", {})

    # Phase: API returns a list like ["PHASE3"] or ["PHASE2", "PHASE3"]
    phases = design_mod.get("phases", [])
    phase = phases[0] if len(phases) == 1 else ("PHASE2_3" if "PHASE2" in phases and "PHASE3" in phases else (phases[0] if phases else None))

    collaborators = [
        c.get("name") for c in sponsor_mod.get("collaborators", [])
    ]

    # Protocol / sponsor IDs
    org_study_id = id_mod.get("orgStudyIdInfo", {}).get("id")
    secondary_ids = [
        s.get("id") for s in id_mod.get("secondaryIdInfos", [])
        if s.get("id")
    ]

    # Principal investigators / overall officials
    officials = [
        {"name": o.get("name"), "role": o.get("role")}
        for o in contacts_mod.get("overallOfficials", [])
        if o.get("name")
    ]

    return {
        "nct_id": id_mod.get("nctId"),
        "title": id_mod.get("briefTitle"),
        "phase": phase,
        "status": status_mod.get("overallStatus"),
        "lead_sponsor": sponsor_mod.get("leadSponsor", {}).get("name"),
        "collaborators": collaborators,
        "interventions": [
            {"name": i.get("name"), "type": i.get("type")}
            for i in interventions
        ],
        "conditions": conditions_mod.get("conditions", []),
        "mesh_terms": conditions_mod.get("meshes", []),
        "keywords": conditions_mod.get("keywords", []),
        "org_study_id": org_study_id,
        "secondary_ids": secondary_ids,
        "investigators": officials,
        "primary_completion_date": status_mod.get("primaryCompletionDateStruct", {}).get("date"),
        "start_date": status_mod.get("startDateStruct", {}).get("date"),
        "first_posted_date": status_mod.get("studyFirstPostDateStruct", {}).get("date"),
        "last_updated_date": status_mod.get("lastUpdatePostDateStruct", {}).get("date"),
        "enrollment": design_mod.get("enrollmentInfo", {}).get("count"),
        "study_type": design_mod.get("studyType"),
    }
