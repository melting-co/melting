"""
Mock Apollo API endpoints for testing.

Magic triggers for error scenarios:
- Query containing "__rate_limit__" → returns 429
- Query containing "__timeout__" → delays 60s
- Query containing "__error__" → returns 500
- Query containing "__not_found__" → returns empty results
"""
import asyncio
from fastapi import APIRouter, HTTPException, Request

from tests.fakeapi.fixtures.apollo_responses import (
    COMPANY_SEARCH_RESPONSE,
    ORGANIZATION_ENRICH_RESPONSE,
    PEOPLE_SEARCH_RESPONSE,
    PERSON_MATCH_RESPONSE,
)

router = APIRouter()


def check_magic_triggers(query: str):
    """Check for magic trigger strings and raise appropriate errors."""
    if "__rate_limit__" in query:
        raise HTTPException(status_code=429, detail="Rate limit exceeded")
    if "__error__" in query:
        raise HTTPException(status_code=500, detail="Internal server error")


async def check_timeout_trigger(query: str):
    """Check for timeout trigger and delay if present."""
    if "__timeout__" in query:
        await asyncio.sleep(60)


@router.post("/api/v1/mixed_companies/search")
async def search_companies(request: Request):
    """Mock company search endpoint."""
    body = await request.json()
    query = body["q_organization_name"]

    check_magic_triggers(query)
    await check_timeout_trigger(query)

    # Return empty results for "__not_found__"
    if "__not_found__" in query:
        return {"organizations": [], "pagination": {"total_entries": 0, "page": 1, "per_page": 10, "total_pages": 0}}

    return COMPANY_SEARCH_RESPONSE


@router.get("/api/v1/organizations/enrich")
async def enrich_organization(domain: str):
    """Mock organization enrichment endpoint."""
    check_magic_triggers(domain)
    await check_timeout_trigger(domain)

    if "__not_found__" in domain:
        return {"organization": None}

    return ORGANIZATION_ENRICH_RESPONSE


@router.post("/api/v1/mixed_people/search")
async def search_people_deprecated(request: Request):
    """Mock deprecated people search endpoint (redirects to api_search)."""
    return await search_people(request)


@router.post("/api/v1/mixed_people/api_search")
async def search_people(request: Request):
    """Mock people search endpoint."""
    body = await request.json()
    # Check person_titles field for triggers
    query = str(body["person_titles"]) if "person_titles" in body else ""

    check_magic_triggers(query)
    await check_timeout_trigger(query)

    if "__not_found__" in query:
        return {"people": [], "pagination": {"total_entries": 0, "page": 1, "per_page": 10, "total_pages": 0}}

    return PEOPLE_SEARCH_RESPONSE


@router.post("/api/v1/people/match")
async def match_person(request: Request):
    """Mock person enrichment endpoint."""
    body = await request.json()
    # Build query from available fields - at least one identifier is required
    parts = []
    if "email" in body:
        parts.append(body["email"])
    if "first_name" in body:
        parts.append(body["first_name"])
    if "last_name" in body:
        parts.append(body["last_name"])
    query = "".join(parts)

    check_magic_triggers(query)
    await check_timeout_trigger(query)

    if "__not_found__" in query:
        # Return empty person object (client expects dict, not None)
        return {"person": {}}

    return PERSON_MATCH_RESPONSE


@router.post("/api/v1/people/bulk_match")
async def bulk_match_people(request: Request):
    """Mock bulk person enrichment endpoint."""
    body = await request.json()
    people = body["people"]

    # Check first person for triggers
    if people:
        query = str(people[0])
        check_magic_triggers(query)
        await check_timeout_trigger(query)

    # Return matches for each person
    matches = []
    for _ in people:
        matches.append(PERSON_MATCH_RESPONSE["person"])

    return {"matches": matches}


@router.post("/api/v1/organizations/bulk_enrich")
async def bulk_enrich_organizations(request: Request):
    """Mock bulk organization enrichment endpoint."""
    body = await request.json()
    domains = body["domains"]

    # Check first domain for triggers
    if domains:
        check_magic_triggers(domains[0])
        await check_timeout_trigger(domains[0])

    # Return organizations for each domain
    organizations = []
    for _ in domains:
        organizations.append(ORGANIZATION_ENRICH_RESPONSE["organization"])

    return {"organizations": organizations}


@router.get("/api/v1/organizations/{organization_id}/job_postings")
async def get_job_postings(organization_id: str):
    """Mock job postings endpoint."""
    check_magic_triggers(organization_id)
    await check_timeout_trigger(organization_id)

    if "__not_found__" in organization_id:
        return {"job_postings": []}

    return {
        "job_postings": [
            {
                "id": "job123",
                "title": "Software Engineer",
                "location": "San Francisco, CA",
                "url": "https://acme.com/jobs/software-engineer",
            }
        ]
    }
