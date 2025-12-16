"""Contact discovery - finding contacts via Apollo API"""

import asyncio
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

from melting.core.exceptions import ValidationException
from melting.core.infrastructure.logging import app_logger

# Discovery constants
CONTACTS_FRESHNESS_DAYS = 7
CONTACTS_SEARCH_TIMEOUT = 60


class ContactDiscovery:
    """Discovers contacts via Apollo people search API."""

    async def search_apollo_people(
        self,
        user_id: str,
        organization_ids: Optional[List[str]] = None,
        person_titles: Optional[List[str]] = None,
        person_locations: Optional[List[str]] = None,
        page: int = 1,
        per_page: int = 25
    ) -> Dict[str, Any]:
        """Search people in Apollo database (FREE - no credits)."""
        from melting.connectors.apollo_client import apollo_client

        if not user_id or not user_id.strip():
            raise ValidationException("User ID is required")

        results = await apollo_client.search_people(
            organization_ids=organization_ids,
            person_titles=person_titles,
            person_locations=person_locations,
            page=page,
            per_page=per_page
        )

        return results

    async def find_contacts_for_company(
        self,
        company_id: str,
        title_filter: Optional[str] = None,
        limit: int = 50
    ) -> Dict[str, Any]:
        """Find contacts at a company, discovering via Apollo if needed."""
        from melting.connectors.apollo_client import apollo_client
        from melting.core.dao.companies_dao import companies_dao
        from melting.core.dao.contacts_dao import contacts_dao
        from melting.core.repositories import company_repository, contact_repository

        company = await company_repository.get(company_id)

        # Check for fresh cached contacts
        cutoff = datetime.utcnow() - timedelta(days=CONTACTS_FRESHNESS_DAYS)
        existing = await contact_repository.search(
            company_id=company_id,
            name=title_filter,
            created_after=cutoff,
            limit=limit
        )

        if existing["contacts"]:
            return {
                "contacts": existing["contacts"],
                "count": len(existing["contacts"]),
                "source": "cache",
                "message": f"Found {len(existing['contacts'])} cached contacts"
            }

        # Check if search already in progress
        search_started = company.get("contacts_search_started_at")
        if search_started:
            elapsed = (datetime.utcnow() - search_started).total_seconds()
            if elapsed < CONTACTS_SEARCH_TIMEOUT:
                app_logger.info(f"Contact search in progress for {company_id}, waiting...")
                await asyncio.sleep(10)
                result = await contact_repository.search(
                    company_id=company_id,
                    name=title_filter,
                    limit=limit
                )
                return {
                    "contacts": result["contacts"],
                    "count": len(result["contacts"]),
                    "source": "in_progress",
                    "message": "Another search was in progress. Returning available contacts."
                }

        # Mark search started
        await companies_dao.update(company_id, {"contacts_search_started_at": datetime.utcnow()})

        try:
            # Search Apollo for people (FREE)
            apollo_org_id = company["apollo_organization_id"]
            all_people = []
            page = 1
            per_page = 100

            while True:
                result = await apollo_client.search_people(
                    organization_ids=[apollo_org_id],
                    page=page,
                    per_page=per_page
                )

                people = result.get("people") or []  # noqa: Apollo API response
                all_people.extend(people)

                pagination = result.get("pagination") or {}  # noqa: Apollo API response
                total_pages = pagination.get("total_pages") or 1  # noqa: Apollo API response

                if page >= total_pages or page >= 10:  # Max 10 pages = 1000 contacts
                    break

                page += 1

            if not all_people:
                return {
                    "contacts": [],
                    "count": 0,
                    "source": "apollo",
                    "message": "No contacts found at this company in Apollo."
                }

            # Bulk create contacts
            contacts_to_create = []
            for person in all_people:
                contacts_to_create.append({
                    "first_name": person.get("first_name") or "Unknown",  # noqa: Apollo API response
                    "last_name": person.get("last_name") or "Unknown",  # noqa: Apollo API response
                    "title": person.get("title"),  # noqa: Apollo API response
                    "company_id": company_id,
                    "linkedin_url": person.get("linkedin_url"),  # noqa: Apollo API response
                    "location": _format_apollo_location(person),
                    "source": "apollo",
                    "apollo_person_id": person.get("id"),  # noqa: Apollo API response
                    "source_metadata": {
                        "searched_at": datetime.utcnow().isoformat()
                    }
                })

            created_contacts = await contacts_dao.bulk_create_contacts(contacts_to_create)

            # Apply title filter in-memory if provided
            if title_filter:
                filter_lower = title_filter.lower()
                created_contacts = [
                    c for c in created_contacts
                    if c.get("title") and filter_lower in c["title"].lower()
                ]

            contacts_to_return = created_contacts[:limit]

            return {
                "contacts": contacts_to_return,
                "count": len(contacts_to_return),
                "source": "apollo",
                "total_discovered": len(all_people),
                "message": f"Discovered {len(all_people)} contacts from Apollo"
            }

        finally:
            await companies_dao.update(company_id, {"contacts_search_started_at": None})


def _format_apollo_location(person: Dict) -> Optional[str]:
    """Format location from Apollo person data."""
    parts = []
    if person.get("city"):  # noqa: Apollo API response
        parts.append(person["city"])
    if person.get("state"):  # noqa: Apollo API response
        parts.append(person["state"])
    if person.get("country"):  # noqa: Apollo API response
        parts.append(person["country"])
    return ", ".join(parts) if parts else None


# Singleton instance
contact_discovery = ContactDiscovery()


def get_contact_discovery() -> ContactDiscovery:
    """Get the contact discovery singleton"""
    return contact_discovery
