"""
Company manager - hub for all per-company operations.

Consolidates:
- CRUD operations
- Job discovery (job board scraping)
- Contact discovery (Apollo search)
- Company enrichment (Apollo enrichment)
"""

import asyncio
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from melting.core.exceptions import (
    ResourceNotFoundException,
    ValidationException,
)
from melting.core.infrastructure.logging import app_logger

# Constants
JOBS_FRESHNESS_DAYS = 7
CONTACTS_FRESHNESS_DAYS = 7
SCRAPE_IN_PROGRESS_TIMEOUT = 60
CONTACTS_SEARCH_TIMEOUT = 60


class CompanyManager:
    """
    Hub for all per-company operations.

    Responsibilities:
    - Company CRUD (create, read, update, search)
    - Jobs at company (with discovery/scraping)
    - Contacts at company (with Apollo discovery)
    - Company intel (enrichment from Apollo)
    """

    # =========================================================================
    # CRUD OPERATIONS
    # =========================================================================

    async def get(self, company_id: str) -> Dict[str, Any]:
        """
        Get company by ID.

        Args:
            company_id: Company UUID

        Returns:
            Company data dict

        Raises:
            ValidationException: If company_id is empty
            ResourceNotFoundException: If company not found
        """
        from melting.core.dao.companies_dao import companies_dao

        if not company_id or not company_id.strip():
            raise ValidationException("Company ID is required")

        company = await companies_dao.get_by_id(company_id)
        if not company:
            raise ResourceNotFoundException("Company not found")

        return company.model_dump()

    async def get_by_domain(self, domain: str) -> Optional[Dict[str, Any]]:
        """
        Get company by domain.

        Args:
            domain: Company domain (e.g., 'stripe.com')

        Returns:
            Company data dict or None if not found
        """
        from melting.core.dao.companies_dao import companies_dao

        if not domain or not domain.strip():
            raise ValidationException("Domain is required")

        company = await companies_dao.get_by_domain(domain.strip().lower())
        if not company:
            return None

        return company.model_dump()

    async def create(
        self,
        name: str,
        website: Optional[str] = None,
        career_page_url: Optional[str] = None,
        **kwargs: Any,
    ) -> Dict[str, Any]:
        """
        Create a new company with deduplication.

        Args:
            name: Company name
            website: Company website
            career_page_url: Career page URL
            **kwargs: Additional fields (domain, description, industry, etc.)

        Returns:
            Created company data

        Raises:
            ValidationException: If name is empty or company already exists
        """
        from melting.core.dao.companies_dao import companies_dao

        if not name or not name.strip():
            raise ValidationException("Company name is required")

        existing = await companies_dao.get_by_name(name)
        if existing:
            raise ValidationException(f"Company with name '{name}' already exists")

        data = {
            "name": name.strip(),
            "website": website,
            "career_page_url": career_page_url,
            **kwargs,
        }

        company = await companies_dao.create(data)
        app_logger.info(f"Created company: {name} (ID: {company.id})")

        return company.model_dump()

    async def update(self, company_id: str, data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Update a company.

        Args:
            company_id: Company UUID
            data: Fields to update

        Returns:
            Updated company data

        Raises:
            ValidationException: If company_id is empty
            ResourceNotFoundException: If company not found
        """
        from melting.core.dao.companies_dao import companies_dao

        if not company_id or not company_id.strip():
            raise ValidationException("Company ID is required")

        company = await companies_dao.update(company_id, data)
        if not company:
            raise ResourceNotFoundException("Company not found")

        return company.model_dump()

    async def search(
        self,
        query: str,
        limit: int = 20,
        include_apollo: bool = False,
    ) -> List[Dict[str, Any]]:
        """
        Search companies by name.

        Args:
            query: Search query
            limit: Maximum results
            include_apollo: If True, search Apollo when no local results

        Returns:
            List of companies with 'source' field ('local' or 'apollo')
        """
        from melting.core.dao.companies_dao import companies_dao

        if not query or not query.strip():
            raise ValidationException("Search query is required")

        query = query.strip()

        # Search local DB first
        companies = await companies_dao.search(query, limit=limit)

        if companies:
            results = []
            for c in companies:
                company_dict = c.model_dump()
                company_dict["source"] = "local"
                results.append(company_dict)
            app_logger.info(f"Local search '{query}' found {len(results)} results")
            return results

        # If requested and no local results, search Apollo
        if include_apollo:
            return await self._search_apollo(query, limit)

        return []

    # =========================================================================
    # JOBS
    # =========================================================================

    async def get_jobs(
        self,
        user_id: Optional[str],
        company_id: str,
        role_filter: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Get jobs from DB cache only.

        Use this for company page display. For triggering discovery,
        use find_jobs() instead.
        """
        from melting.core.dao.jobs_dao import jobs_dao

        jobs = await jobs_dao.get_active_by_company_with_tracking(company_id, user_id)

        if role_filter:
            filter_lower = role_filter.lower()
            jobs = [j for j in jobs if filter_lower in j["title"].lower()]

        return {
            "jobs": jobs,
            "count": len(jobs),
        }

    async def find_jobs(
        self,
        user_id: Optional[str],
        company_id: str,
        role_filter: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Find jobs at a company by triggering discovery.

        Queues a scrape request to the microservice. Results arrive via webhook.

        Args:
            user_id: User UUID (None for background tasks)
            company_id: Company UUID
            role_filter: Optional title filter

        Returns:
            {
                "jobs": Current jobs (new ones arrive via SSE),
                "count": Number of jobs,
                "source": "queued" | "in_progress" | "no_domain",
                "message": Description
            }
        """
        company = await self.get(company_id)

        # Check if scrape already in progress
        if self._is_scrape_in_progress(company):
            return await self._wait_for_scrape(user_id, company_id, role_filter)

        # Queue job discovery
        return await self._discover_jobs(user_id, company_id, company, role_filter)

    def _has_fresh_jobs(self, jobs: List[Dict[str, Any]]) -> bool:
        """Check if any job has been scraped within JOBS_FRESHNESS_DAYS."""
        for job in jobs:
            scraped_at = job.get("scraped_at")
            if scraped_at and not self._is_stale(scraped_at, days=JOBS_FRESHNESS_DAYS):
                return True
        return False

    def _is_scrape_in_progress(self, company: Dict[str, Any]) -> bool:
        """Check if a scrape is currently in progress for this company."""
        scrape_started = company.get("scrape_started_at")
        if not scrape_started:
            return False
        elapsed = (datetime.utcnow() - scrape_started).total_seconds()
        return elapsed < SCRAPE_IN_PROGRESS_TIMEOUT

    async def _wait_for_scrape(
        self,
        user_id: Optional[str],
        company_id: str,
        role_filter: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Wait for in-progress scrape and return current jobs."""
        from melting.core.dao.jobs_dao import jobs_dao

        app_logger.info(f"Scrape in progress for {company_id}, waiting...")
        await asyncio.sleep(5)

        jobs = await jobs_dao.get_active_by_company_with_tracking(company_id, user_id)

        if role_filter:
            filter_lower = role_filter.lower()
            jobs = [j for j in jobs if filter_lower in j["title"].lower()]

        return {
            "jobs": jobs,
            "count": len(jobs),
            "source": "in_progress",
            "message": "Scrape in progress, returning cached jobs",
        }

    # =========================================================================
    # CONTACTS
    # =========================================================================

    async def get_contacts(
        self,
        user_id: str,
        company_id: str,
        title_filter: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Get contacts from DB cache only.

        Use this for company page display. For triggering discovery,
        use find_contacts() instead.
        """
        from melting.core.dao.contacts_dao import contacts_dao

        contacts = await contacts_dao.get_by_company(company_id)

        if title_filter:
            filter_lower = title_filter.lower()
            contacts = [
                c for c in contacts
                if c.get("title") and filter_lower in c["title"].lower()
            ]

        contacts_with_tracking = await self._with_user_contact_tracking(user_id, contacts)

        return {
            "contacts": contacts_with_tracking,
            "count": len(contacts_with_tracking),
        }

    async def find_contacts(
        self,
        user_id: str,
        company_id: str,
        title_filter: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Find contacts at a company by triggering Apollo discovery.

        Args:
            user_id: User UUID
            company_id: Company UUID
            title_filter: Optional title filter

        Returns:
            {
                "contacts": List of contacts with tracking status,
                "count": Number of contacts,
                "source": "apollo" | "in_progress",
                "message": Description
            }
        """
        from melting.core.dao.companies_dao import companies_dao
        from melting.core.dao.contacts_dao import contacts_dao

        company = await self.get(company_id)

        # Check if search already in progress
        search_started = company.get("contacts_search_started_at")
        if search_started:
            elapsed = (datetime.utcnow() - search_started).total_seconds()
            if elapsed < CONTACTS_SEARCH_TIMEOUT:
                app_logger.info(
                    f"Contact search in progress for {company_id}, waiting..."
                )
                await asyncio.sleep(5)
                contacts = await contacts_dao.get_by_company(company_id)
                contacts_with_tracking = await self._with_user_contact_tracking(
                    user_id, contacts
                )
                return {
                    "contacts": contacts_with_tracking,
                    "count": len(contacts_with_tracking),
                    "source": "in_progress",
                    "message": "Another search was in progress",
                }

        # Mark search started with status
        await companies_dao.update(
            company_id, {
                "contacts_search_started_at": datetime.utcnow(),
                "contacts_search_status": "queued",
            }
        )

        try:
            # Discover contacts from Apollo
            discovery_result = await self._discover_contacts(company_id, company)

            # Get contacts with tracking status
            contacts = await contacts_dao.get_by_company(company_id)

            # Apply title filter if provided
            if title_filter:
                filter_lower = title_filter.lower()
                contacts = [
                    c
                    for c in contacts
                    if c.get("title") and filter_lower in c["title"].lower()
                ]

            contacts_with_tracking = await self._with_user_contact_tracking(
                user_id, contacts
            )

            # Mark search complete
            await companies_dao.update(
                company_id, {
                    "contacts_search_started_at": None,
                    "contacts_search_status": "complete",
                    "last_contacts_search_at": datetime.utcnow(),
                    "contacts_search_error": None,
                }
            )

            return {
                "contacts": contacts_with_tracking,
                "count": len(contacts_with_tracking),
                "source": "apollo",
                "total_discovered": discovery_result["total_discovered"],
                "message": discovery_result["message"],
            }

        except Exception as e:
            # Mark search failed
            await companies_dao.update(
                company_id, {
                    "contacts_search_started_at": None,
                    "contacts_search_status": "failed",
                    "contacts_search_error": str(e),
                }
            )
            raise

    # =========================================================================
    # INTEL (ENRICHMENT)
    # =========================================================================

    async def get_intel(self, user_id: Optional[str], company_id: str) -> Dict[str, Any]:
        """
        Get enriched company data.

        - Returns cached enrichment if fresh
        - Otherwise enriches from Apollo

        Args:
            user_id: User UUID (currently unused, kept for API consistency)
            company_id: Company UUID

        Returns:
            Enriched company data
        """

        company = await self.get(company_id)

        enriched_at = company.get("enriched_at")
        is_stale = self._is_stale(enriched_at, days=30)

        if not enriched_at or is_stale:
            # Enrich from Apollo
            enrichment = await self._enrich_company(company_id, company)
            if enrichment:
                company = enrichment

        return company

    # =========================================================================
    # PRIVATE: Job Discovery
    # =========================================================================

    async def _discover_jobs(
        self,
        user_id: Optional[str],
        company_id: str,
        company: Dict[str, Any],
        role_filter: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Queue job discovery with the scraper microservice.

        Sets scrape lock, queues the job, returns current jobs immediately.
        New jobs arrive via webhook → SSE to frontend.
        """
        from melting.connectors.scraper_client import scraper_client
        from melting.core.dao.api_usage_dao import api_usage_dao
        from melting.core.dao.companies_dao import companies_dao
        from melting.core.dao.jobs_dao import jobs_dao

        # Check if company has domain
        if not company.get("domain"):
            app_logger.warning(f"Cannot discover jobs for {company_id}: no domain")
            return {
                "jobs": [],
                "count": 0,
                "source": "no_domain",
                "message": "Company has no domain configured for job discovery",
            }

        # Check if job discovery already in progress
        if company.get("job_scrape_status") in ("queued", "processing"):
            app_logger.info(f"Job discovery already in progress for {company['name']} (ID: {company_id})")
            jobs = await jobs_dao.get_active_by_company_with_tracking(company_id, user_id)
            if role_filter:
                filter_lower = role_filter.lower()
                jobs = [j for j in jobs if filter_lower in j["title"].lower()]
            return {
                "jobs": jobs,
                "count": len(jobs),
                "source": "in_progress",
                "is_duplicate": True,
                "message": "Job discovery already in progress. Results will appear shortly.",
            }

        # Set scrape lock
        await companies_dao.update(company_id, {"scrape_started_at": datetime.utcnow()})

        try:
            # Queue with microservice
            app_logger.info(f"Queueing job discovery for {company['name']} (ID: {company_id})")
            queue_result = await scraper_client.queue_career_scrape(
                company_id=company_id,
                domain=company["domain"],
                company_name=company["name"],
                career_page_url=company.get("career_page_url"),
            )

            # Update company status
            await companies_dao.update(company_id, {
                "job_scrape_status": "queued",
                "scrape_job_id": queue_result["job_id"],
            })

            # Track usage
            if user_id:
                await api_usage_dao.record_usage({
                    "user_id": user_id,
                    "service_type": "career_scrape",
                    "operation_type": "queue",
                    "units_used": 1,
                    "resource_type": "company",
                    "resource_id": company_id,
                })

            # Return current jobs (new ones arrive via webhook)
            jobs = await jobs_dao.get_active_by_company_with_tracking(company_id, user_id)

            if role_filter:
                filter_lower = role_filter.lower()
                jobs = [j for j in jobs if filter_lower in j["title"].lower()]

            return {
                "jobs": jobs,
                "count": len(jobs),
                "source": "queued",
                "job_id": queue_result["job_id"],
                "message": "Queued for job discovery. Results will appear shortly.",
            }

        except Exception:
            # Clear lock on failure
            await companies_dao.update(company_id, {"scrape_started_at": None})
            raise

    # =========================================================================
    # PRIVATE: Contact Discovery
    # =========================================================================

    async def _discover_contacts(
        self, company_id: str, company: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Discover contacts at a company via Apollo."""
        from melting.connectors.apollo_client import apollo_client
        from melting.core.dao.contacts_dao import contacts_dao

        apollo_org_id = company.get("apollo_organization_id")
        if not apollo_org_id:
            # Try to get from enrichment first
            enriched = await self._enrich_company(company_id, company)
            apollo_org_id = enriched.get("apollo_organization_id") if enriched else None

        if not apollo_org_id:
            return {
                "contacts": [],
                "total_discovered": 0,
                "message": "No Apollo organization ID available for contact search",
            }

        # Search Apollo for people (FREE)
        all_people = []
        page = 1
        per_page = 100

        while True:
            result = await apollo_client.search_people(
                organization_ids=[apollo_org_id],
                page=page,
                per_page=per_page,
            )

            people = result.get("people") or []
            all_people.extend(people)

            pagination = result.get("pagination") or {}
            total_pages = pagination.get("total_pages") or 1

            if page >= total_pages or page >= 10:  # Max 10 pages = 1000 contacts
                break

            page += 1

        if not all_people:
            return {
                "contacts": [],
                "total_discovered": 0,
                "message": "No contacts found at this company in Apollo",
            }

        # Bulk create contacts
        contacts_to_create = []
        for person in all_people:
            # Apollo API response - fields may be missing
            first_name = person.get("first_name")  # noqa: Apollo API response
            last_name = person.get("last_name")  # noqa: Apollo API response
            contacts_to_create.append(
                {
                    "first_name": first_name if first_name else "Unknown",
                    "last_name": last_name if last_name else "Unknown",
                    "title": person.get("title"),  # noqa: Apollo API response
                    "company_id": company_id,
                    "linkedin_url": person.get("linkedin_url"),  # noqa: Apollo API response
                    "location": self._format_apollo_location(person),
                    "source": "apollo",
                    "apollo_person_id": person.get("id"),  # noqa: Apollo API response
                    "source_metadata": {"searched_at": datetime.utcnow().isoformat()},
                }
            )

        await contacts_dao.bulk_create_contacts(contacts_to_create)

        return {
            "total_discovered": len(all_people),
            "message": f"Discovered {len(all_people)} contacts from Apollo",
        }

    def _format_apollo_location(self, person: Dict[str, Any]) -> Optional[str]:
        """Format location from Apollo person data."""
        parts = []
        if person.get("city"):
            parts.append(person["city"])
        if person.get("state"):
            parts.append(person["state"])
        if person.get("country"):
            parts.append(person["country"])
        return ", ".join(parts) if parts else None

    async def search_contacts(
        self,
        user_id: str,
        company_id: str,
        criteria: List[Dict[str, Any]],
        limit: int = 10,
    ) -> List[Dict[str, Any]]:
        """
        Search contacts at a company with structured criteria.

        Args:
            user_id: User UUID
            company_id: Company UUID
            criteria: List of search criteria dicts with:
                - field: 'name', 'title', 'location', or 'email'
                - value: search string
                - exclude: bool (optional) for NOT conditions
            limit: Max results

        Returns:
            List of contacts matching criteria, ordered by relevance
        """
        from melting.core.dao.contacts_dao import contacts_dao

        return await contacts_dao.search_with_criteria(
            user_id=user_id,
            company_id=company_id,
            criteria=criteria,
            limit=limit,
        )

    # =========================================================================
    # PRIVATE: Company Enrichment
    # =========================================================================

    async def _enrich_company(
        self, company_id: str, company: Dict[str, Any]
    ) -> Optional[Dict[str, Any]]:
        """Enrich company with Apollo organization data."""
        from melting.connectors.apollo_client import apollo_client
        from melting.core.dao.companies_dao import companies_dao

        domain = company.get("domain")
        if not domain:
            return None

        try:
            apollo_data = await apollo_client.enrich_organization(domain=domain)
            organization = apollo_data.get("organization") or {}
        except Exception as e:
            app_logger.warning(f"Apollo enrichment failed for {company_id}: {e}")
            return None

        # Build update data
        update_data: Dict[str, Any] = {
            "apollo_organization_id": organization.get("id"),
            "enriched_at": datetime.now(),
        }

        # Update name if we only had domain as placeholder
        if organization.get("name") and company.get("name") == domain:
            update_data["name"] = organization["name"]

        # Basic fields
        if organization.get("website_url"):
            update_data["website"] = organization["website_url"]
        if organization.get("industry") and not company.get("industry"):
            update_data["industry"] = organization["industry"]
        if organization.get("short_description") and not company.get("description"):
            update_data["description"] = organization["short_description"]
        if organization.get("estimated_num_employees"):
            update_data["company_size"] = str(organization["estimated_num_employees"])
        if organization.get("logo_url"):
            update_data["logo_url"] = organization["logo_url"]

        # Location
        location_parts = []
        if organization.get("city"):
            location_parts.append(organization["city"])
        if organization.get("state"):
            location_parts.append(organization["state"])
        if organization.get("country"):
            location_parts.append(organization["country"])
        if location_parts and not company.get("location"):
            update_data["location"] = ", ".join(location_parts)

        # Apollo-specific fields
        if organization.get("estimated_annual_revenue"):
            update_data["revenue"] = organization["estimated_annual_revenue"]
        if organization.get("funding_stage"):
            update_data["funding_stage"] = organization["funding_stage"]
        if organization.get("total_funding"):
            update_data["funding_total"] = organization["total_funding"]
        if organization.get("phone"):
            update_data["phone"] = organization["phone"]
        if organization.get("technologies"):
            update_data["technologies"] = organization["technologies"]

        # Update company
        updated = await companies_dao.update(company_id, update_data)
        app_logger.info(
            f"Enriched company {updated.name} (ID: {company_id}) with Apollo data"
        )

        return updated.model_dump()

    async def _search_apollo(
        self, query: str, limit: int
    ) -> List[Dict[str, Any]]:
        """Search Apollo for companies."""
        from melting.connectors.apollo_client import apollo_client

        try:
            apollo_results = await apollo_client.search_organizations(query, limit=limit)

            results = []
            for org in apollo_results:
                results.append(
                    {
                        "apollo_id": org.get("apollo_id"),
                        "name": org.get("name"),
                        "domain": org.get("domain"),
                        "industry": org.get("industry"),
                        "employee_count": org.get("employee_count"),
                        "city": org.get("city"),
                        "state": org.get("state"),
                        "country": org.get("country"),
                        "logo_url": org.get("logo_url"),
                        "source": "apollo",
                    }
                )

            app_logger.info(
                f"Apollo search for '{query}' returned {len(results)} results"
            )
            return results

        except Exception as e:
            app_logger.warning(f"Apollo search failed for '{query}': {e}")
            return []

    # =========================================================================
    # PRIVATE: Helpers
    # =========================================================================

    def _is_stale(
        self, timestamp: Optional[datetime], days: int = 7
    ) -> bool:
        """Check if a timestamp is stale (older than N days)."""
        if not timestamp:
            return True
        if isinstance(timestamp, str):
            from dateutil import parser as date_parser

            timestamp = date_parser.parse(timestamp)
        return (datetime.now(timezone.utc).replace(tzinfo=None) - timestamp).days > days

    async def _with_user_contact_tracking(
        self, user_id: str, contacts: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """Add user tracking status to contacts."""
        from melting.core.dao.contacts_dao import contacts_dao

        contact_ids = [str(c["id"]) for c in contacts]
        if not contact_ids:
            return contacts

        # Get tracking for all contacts at once
        tracked_contacts = await contacts_dao.get_user_contacts(user_id)
        tracked_map = {str(t["contact_id"]): t for t in tracked_contacts}

        for contact in contacts:
            contact_id = str(contact["id"])
            tracking = tracked_map.get(contact_id)
            contact["is_tracked"] = tracking is not None
            contact["tracking_status"] = tracking["status"] if tracking else None
            # Compute name from first_name and last_name for frontend
            first = contact["first_name"] or ""
            last = contact["last_name"] or ""
            contact["name"] = f"{first} {last}".strip()

        return contacts

    # =========================================================================
    # CONTACT ENRICHMENT
    # =========================================================================

    MAX_ENRICH_BATCH = 10

    async def enrich_contact(
        self,
        contact_id: str,
        user_id: str,
        reveal_personal_emails: bool = False,
        reveal_phone_number: bool = False,
    ) -> Dict[str, Any]:
        """
        Enrich existing contact with Apollo data (uses 1 credit).

        Args:
            contact_id: Contact ID to enrich
            user_id: User ID (for credit tracking)
            reveal_personal_emails: Include personal email addresses
            reveal_phone_number: Include phone numbers

        Returns:
            Enriched contact data
        """
        from melting.connectors.apollo_client import apollo_client
        from melting.core.dao.companies_dao import companies_dao
        from melting.core.dao.contacts_dao import contacts_dao

        if not contact_id or not contact_id.strip():
            raise ValidationException("Contact ID is required")

        contact = await contacts_dao.get_by_id(contact_id)
        if not contact:
            raise ResourceNotFoundException("Contact not found")

        # Prepare identifiers for Apollo
        identifiers: Dict[str, Any] = {}
        if contact.get("email"):
            identifiers["email"] = contact["email"]
        if contact.get("first_name"):
            identifiers["first_name"] = contact["first_name"]
        if contact.get("last_name"):
            identifiers["last_name"] = contact["last_name"]

        # Get company domain if available
        if contact.get("company_id"):
            company = await companies_dao.get_by_id(contact["company_id"])
            if company and company.domain:
                identifiers["domain"] = company.domain

        # Enrich from Apollo (uses 1 credit)
        apollo_data = await apollo_client.enrich_person(
            user_id=user_id,
            reveal_personal_emails=reveal_personal_emails,
            reveal_phone_number=reveal_phone_number,
            **identifiers,
        )

        # Transform and update contact
        update_data: Dict[str, Any] = {}

        if apollo_data.get("email"):
            update_data["email"] = apollo_data["email"]

        if apollo_data.get("phone_numbers"):
            update_data["phone"] = apollo_data["phone_numbers"][0]

        if apollo_data.get("title"):
            update_data["title"] = apollo_data["title"]

        if apollo_data.get("linkedin_url"):
            update_data["linkedin_url"] = apollo_data["linkedin_url"]

        # Format location
        location = self._format_apollo_location(apollo_data)
        if location:
            update_data["location"] = location

        # Update source metadata
        source_metadata = contact.get("source_metadata") or {}
        source_metadata["apollo_person_id"] = apollo_data.get("id")
        update_data["source_metadata"] = source_metadata

        # Set enriched_at timestamp
        update_data["enriched_at"] = datetime.now()

        # Update contact
        updated = await contacts_dao.update_contact(contact_id, update_data)

        return updated

    async def enrich_contacts_batch(
        self,
        user_id: str,
        contact_ids: Optional[List[str]] = None,
        contact_names: Optional[List[str]] = None,
        company_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Enrich multiple contacts with email/phone from Apollo (1 credit per contact).

        Args:
            user_id: User UUID
            contact_ids: Optional list of contact IDs to enrich
            contact_names: Optional list of contact names to look up and enrich
            company_id: Optional company ID (recommended when using contact_names)

        Returns:
            Dict with enriched contacts, already_enriched, not_found, credits_used
        """
        from melting.connectors.apollo_client import apollo_client
        from melting.core.dao.companies_dao import companies_dao
        from melting.core.dao.contacts_dao import contacts_dao

        # Resolve contact_names to contact_ids if provided
        resolved_ids = list(contact_ids) if contact_ids else []

        if contact_names:
            for name in contact_names:
                results = await contacts_dao.search_contacts(
                    name=name,
                    company_id=company_id,
                    limit=1,
                )
                if results:
                    resolved_ids.append(results[0]["id"])
                else:
                    raise ValidationException(f"Contact not found: {name}")

        # Validate inputs
        if not resolved_ids:
            raise ValidationException(
                "Either contact_ids or contact_names must be provided"
            )

        if len(resolved_ids) > self.MAX_ENRICH_BATCH:
            raise ValidationException(
                f"Maximum {self.MAX_ENRICH_BATCH} contacts can be enriched at once"
            )

        # Load contacts and filter out already-enriched
        contacts_to_enrich = []
        already_enriched = []
        not_found = []

        for contact_id in resolved_ids:
            contact = await contacts_dao.get_by_id(contact_id)
            if not contact:
                not_found.append(contact_id)
            elif contact.get("enriched_at"):
                already_enriched.append(contact)
            else:
                contacts_to_enrich.append(contact)

        if not contacts_to_enrich:
            return {
                "status": "success",
                "enriched": [],
                "already_enriched": already_enriched,
                "not_found": not_found,
                "credits_used": 0,
                "message": "No contacts needed enrichment",
            }

        # Enrich each contact
        enriched = []

        for contact in contacts_to_enrich:
            # Get company domain for better match
            company_domain = None
            if contact.get("company_id"):
                company = await companies_dao.get_by_id(contact["company_id"])
                if company:
                    company_domain = company.domain

            # Enrich from Apollo (uses 1 credit)
            apollo_data = await apollo_client.enrich_person(
                user_id=user_id,
                person_id=contact.get("apollo_person_id"),
                first_name=contact["first_name"],
                last_name=contact["last_name"],
                domain=company_domain,
                reveal_personal_emails=True,
                reveal_phone_number=False,
            )

            # Update contact
            update_data: Dict[str, Any] = {"enriched_at": datetime.now()}

            if apollo_data.get("email"):
                update_data["email"] = apollo_data["email"]

            if apollo_data.get("phone_numbers"):
                update_data["phone"] = apollo_data["phone_numbers"][0]

            if apollo_data.get("linkedin_url") and not contact.get("linkedin_url"):
                update_data["linkedin_url"] = apollo_data["linkedin_url"]

            updated = await contacts_dao.update_contact(contact["id"], update_data)
            enriched.append(updated)

        return {
            "status": "success",
            "enriched": enriched,
            "already_enriched": already_enriched,
            "not_found": not_found,
            "credits_used": len(enriched),
            "message": f"Enriched {len(enriched)} contacts",
        }

    # =========================================================================
    # WEBHOOK HANDLERS (Called by scraper service callbacks)
    # =========================================================================

    async def process_career_scrape_result(
        self,
        company_id: str,
        jobs: Optional[List[Dict[str, Any]]],
        ats_type: Optional[str],
        career_page_url: Optional[str],
    ) -> None:
        """
        Called by webhook when career scrape completes successfully.

        Updates company with ats_type, career_page_url/job_board_url and upserts jobs.
        Also publishes SSE event to notify frontend.
        """
        from melting.api.routes.companies import publish_job_event
        from melting.core.dao.companies_dao import companies_dao
        from melting.core.dao.jobs_dao import jobs_dao

        company_update: Dict[str, Any] = {
            "job_scrape_status": "completed",
            "scrape_job_id": None,
            "scrape_started_at": None,  # Clear lock
            "last_job_scrape_at": datetime.now(timezone.utc),
        }
        if ats_type:
            company_update["ats_type"] = ats_type
            # When ATS is detected, career_page_url is the job board URL
            if career_page_url:
                company_update["job_board_url"] = career_page_url
        elif career_page_url:
            # Custom career page (no ATS) - store as career_page_url only
            company_update["career_page_url"] = career_page_url

        await companies_dao.update(company_id, company_update)

        if jobs:
            jobs_with_company = [
                {**job, "company_id": company_id, "scraper_source": ats_type or "company_site"}
                for job in jobs
            ]
            await jobs_dao.bulk_upsert(jobs_with_company)

            active_urls = [job["application_url"] for job in jobs if job.get("application_url")]
            if active_urls:
                await jobs_dao.deactivate_missing_jobs(company_id, active_urls)

        app_logger.info(f"Processed career scrape for company {company_id}: {len(jobs or [])} jobs")

        # Notify frontend via SSE
        await publish_job_event(company_id, {
            "status": "success",
            "job_count": len(jobs or []),
        })

    async def handle_career_scrape_failure(
        self,
        company_id: str,
        error: Optional[str],
    ) -> None:
        """
        Called by webhook when career scrape fails.

        Also publishes SSE event to notify frontend.
        """
        from melting.api.routes.companies import publish_job_event
        from melting.core.dao.companies_dao import companies_dao

        await companies_dao.update(company_id, {
            "job_scrape_status": "failed",
            "scrape_job_id": None,
            "scrape_started_at": None,  # Clear lock
            "job_scrape_error": error,
        })
        app_logger.warning(f"Career scrape failed for company {company_id}: {error}")

        # Notify frontend via SSE
        await publish_job_event(company_id, {
            "status": "failed",
            "error": error or "Scrape failed",
        })


    # =========================================================================
    # JOB ENRICHMENT (Job Detail Extraction)
    # =========================================================================

    async def enrich_job(
        self,
        job_id: str,
        user_id: str,
    ) -> Dict[str, Any]:
        """
        Trigger job detail enrichment.

        1. Checks if job exists and is enrichable
        2. Atomically starts enrichment (prevents duplicates)
        3. Queues scrape to microservice
        4. Returns job data with updated status

        Args:
            job_id: Job UUID
            user_id: User triggering enrichment

        Returns:
            Dict with job data and enrichment status:
            - If already completed: returns job with job_details
            - If started: returns job with enrichment_status='in_progress'
            - If already in progress: returns job with current status

        Raises:
            ResourceNotFoundException: If job not found
        """
        from melting.connectors.scraper_client import scraper_client
        from melting.core.dao.jobs_dao import jobs_dao

        # Get job
        job = await jobs_dao.get_by_id(job_id)
        if not job:
            raise ResourceNotFoundException("Job not found")

        job_dict = job.model_dump()

        # If already enriched, return immediately
        if job.enrichment_status == "completed" and job.job_details:
            app_logger.info(f"Job {job_id} already enriched, returning cached data")
            return {
                "job": job_dict,
                "enrichment_queued": False,
                "message": "Job already enriched",
            }

        # Try to atomically start enrichment (stores user_id for later LLM quota tracking)
        started = await jobs_dao.start_enrichment(job_id, user_id)

        if not started:
            # Enrichment already in progress (and not stale)
            app_logger.info(f"Job {job_id} enrichment already in progress")
            # Refresh job to get current status
            job = await jobs_dao.get_by_id(job_id)
            return {
                "job": job.model_dump() if job else job_dict,
                "enrichment_queued": False,
                "message": "Enrichment already in progress",
            }

        # Queue to scraper microservice
        # Note: user_id is stored in jobs table, not passed to scraper
        try:
            await scraper_client.queue_job_detail_scrape(
                job_id=job_id,
                application_url=job.application_url,
                scraper_source=job.scraper_source,
            )

            app_logger.info(f"Queued job detail scrape for job {job_id}")

            # Refresh job to get updated status
            job = await jobs_dao.get_by_id(job_id)

            return {
                "job": job.model_dump() if job else job_dict,
                "enrichment_queued": True,
                "message": "Enrichment queued. Subscribe to SSE for updates.",
            }

        except Exception as e:
            # Queue failed, mark enrichment as failed
            app_logger.error(f"Failed to queue job detail scrape for {job_id}: {e}")
            await jobs_dao.fail_enrichment(job_id, "Failed to queue scrape request")
            raise

    async def process_job_detail_result(
        self,
        job_id: str,
        raw_content: str,
        scraper_source: Optional[str] = None,
    ) -> None:
        """
        Called by webhook when job detail scrape completes successfully.

        For known ATS sources (ashby, greenhouse, lever, yc, dover), extracts
        structured data directly from the content. For playwright/custom pages,
        uses LLM extraction.

        Looks up user_id from jobs.enrichment_requested_by (stored when enrichment was queued).
        Increments user's jobs_enriched count.
        Publishes SSE event to notify frontend.

        Args:
            job_id: Job UUID
            raw_content: Raw job page content from scraper
            scraper_source: Source identifier (e.g., "ashby", "greenhouse", "playwright")
        """
        from melting.api.routes.companies import publish_job_enrich_event
        from melting.core.dao.jobs_dao import jobs_dao
        from melting.core.dao.users_dao import users_dao
        from melting.core.job_extractor import extract_job_details

        # Look up user_id from jobs table (stored when enrichment was queued)
        user_id = await jobs_dao.get_enrichment_requested_by(job_id)
        if not user_id:
            app_logger.error(f"No enrichment_requested_by found for job {job_id}")
            await jobs_dao.fail_enrichment(job_id, "No user_id found for enrichment request")
            await publish_job_enrich_event(job_id, {
                "status": "failed",
                "error": "No user_id found for enrichment request",
            })
            return

        try:
            # Extract structured data (via LLM for playwright, direct parsing for known ATS)
            app_logger.info(
                f"Calling extract_job_details for job {job_id}, "
                f"content length: {len(raw_content)}, source: {scraper_source}"
            )
            job_details = await extract_job_details(
                raw_content=raw_content,
                user_id=user_id,
                scraper_source=scraper_source,
            )
            app_logger.info(f"extract_job_details completed for job {job_id}")

            # Update job with extracted details
            updated_job = await jobs_dao.complete_enrichment(
                job_id=job_id,
                job_details=job_details
            )

            # Increment user's enrichment count
            await users_dao.increment_jobs_enriched(user_id)

            app_logger.info(f"Job detail extraction complete for job {job_id}")

            # Notify frontend via SSE
            await publish_job_enrich_event(job_id, {
                "status": "success",
                "job": updated_job.model_dump() if updated_job else None,
            })

        except Exception as e:
            # LLM extraction failed
            app_logger.error(f"Job detail extraction failed for job {job_id}: {e}")
            await jobs_dao.fail_enrichment(
                job_id=job_id,
                error="Failed to extract job details"
            )

            # Notify frontend via SSE
            await publish_job_enrich_event(job_id, {
                "status": "failed",
                "error": "Failed to extract job details",
            })
            raise

    async def handle_job_detail_failure(
        self,
        job_id: str,
        error: Optional[str],
    ) -> None:
        """
        Called by webhook when job detail scrape fails.

        Updates job enrichment_status to failed.
        Publishes SSE event to notify frontend.

        Args:
            job_id: Job UUID
            error: Error message from scraper
        """
        from melting.api.routes.companies import publish_job_enrich_event
        from melting.core.dao.jobs_dao import jobs_dao

        error_msg = error or "Scraper failed to fetch job content"

        await jobs_dao.fail_enrichment(
            job_id=job_id,
            error=error_msg
        )
        app_logger.warning(f"Job detail scrape failed for job {job_id}: {error}")

        # Notify frontend via SSE
        await publish_job_enrich_event(job_id, {
            "status": "failed",
            "error": error_msg,
        })

    # =========================================================================
    # COMPANY RESEARCH (Claude Web Search)
    # =========================================================================

    async def get_research_report(self, company_id: str) -> Dict[str, Any]:
        """
        Get existing research report for a company.

        Args:
            company_id: Company UUID

        Returns:
            {
                "report": {...} or None,
                "generated_at": datetime or None,
                "is_stale": bool  # True if older than 7 days
            }
        """
        from datetime import timedelta

        from melting.core.dao.companies_dao import companies_dao

        if not company_id or not company_id.strip():
            raise ValidationException("Company ID is required")

        company = await companies_dao.get_by_id(company_id)
        if not company:
            raise ResourceNotFoundException("Company not found")

        report = company.research_report
        generated_at = company.research_report_generated_at

        is_stale = False
        if generated_at:
            gen_at = generated_at
            if gen_at.tzinfo is None:
                gen_at = gen_at.replace(tzinfo=timezone.utc)
            age = datetime.now(timezone.utc) - gen_at
            is_stale = age > timedelta(days=7)

        return {
            "report": report,
            "generated_at": generated_at,
            "is_stale": is_stale,
        }

    async def generate_research_report(self, company_id: str) -> Dict[str, Any]:
        """
        Generate a research report for a company using Claude web search.

        If a fresh report exists (< 7 days old), returns the cached report.
        Otherwise generates a new report.

        Uses atomic DB check to prevent concurrent generation for same company.

        Args:
            company_id: Company UUID

        Returns:
            {
                "report": {...},
                "generated_at": datetime,
                "is_stale": False,
                "cached": bool  # True if returned from cache
            }

        Raises:
            ValidationException: If generation already in progress
        """
        from datetime import timedelta

        from melting.core.company.research_service import company_research_service
        from melting.core.dao.companies_dao import companies_dao

        if not company_id or not company_id.strip():
            raise ValidationException("Company ID is required")

        company = await companies_dao.get_by_id(company_id)
        if not company:
            raise ResourceNotFoundException("Company not found")

        # Check freshness - return cached if still fresh
        if company.research_report and company.research_report_generated_at:
            gen_at = company.research_report_generated_at
            if gen_at.tzinfo is None:
                gen_at = gen_at.replace(tzinfo=timezone.utc)
            age = datetime.now(timezone.utc) - gen_at
            if age <= timedelta(days=7):
                return {
                    "report": company.research_report,
                    "generated_at": company.research_report_generated_at,
                    "is_stale": False,
                    "cached": True,
                }

        # Atomically check and set status to 'generating' - prevents concurrent generation
        started = await companies_dao.set_research_status(company_id, "generating")
        if not started:
            raise ValidationException("Research generation already in progress")

        try:
            # Generate new report
            app_logger.info(f"Generating research report for company: {company.name}")

            report = await company_research_service.generate(
                company_name=company.name,
                company_domain=company.domain,
                company_website=company.website,
            )

            # Store in database (also sets status to 'completed')
            generated_at = datetime.now(timezone.utc)
            await companies_dao.update_research_report(
                company_id=company_id,
                research_report=report,
                research_report_generated_at=generated_at,
                status="completed",
            )

            app_logger.info(f"Generated research report for company {company.name}")
        except Exception:
            # Mark as failed so user can retry
            await companies_dao.set_research_status(company_id, "failed")
            raise

        return {
            "report": report,
            "generated_at": generated_at,
            "is_stale": False,
            "cached": False,
        }

    # =========================================================================
    # COMPANY NEWS (Blog/News Discovery)
    # =========================================================================

    async def get_news(self, company_id: str, limit: int = 10) -> Dict[str, Any]:
        """
        Get cached news articles for a company.

        Args:
            company_id: Company UUID
            limit: Maximum articles to return

        Returns:
            {
                "articles": [...],
                "count": int,
                "blog_url": str or None,
                "news_status": str or None,
                "news_error": str or None,
                "news_last_updated_at": str or None
            }
        """
        from melting.core.dao.companies_dao import companies_dao

        company = await self.get(company_id)
        articles = await companies_dao.get_news_articles(company_id, limit=limit)

        # Ensure each article has a summary (fall back to raw content if LLM summary failed)
        for article in articles:
            if not article.get("summary"):
                article["summary"] = article.get("summary_raw") or ""

        # Format timestamp for frontend
        last_updated = company.get("news_last_updated_at")
        if last_updated:
            last_updated = last_updated.isoformat() if hasattr(last_updated, 'isoformat') else str(last_updated)

        return {
            "articles": articles,
            "count": len(articles),
            "blog_url": company.get("blog_url"),
            "news_status": company.get("news_status"),
            "news_error": company.get("news_error"),
            "news_last_updated_at": last_updated,
        }

    async def queue_news_discovery(self, company_id: str) -> Dict[str, Any]:
        """
        Queue news/blog discovery for a company.

        Args:
            company_id: Company UUID

        Returns:
            {
                "status": "queued" | "in_progress" | "no_domain" | "cooldown",
                "job_id": str (if queued),
                "message": str
            }
        """
        from melting.connectors.scraper_client import scraper_client
        from melting.core.dao.companies_dao import companies_dao

        company = await self.get(company_id)

        # Check if company has domain
        if not company.get("domain"):
            return {
                "status": "no_domain",
                "message": "Company has no domain configured for news discovery",
            }

        # Check if news discovery already in progress
        if company.get("news_status") == "processing":
            return {
                "status": "in_progress",
                "message": "News discovery already in progress",
            }

        # Check freshness - don't re-discover if recently completed (24 hour cooldown)
        if company.get("news_last_updated_at"):
            last_updated = company["news_last_updated_at"]
            if last_updated.tzinfo is None:
                last_updated = last_updated.replace(tzinfo=timezone.utc)
            age = datetime.now(timezone.utc) - last_updated
            if age <= timedelta(hours=24):
                return {
                    "status": "cooldown",
                    "message": "News was recently discovered. Try again tomorrow.",
                }

        # Get current user for LLM billing when webhook processes results
        from melting.core.auth.user_context import get_current_user_id
        user_id = get_current_user_id()

        # Mark as processing and store requesting user_id
        await companies_dao.update_news_status(
            company_id, status="processing", requested_by_user_id=user_id
        )

        try:
            # Queue with scraper microservice
            app_logger.info(f"Queueing news discovery for {company['name']} (ID: {company_id})")
            queue_result = await scraper_client.queue_site_crawl(
                company_id=company_id,
                domain=company["domain"],
            )

            return {
                "status": "queued",
                "job_id": queue_result["job_id"],
                "is_duplicate": queue_result["is_duplicate"],
                "message": "News discovery queued. Results will arrive via SSE.",
            }

        except Exception as e:
            # Clear status on failure
            await companies_dao.update_news_status(
                company_id, status="failed", error=str(e)
            )
            raise

    async def process_news_crawl_result(
        self,
        company_id: str,
        blog_url: Optional[str],
        articles: List[Dict[str, Any]],
    ) -> None:
        """
        Called by webhook when news crawl completes successfully.

        Summarizes articles with LLM and stores in DB.
        Publishes SSE event to notify frontend.

        Args:
            company_id: Company UUID
            blog_url: Discovered blog URL
            articles: List of article dicts from scraper
        """
        from melting.core.dao.companies_dao import companies_dao

        # Get the user who initiated the request for LLM billing
        company = await self.get(company_id)
        requesting_user_id = company.get("news_requested_by_user_id")

        for article in articles:
            # Try LLM summary, fallback to raw content preview
            summary = await self._summarize_article(
                article["title"],
                article["content_preview"],
                user_id=requesting_user_id,
            )

            await companies_dao.upsert_news_article(
                company_id=company_id,
                url=article["url"],
                title=article["title"],
                summary=summary,
                summary_raw=article["content_preview"][:500] if article.get("content_preview") else None,
                published_date=article.get("published_date"),
            )

        # Update company status
        await companies_dao.update_news_status(
            company_id=company_id,
            status="completed",
            blog_url=blog_url,
        )

        app_logger.info(f"Processed news crawl for company {company_id}: {len(articles)} articles")

        # Publish SSE event
        from melting.api.routes.companies import publish_news_event
        await publish_news_event(company_id, {
            "status": "completed",
            "article_count": len(articles),
        })

    async def handle_news_crawl_failure(
        self,
        company_id: str,
        error: Optional[str],
    ) -> None:
        """
        Called by webhook when news crawl fails.

        Updates status and publishes SSE event.

        Args:
            company_id: Company UUID
            error: Error reason (e.g., 'no_blog_found', 'no_articles_found')
        """
        from melting.core.dao.companies_dao import companies_dao

        # Update company status
        await companies_dao.update_news_status(
            company_id=company_id,
            status="failed",
            error=error,
        )

        # Record failure for admin tracking
        company = await self.get(company_id)
        if company.get("domain"):
            await companies_dao.record_news_discovery_failure(
                company_id=company_id,
                domain=company["domain"],
                error_reason=error or "unknown",
            )

        app_logger.warning(f"News crawl failed for company {company_id}: {error}")

        # Publish SSE event
        from melting.api.routes.companies import publish_news_event
        await publish_news_event(company_id, {
            "status": "failed",
            "error": error or "News discovery failed",
        })

    async def _summarize_article(
        self, title: str, content: str, user_id: Optional[str]
    ) -> Optional[str]:
        """
        Generate 4-5 sentence summary using cheap LLM model.

        Returns None if summarization fails (caller should use summary_raw fallback).

        Args:
            title: Article title
            content: Article content preview
            user_id: User ID for LLM billing/quota tracking

        Returns:
            Summary string or None if summarization fails
        """
        from melting.core.llm.llm_manager import LLMMessage, get_llm_manager

        if not content or len(content.strip()) < 50:
            return None

        if not user_id:
            app_logger.warning(f"No user_id for article summarization, skipping LLM: {title}")
            return None

        try:
            llm_manager = get_llm_manager()
            response = await llm_manager.chat(
                user_id=user_id,
                messages=[
                    LLMMessage(
                        role="user",
                        content=f"""Summarize this article in 4-5 sentences for a job seeker researching this company:

Title: {title}
Content: {content[:2000]}""",
                    )
                ],
                model="gpt-4o-mini",
                context_label="NEWS_SUMMARY",
            )
            return response.message.content
        except Exception as e:
            app_logger.warning(f"LLM summarization failed for article '{title}': {e}")
            return None

    # =========================================================================
    # ADMIN: NEWS DISCOVERY FAILURES
    # =========================================================================

    async def get_news_discovery_failures(
        self,
        limit: int = 100,
        include_resolved: bool = False,
    ) -> Dict[str, Any]:
        """
        Get news discovery failures for admin review.

        Args:
            limit: Maximum number of failures to return
            include_resolved: If True, include resolved failures

        Returns:
            {
                "failures": [...],
                "total": int
            }
        """
        from melting.core.dao.companies_dao import companies_dao

        failures = await companies_dao.get_news_discovery_failures(
            limit=limit,
            include_resolved=include_resolved,
        )

        return {
            "failures": failures,
            "total": len(failures),
        }

    async def resolve_news_discovery_failure(
        self,
        company_id: str,
        blog_url_override: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Mark a news discovery failure as resolved.

        If blog_url_override is provided, sets it on the company and marks
        news_status as 'completed'.

        Args:
            company_id: Company UUID
            blog_url_override: Optional manual blog URL to set

        Returns:
            {"resolved": True, "blog_url_set": bool}
        """
        from melting.core.dao.companies_dao import companies_dao

        await companies_dao.resolve_news_discovery_failure(
            company_id=company_id,
            blog_url_override=blog_url_override,
        )

        app_logger.info(
            f"Resolved news discovery failure for company {company_id}"
            + (f" with blog_url={blog_url_override}" if blog_url_override else "")
        )

        return {
            "resolved": True,
            "blog_url_set": blog_url_override is not None,
        }

    async def retry_news_discovery(self, company_id: str) -> Dict[str, Any]:
        """
        Clear failure record and re-queue news discovery.

        Args:
            company_id: Company UUID

        Returns:
            Result from queue_news_discovery
        """
        from melting.core.dao.companies_dao import companies_dao

        # Delete the failure record so it can be retried
        await companies_dao.delete_news_discovery_failure(company_id)

        # Clear the company's failed status
        await companies_dao.update_news_status(
            company_id=company_id,
            status=None,  # Reset status
            error=None,
        )

        # Re-queue discovery
        return await self.queue_news_discovery(company_id)


# Singleton instance
company_manager = CompanyManager()


def get_company_manager() -> CompanyManager:
    """Get the company manager singleton."""
    return company_manager
