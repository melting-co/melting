"""
Company manager - hub for all per-company operations.

Consolidates:
- CRUD operations
- Job discovery (triggers scraping via scraper_client)
- Contact discovery (Apollo search)
- Company enrichment (Apollo enrichment)
- Research reports (Claude web search)
- News discovery (triggers crawling via scraper_client)

Note: Webhook handlers for scraper callbacks are in core/scraper_webhook_handler.py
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
    - Jobs at company (discovery triggers scraper microservice)
    - Contacts at company (discovery + enrichment via Apollo)
    - Company intel (enrichment from Apollo)
    - Research reports (via research_service)
    - News discovery (triggers scraper microservice)

    Note: Scraper webhook callbacks are handled by core/scraper_webhook_handler.py
    """

    # =========================================================================
    # CRUD OPERATIONS
    # =========================================================================

    async def get(self, company_id: str) -> Dict[str, Any]:
        from melting.core.dao.companies_dao import companies_dao

        if not company_id or not company_id.strip():
            raise ValidationException("Company ID is required")

        company = await companies_dao.get_by_id(company_id)
        if not company:
            raise ResourceNotFoundException("Company not found")

        return company.model_dump()

    async def get_by_domain(self, domain: str) -> Optional[Dict[str, Any]]:
        """
            domain: Company domain (e.g., 'stripe.com')
        """
        from melting.core.dao.companies_dao import companies_dao

        if not domain or not domain.strip():
            raise ValidationException("Domain is required")

        company = await companies_dao.get_by_domain(domain.strip().lower())
        if not company:
            return None

        return company.model_dump()

    async def get_contact(self, contact_id: str) -> Dict[str, Any]:
        """
        Get a single contact by ID.

        Args:
            contact_id: Contact UUID

        Returns:
            Contact dict

        Raises:
            ResourceNotFoundException: If contact not found
        """
        from melting.core.dao.contacts_dao import contacts_dao

        if not contact_id or not contact_id.strip():
            raise ValidationException("Contact ID is required")

        contact = await contacts_dao.get_by_id(contact_id)
        if not contact:
            raise ResourceNotFoundException("Contact not found")

        return contact

    async def get_job(self, job_id: str) -> Dict[str, Any]:
        """
        Get a single job by ID.

        Args:
            job_id: Job UUID

        Returns:
            Job dict

        Raises:
            ResourceNotFoundException: If job not found
        """
        from melting.core.dao.jobs_dao import jobs_dao

        if not job_id or not job_id.strip():
            raise ValidationException("Job ID is required")

        job = await jobs_dao.get_by_id(job_id)
        if not job:
            raise ResourceNotFoundException("Job not found")

        return job.model_dump()

    async def create(self, domain: str) -> Dict[str, Any]:
        """Get existing company by domain, or create with Apollo enrichment."""
        from melting.connectors.apollo_client import apollo_client
        from melting.core.dao.companies_dao import companies_dao

        if not domain or not domain.strip():
            raise ValidationException("Company domain is required")

        domain = domain.strip().lower()

        existing = await companies_dao.get_by_domain(domain)
        if existing:
            return existing.model_dump()

        try:
            apollo_data = await apollo_client.enrich_organization(domain=domain)
            organization = apollo_data.get("organization")
        except Exception as e:
            raise ValidationException(f"Could not find company for domain: {domain}", e)

        if not organization:
            raise ValidationException(f"Could not find company for domain: {domain}")

        data = self._map_apollo_to_company(domain, organization)
        company = await companies_dao.create(data)
        app_logger.info(f"Created company: {data['name']} (ID: {company.id})")

        return company.model_dump()

    def _map_apollo_to_company(self, domain: str, org: Dict[str, Any]) -> Dict[str, Any]:
        """Map Apollo organization data to company fields."""
        data: Dict[str, Any] = {
            "domain": domain,
            "name": org.get("name") or domain,
            "apollo_organization_id": org.get("id"),
            "enriched_at": datetime.now(timezone.utc),
        }

        if org.get("website_url"):
            data["website"] = org["website_url"]
        if org.get("industry"):
            data["industry"] = org["industry"]
        if org.get("short_description"):
            data["description"] = org["short_description"]
        if org.get("estimated_num_employees"):
            data["company_size"] = str(org["estimated_num_employees"])
        if org.get("logo_url"):
            data["logo_url"] = org["logo_url"]
        if org.get("estimated_annual_revenue"):
            data["revenue"] = org["estimated_annual_revenue"]
        if org.get("funding_stage"):
            data["funding_stage"] = org["funding_stage"]
        if org.get("total_funding"):
            data["funding_total"] = org["total_funding"]
        if org.get("phone"):
            data["phone"] = org["phone"]
        if org.get("technologies"):
            data["technologies"] = org["technologies"]

        location_parts = [org.get("city"), org.get("state"), org.get("country")]
        location_parts = [p for p in location_parts if p]
        if location_parts:
            data["location"] = ", ".join(location_parts)

        return data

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

        results = []
        local_domains = set()

        for c in companies:
            company_dict = c.model_dump()
            company_dict["source"] = "local"
            results.append(company_dict)
            if c.domain:
                local_domains.add(c.domain.lower())

        app_logger.info(f"Local search '{query}' found {len(results)} results")

        # When user presses Enter (include_apollo=true), also search Apollo
        if include_apollo:
            apollo_results = await self._search_apollo(query, limit)
            # Add Apollo results that aren't already in local results (by domain)
            for ar in apollo_results:
                domain = ar["domain"].lower()
                if domain not in local_domains:
                    results.append(ar)
                    local_domains.add(domain)
            app_logger.info(f"Combined search '{query}' found {len(results)} total results")

        return results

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
        freshness_days: Optional[int] = None,
        wait_for_completion: bool = False,
    ) -> Dict[str, Any]:
        """
        Find jobs at a company, triggering discovery if needed.

        Args:
            user_id: User UUID
            company_id: Company UUID
            role_filter: Optional title filter
            freshness_days: If provided, skip discovery if jobs were scraped
                within this many days. Use 1 for hunt feature.
            wait_for_completion: If True, block until scrape completes.
                Use True for hunt feature to ensure fresh data.

        Returns:
            {
                "jobs": Current jobs (new ones arrive via SSE),
                "count": Number of jobs,
                "discovery_status": "pending" | "completed" | "cached" | "no_domain",
                "message": Description
            }
        """
        from melting.core.dao.companies_dao import companies_dao
        from melting.core.dao.jobs_dao import jobs_dao

        company = await companies_dao.get_by_id(company_id)
        if not company:
            raise ResourceNotFoundException("Company not found")

        # Check freshness if requested - skip discovery if data is recent
        if freshness_days is not None and company.last_job_scrape_at:
            last_scrape = company.last_job_scrape_at
            if last_scrape.tzinfo is None:
                last_scrape = last_scrape.replace(tzinfo=timezone.utc)
            age = datetime.now(timezone.utc) - last_scrape
            if age < timedelta(days=freshness_days):
                app_logger.info(
                    f"Jobs for {company_id} are fresh (scraped {age.total_seconds() / 3600:.1f}h ago), skipping discovery"
                )
                jobs = await jobs_dao.get_active_by_company_with_tracking(company_id, user_id)
                if role_filter:
                    filter_lower = role_filter.lower()
                    jobs = [j for j in jobs if filter_lower in j["title"].lower()]
                return {
                    "jobs": jobs,
                    "count": len(jobs),
                    "discovery_status": "cached",
                    "message": f"Jobs scraped {age.total_seconds() / 3600:.1f} hours ago",
                }

        # If scrape already in progress, wait for it
        if company.is_scrape_in_progress(timeout_seconds=SCRAPE_IN_PROGRESS_TIMEOUT):
            return await self._wait_for_scrape(user_id, company_id, role_filter)

        # Trigger discovery (queues scrape to microservice)
        result = await self._discover_jobs(user_id, company_id, company.model_dump(), role_filter)

        # If wait_for_completion requested and scrape was queued, wait for it
        if wait_for_completion and result["discovery_status"] == "pending":
            return await self._wait_for_scrape(user_id, company_id, role_filter)

        return result

    async def _wait_for_scrape(
        self,
        user_id: Optional[str],
        company_id: str,
        role_filter: Optional[str] = None,
        max_wait: int = 120,
        poll_interval: int = 3,
    ) -> Dict[str, Any]:
        """
        Wait for in-progress scrape to complete and return jobs.

        Polls the database until job_scrape_status is no longer queued/processing,
        or until max_wait is reached.

        Args:
            user_id: User UUID for tracking info
            company_id: Company UUID
            role_filter: Optional title filter
            max_wait: Maximum seconds to wait (default: 120)
            poll_interval: Seconds between polls (default: 3)

        Returns:
            Jobs result dict with discovery_status indicating outcome
        """
        import time

        from melting.core.dao.companies_dao import companies_dao
        from melting.core.dao.jobs_dao import jobs_dao

        app_logger.info(f"Waiting for scrape to complete for {company_id}...")

        start = time.time()
        while time.time() - start < max_wait:
            company = await companies_dao.get_by_id(company_id)
            status = company.job_scrape_status

            # Scrape is done when status is no longer queued/processing
            if status not in ("queued", "processing"):
                app_logger.info(f"Scrape completed for {company_id} with status: {status}")
                break

            await asyncio.sleep(poll_interval)
        else:
            # Timeout reached
            app_logger.warning(f"Scrape timeout for {company_id} after {max_wait}s")

        # Fetch jobs after waiting
        jobs = await jobs_dao.get_active_by_company_with_tracking(company_id, user_id)

        if role_filter:
            filter_lower = role_filter.lower()
            jobs = [j for j in jobs if filter_lower in j["title"].lower()]

        return {
            "jobs": jobs,
            "count": len(jobs),
            "discovery_status": "completed",
            "message": f"Found {len(jobs)} jobs after scrape",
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
        freshness_days: Optional[int] = None,
    ) -> Dict[str, Any]:
        """
        Find contacts at a company by triggering Apollo discovery.

        Args:
            user_id: User UUID
            company_id: Company UUID
            title_filter: Optional title filter
            freshness_days: If provided, skip discovery if contacts were searched
                within this many days. Use 7 for hunt feature.

        Returns:
            {
                "contacts": List of contacts with tracking status,
                "count": Number of contacts,
                "discovery_status": "triggered" | "pending" | "cached",
                "message": Description
            }
        """
        from melting.core.dao.companies_dao import companies_dao
        from melting.core.dao.contacts_dao import contacts_dao

        company = await self.get(company_id)

        # Check freshness if requested - skip discovery if data is recent
        if freshness_days is not None:
            last_search = company.get("last_contacts_search_at")
            if last_search:
                if last_search.tzinfo is None:
                    last_search = last_search.replace(tzinfo=timezone.utc)
                age = datetime.now(timezone.utc) - last_search
                if age < timedelta(days=freshness_days):
                    app_logger.info(
                        f"Contacts for {company_id} are fresh (searched {age.days}d {age.seconds // 3600}h ago), skipping discovery"
                    )
                    contacts = await contacts_dao.get_by_company(company_id)
                    if title_filter:
                        filter_lower = title_filter.lower()
                        contacts = [
                            c for c in contacts
                            if c.get("title") and filter_lower in c["title"].lower()
                        ]
                    contacts_with_tracking = await self._with_user_contact_tracking(
                        user_id, contacts
                    )
                    return {
                        "contacts": contacts_with_tracking,
                        "count": len(contacts_with_tracking),
                        "discovery_status": "cached",
                        "message": f"Contacts searched {age.days} days ago",
                    }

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
                    "discovery_status": "pending",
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
                "discovery_status": "triggered",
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
        from melting.core.dao.companies_dao import companies_dao

        company = await companies_dao.get_by_id(company_id)
        if not company:
            raise ResourceNotFoundException("Company not found")

        # Use model method for freshness check
        if company.is_enrichment_stale(days=30):
            # Enrich from Apollo
            enrichment = await self._enrich_company(company_id, company.model_dump())
            if enrichment:
                return enrichment

        return company.model_dump()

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
                "discovery_status": "no_domain",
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
                "discovery_status": "pending",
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
                "discovery_status": "pending",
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
    # HUNT FEATURE: Contact Discovery Helpers
    # =========================================================================

    async def get_recruiters(self, company_id: str, limit: int = 50) -> List[Dict[str, Any]]:
        """Get recruiters and talent acquisition contacts at a company."""
        from melting.core.dao.contacts_dao import contacts_dao

        keywords = ["recruiter", "talent", "sourcer", "people ops", "hr", "human resources"]
        return await contacts_dao.search_by_title_keywords(company_id, keywords, limit)

    async def get_leadership(
        self,
        company_id: str,
        function: Optional[str] = None,
        limit: int = 50
    ) -> List[Dict[str, Any]]:
        """Get leadership contacts (VPs, Directors, Managers) at a company. Optional: filter by function area (e.g., "engineering")"""
        from melting.core.dao.contacts_dao import contacts_dao

        base_keywords = ["vp", "vice president", "director", "head of", "manager", "lead"]

        if function:
            # Combine leadership titles with function
            keywords = []
            for kw in base_keywords:
                keywords.append(f"{kw} {function}")
                keywords.append(f"{function} {kw}")
            # Also add just the function for titles like "Engineering Manager"
            keywords.append(function)
        else:
            keywords = base_keywords

        return await contacts_dao.search_by_title_keywords(company_id, keywords, limit)

    async def find_similar_roles(
        self,
        company_id: str,
        keywords: List[str],
        limit: int = 50
    ) -> List[Dict[str, Any]]:
        """Find contacts with similar roles based on keywords."""
        from melting.core.dao.contacts_dao import contacts_dao

        return await contacts_dao.search_by_title_keywords(company_id, keywords, limit)

    async def search_jobs_by_title(
        self,
        user_id: Optional[str],
        company_id: str,
        keywords: List[str],
        limit: int = 50
    ) -> Dict[str, Any]:
        """
        Search jobs at a company by title keywords.

        Used by hunt feature to filter jobs by user's function (e.g., engineering).

        Args:
            user_id: User UUID (for tracking status)
            company_id: Company UUID
            keywords: List of keywords to match in title (e.g., ["engineer", "developer", "software"])
            limit: Maximum number of jobs to return

        Returns:
            Dict with jobs list and count
        """
        from melting.core.dao.jobs_dao import jobs_dao

        jobs = await jobs_dao.search_by_title_keywords(company_id, keywords, user_id, limit)

        return {
            "jobs": jobs,
            "count": len(jobs),
        }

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

    async def generate_research_report(
        self, user_id: str, company_id: str
    ) -> Dict[str, Any]:
        """
        Generate a research report for a company using Claude web search.

        If a fresh report exists (< 7 days old), returns the cached report.
        Otherwise generates a new report.

        Uses atomic DB check to prevent concurrent generation for same company.

        Args:
            user_id: User ID for usage tracking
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
                user_id=user_id,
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

        await companies_dao.update_news_status(
            company_id, status="processing", requested_by_user_id=user_id
        )

        try:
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
