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
    SystemOperationException,
    ValidationException,
)
from melting.core.infrastructure.logging import app_logger

# Constants
JOBS_FRESHNESS_DAYS = 7
CONTACTS_FRESHNESS_DAYS = 7
SCRAPE_TIMEOUT_SECONDS = 15.0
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
        refresh: bool = False,
        role_filter: Optional[str] = None,
        limit: int = 50,
    ) -> Dict[str, Any]:
        """
        Get jobs at a company with user tracking status.

        - First checks DB for cached jobs
        - If refresh=True or stale: discovers from external sources
        - Returns jobs with user's tracking status

        Args:
            user_id: User UUID (None for background tasks without user context)
            company_id: Company UUID
            refresh: Force refresh from external sources
            role_filter: Optional title filter
            limit: Max jobs to return

        Returns:
            {
                "jobs": List of jobs with tracking status,
                "count": Number of jobs,
                "source": "cache" | "greenhouse" | "lever" | etc,
                "message": Description of what happened
            }
        """
        from melting.core.dao.companies_dao import companies_dao
        from melting.core.dao.jobs_dao import jobs_dao

        company = await self.get(company_id)

        # Single DB query - get all jobs for this company
        all_jobs = await jobs_dao.search(company_id=company_id, title=role_filter, limit=limit)

        # If not refreshing and no jobs exist at all, return empty (don't auto-discover)
        if not refresh and not all_jobs:
            return {
                "jobs": [],
                "count": 0,
                "source": "cache",
                "message": "No jobs found in database",
            }

        # Filter fresh jobs in Python (within cutoff)
        cutoff = datetime.now(timezone.utc) - timedelta(days=JOBS_FRESHNESS_DAYS)

        def is_fresh_job(j) -> bool:
            scraped_at = j.scraped_at
            if not scraped_at:
                return False
            if isinstance(scraped_at, str):
                scraped_at = datetime.fromisoformat(scraped_at.replace("Z", "+00:00"))
            if scraped_at.tzinfo is None:
                scraped_at = scraped_at.replace(tzinfo=timezone.utc)
            return scraped_at > cutoff

        fresh_jobs = [j for j in all_jobs if is_fresh_job(j)]

        # If we have fresh jobs and not forcing refresh, return all jobs
        if fresh_jobs and not refresh:
            jobs_with_tracking = await self._with_user_job_tracking(
                user_id, [j.model_dump() for j in all_jobs]
            )
            return {
                "jobs": jobs_with_tracking,
                "count": len(jobs_with_tracking),
                "source": "cache",
                "message": f"Found {len(jobs_with_tracking)} cached jobs",
            }

        # At this point: refresh=True OR jobs exist but are stale
        # Check if scrape already in progress
        scrape_started = company.get("scrape_started_at")
        if scrape_started:
            elapsed = (datetime.utcnow() - scrape_started).total_seconds()
            if elapsed < SCRAPE_IN_PROGRESS_TIMEOUT:
                app_logger.info(f"Scrape in progress for {company_id}, waiting...")
                await asyncio.sleep(5)
                # Return whatever we have
                jobs = await jobs_dao.get_active_by_company_with_tracking(
                    company_id, user_id
                )
                return {
                    "jobs": jobs[:limit],
                    "count": len(jobs),
                    "source": "in_progress",
                    "message": "Another scrape was in progress",
                }

        # Mark scrape started
        await companies_dao.update(company_id, {"scrape_started_at": datetime.utcnow()})

        try:
            # Discover jobs from external sources
            scrape_result = await self._discover_jobs(company_id, company)

            # Query DB for scraped jobs with tracking
            jobs = await jobs_dao.get_active_by_company_with_tracking(
                company_id, user_id
            )

            # Apply role filter if provided
            if role_filter:
                filter_lower = role_filter.lower()
                jobs = [j for j in jobs if filter_lower in j["title"].lower()]

            return {
                "jobs": jobs[:limit],
                "count": len(jobs),
                "source": scrape_result["source"],
                "scrape_info": scrape_result,
                "message": scrape_result["message"],
            }

        finally:
            await companies_dao.update(company_id, {"scrape_started_at": None})

    # =========================================================================
    # CONTACTS
    # =========================================================================

    async def get_contacts(
        self,
        user_id: str,
        company_id: str,
        refresh: bool = False,
        title_filter: Optional[str] = None,
        limit: int = 50,
    ) -> Dict[str, Any]:
        """
        Get contacts at a company with user tracking status.

        - First checks DB for cached contacts
        - If refresh=True or empty: discovers from Apollo
        - Returns contacts with user's tracking status

        Args:
            user_id: User UUID
            company_id: Company UUID
            refresh: Force refresh from Apollo
            title_filter: Optional title filter
            limit: Max contacts to return

        Returns:
            {
                "contacts": List of contacts with tracking status,
                "count": Number of contacts,
                "source": "cache" | "apollo",
                "message": Description
            }
        """
        from melting.core.dao.companies_dao import companies_dao
        from melting.core.dao.contacts_dao import contacts_dao

        company = await self.get(company_id)

        # Single DB query - get all contacts for this company
        all_contacts = await contacts_dao.get_by_company(company_id, limit=limit)

        # If not refreshing and no contacts exist at all, return empty (don't auto-discover)
        if not refresh and not all_contacts:
            return {
                "contacts": [],
                "count": 0,
                "source": "cache",
                "message": "No contacts found in database",
            }

        # Filter fresh contacts in Python (within cutoff)
        cutoff = datetime.now(timezone.utc) - timedelta(days=CONTACTS_FRESHNESS_DAYS)

        def is_fresh_contact(c: Dict[str, Any]) -> bool:
            created_at = c.get("created_at")
            if not created_at:
                return False
            if isinstance(created_at, str):
                created_at = datetime.fromisoformat(created_at.replace("Z", "+00:00"))
            if created_at.tzinfo is None:
                created_at = created_at.replace(tzinfo=timezone.utc)
            return created_at > cutoff

        fresh_contacts = [c for c in all_contacts if is_fresh_contact(c)]

        # If we have fresh contacts and not forcing refresh, return all contacts
        if fresh_contacts and not refresh:
            contacts_with_tracking = await self._with_user_contact_tracking(
                user_id, all_contacts
            )
            return {
                "contacts": contacts_with_tracking,
                "count": len(contacts_with_tracking),
                "source": "cache",
                "message": f"Found {len(contacts_with_tracking)} cached contacts",
            }

        # At this point: refresh=True OR contacts exist but are stale
        # Check if search already in progress
        search_started = company.get("contacts_search_started_at")
        if search_started:
            elapsed = (datetime.utcnow() - search_started).total_seconds()
            if elapsed < CONTACTS_SEARCH_TIMEOUT:
                app_logger.info(
                    f"Contact search in progress for {company_id}, waiting..."
                )
                await asyncio.sleep(5)
                contacts = await contacts_dao.get_by_company(company_id, limit=limit)
                contacts_with_tracking = await self._with_user_contact_tracking(
                    user_id, contacts
                )
                return {
                    "contacts": contacts_with_tracking,
                    "count": len(contacts_with_tracking),
                    "source": "in_progress",
                    "message": "Another search was in progress",
                }

        # Mark search started
        await companies_dao.update(
            company_id, {"contacts_search_started_at": datetime.utcnow()}
        )

        try:
            # Discover contacts from Apollo
            discovery_result = await self._discover_contacts(company_id, company)

            # Get contacts with tracking status
            contacts = await contacts_dao.get_by_company(company_id, limit=limit)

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

            return {
                "contacts": contacts_with_tracking,
                "count": len(contacts_with_tracking),
                "source": "apollo",
                "total_discovered": discovery_result["total_discovered"],
                "message": discovery_result["message"],
            }

        finally:
            await companies_dao.update(
                company_id, {"contacts_search_started_at": None}
            )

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
        self, company_id: str, company: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Discover jobs from external sources.

        Tries job board APIs first (Greenhouse, Lever, Ashby),
        falls back to queuing for career page scraping.
        """
        # Get job board URLs (may need discovery)
        job_board_urls = company.get("job_board_urls") or {}
        if not any(job_board_urls.values()):
            job_board_urls = await self._discover_job_board_urls(company_id, company)

        # Try each job board platform
        for platform in ["greenhouse", "lever", "ashby"]:
            url = job_board_urls.get(platform)
            if url:
                try:
                    async with asyncio.timeout(SCRAPE_TIMEOUT_SECONDS):
                        result = await self._scrape_job_board(company_id, platform, url)
                        return {**result, "source": platform}
                except asyncio.TimeoutError:
                    app_logger.warning(
                        f"Scrape timeout for company {company_id} ({platform})"
                    )
                    return await self._queue_career_scrape_internal(
                        company_id, company, "Scrape timed out"
                    )
                except SystemOperationException as e:
                    app_logger.warning(
                        f"ATS scrape failed for {company['name']} ({platform}): {e}"
                    )
                    return await self._queue_career_scrape_internal(
                        company_id, company, "ATS scrape failed"
                    )

        # No standard job boards found - queue for career page scraping
        app_logger.info(
            f"No standard job boards for {company['name']} (ID: {company_id}). "
            f"Queuing for career page scraping."
        )
        return await self._queue_career_scrape_internal(
            company_id, company, "No standard job boards found"
        )

    async def _queue_career_scrape_internal(
        self, company_id: str, company: Dict[str, Any], reason: str
    ) -> Dict[str, Any]:
        """
        Queue a career scrape job with the scraper microservice.

        Used internally by _discover_jobs when ATS APIs fail or aren't available.
        """
        from melting.connectors.scraper_client import scraper_client
        from melting.core.auth.user_context import get_current_user_id
        from melting.core.dao.api_usage_dao import api_usage_dao
        from melting.core.dao.companies_dao import companies_dao

        # Check if company has a domain (required for scraping)
        if not company.get("domain"):
            app_logger.warning(
                f"Cannot queue scrape for company {company_id}: no domain"
            )
            return {
                "source": "no_domain",
                "message": "Company has no domain configured for career scraping.",
            }

        queue_result = await scraper_client.queue_career_scrape(
            company_id=company_id,
            domain=company["domain"],
            company_name=company["name"],
            career_page_url=company.get("career_page_url"),
        )

        await companies_dao.update(company_id, {
            "job_scrape_status": "queued",
            "scrape_job_id": queue_result["job_id"],
        })

        # Track usage (only for new scrapes, not duplicates)
        user_id = get_current_user_id()
        if user_id and not queue_result["is_duplicate"]:
            await api_usage_dao.record_usage({
                "user_id": user_id,
                "service_type": "career_scrape",
                "operation_type": "queue",
                "units_used": 1,
                "resource_type": "company",
                "resource_id": company_id,
            })

        return {
            "source": "queued_for_career_scrape",
            "job_id": queue_result["job_id"],
            "is_duplicate": queue_result["is_duplicate"],
            "message": f"{reason}. Queued for career page scraping.",
        }

    async def _discover_job_board_urls(
        self, company_id: str, company: Dict[str, Any]
    ) -> Dict[str, str]:
        """Discover job board URLs using pattern matching."""
        from melting.core.company.job_board_discovery import discover_job_boards
        from melting.core.dao.companies_dao import companies_dao

        app_logger.info(f"Discovering job board URLs for company {company_id}")
        discovery_result = await discover_job_boards(
            company_name=company["name"],
            company_id=company_id,
        )
        urls = discovery_result["urls"]
        job_board_urls = {
            "greenhouse": urls.get("greenhouse_url"),
            "lever": urls.get("lever_url"),
            "ashby": urls.get("ashby_url"),
        }

        # Persist discovered URLs
        await companies_dao.update(company_id, {"job_board_urls": job_board_urls})

        return job_board_urls

    async def _scrape_job_board(
        self, company_id: str, platform: str, platform_url: str
    ) -> Dict[str, Any]:
        """Scrape jobs from a job board platform and persist to database."""
        from melting.connectors.ashby_client import ashby_client
        from melting.connectors.greenhouse_client import greenhouse_client
        from melting.connectors.lever_client import lever_client
        from melting.core.dao.jobs_dao import jobs_dao

        app_logger.info(
            f"Starting {platform} scrape for company {company_id}: {platform_url}"
        )

        try:
            if platform == "greenhouse":
                raw_result = await greenhouse_client.fetch_all_jobs(platform_url)
            elif platform == "lever":
                raw_result = await lever_client.fetch_jobs(platform_url, page=1)
            elif platform == "ashby":
                raw_result = await ashby_client.fetch_jobs(platform_url, page=1)
            else:
                raise ValidationException(f"Unsupported platform: {platform}")
        except ValidationException:
            raise
        except Exception as e:
            raise SystemOperationException(
                f"Failed to fetch jobs from {platform} at {platform_url}", e
            )

        # Process and persist jobs
        new_jobs = 0
        # For Ashby, inject company_slug into each job (it's at the result level, not job level)
        company_slug = raw_result.get("company_slug")
        for raw_job in raw_result["jobs"]:
            if company_slug and "company_slug" not in raw_job:
                raw_job["company_slug"] = company_slug
            job_data = self._map_job_fields(company_id, raw_job, platform)
            existing = await jobs_dao.get_by_external_id(
                job_data["external_id"], platform
            )

            if existing:
                await jobs_dao.update(existing.id, {"scraped_at": datetime.utcnow()})
            else:
                await jobs_dao.create(job_data)
                new_jobs += 1

        return {
            "total_jobs_found": raw_result["total_jobs"],
            "new_jobs": new_jobs,
            "message": f"Found {raw_result['total_jobs']} jobs ({new_jobs} new)",
        }

    def _map_job_fields(
        self, company_id: str, raw_job: Dict[str, Any], platform: str
    ) -> Dict[str, Any]:
        """Map platform-specific fields to our job schema."""
        from dateutil import parser as date_parser

        external_id = str(raw_job["id"]) if "id" in raw_job else None

        if platform == "ashby":
            posted_date = raw_job.get("publishedDate")  # noqa: external API response
            location_raw = raw_job.get("locationName")  # noqa: external API response
            location = location_raw if location_raw else "Unknown"
            company_slug = raw_job.get("company_slug")  # noqa: external API response
            application_url = f"https://jobs.ashbyhq.com/{company_slug or ''}/{external_id}"
            description = None
            employment_type = raw_job.get("employmentType")  # noqa: external API response

        elif platform == "greenhouse":
            posted_date = raw_job.get("published_at")  # noqa: external API response
            location_raw = raw_job.get("location")  # noqa: external API response
            location = location_raw if location_raw else "Unknown"
            application_url = raw_job["absolute_url"]
            description = raw_job.get("content")  # noqa: external API response
            employment_type = None

        elif platform == "lever":
            posted_date = raw_job.get("published_at")  # noqa: external API response
            location_raw = raw_job.get("location")  # noqa: external API response
            location = location_raw if location_raw else "Unknown"
            application_url = raw_job["absolute_url"]
            description = raw_job.get("content")  # noqa: external API response
            employment_type = raw_job.get("employment_type")  # noqa: external API response

        else:
            raise ValidationException(f"Unsupported platform: {platform}")

        # Parse posted date
        if posted_date and isinstance(posted_date, str):
            try:
                parsed_date = date_parser.parse(posted_date)
                if parsed_date.tzinfo is not None:
                    posted_date = parsed_date.astimezone(timezone.utc).replace(
                        tzinfo=None
                    )
                else:
                    posted_date = parsed_date
            except Exception:
                posted_date = None

        return {
            "company_id": company_id,
            "title": raw_job["title"],
            "location": location,
            "application_url": application_url,
            "external_id": external_id,
            "scraper_source": platform,
            "description": description,
            "posted_date": posted_date,
            "employment_type": employment_type,
        }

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

    async def _with_user_job_tracking(
        self, user_id: str, jobs: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """Add user tracking status to jobs."""
        from melting.core.dao.jobs_dao import jobs_dao

        job_ids = [str(j["id"]) for j in jobs]
        if not job_ids:
            return jobs

        # Get tracking for all jobs at once
        tracked_jobs = await jobs_dao.get_user_jobs(user_id)
        tracked_map = {str(t["job_id"]): t for t in tracked_jobs}

        for job in jobs:
            job_id = str(job["id"])
            tracking = tracked_map.get(job_id)
            job["is_tracked"] = tracking is not None
            job["tracking_status"] = tracking["status"] if tracking else None

        return jobs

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
    # CAREER PAGE SCRAPING
    # =========================================================================

    async def scrape_company_careers(self, company_id: str) -> Dict[str, Any]:
        """
        Scrape a single company's career page.

        Used by:
        - Admin manual trigger
        - Batch processing task (loops over pending companies)

        Args:
            company_id: Company UUID to scrape

        Returns:
            Dict with company_id, company_name, jobs_found, career_page_url

        Raises:
            ResourceNotFoundException: If company not found
            SystemOperationException: On scrape failure
        """
        from melting.core.dao.companies_dao import companies_dao

        company = await companies_dao.get_by_id(company_id)
        if not company:
            raise ResourceNotFoundException(f"Company not found: {company_id}")

        company_name = company.name
        company_dict = company.model_dump()

        # Mark as processing
        await companies_dao.update(company_id, {"job_scrape_status": "processing"})

        try:
            result = await self._scrape_career_page(company_id, company_dict)

            return {
                "company_id": company_id,
                "company_name": company_name,
                "jobs_found": result["jobs_found"],
                "career_page_url": result["career_page_url"],
            }

        except Exception as e:
            await self._handle_career_scrape_failure(company_id, company_name, e)
            raise SystemOperationException(
                f"Failed to scrape career page for {company_name}", e
            )

    async def _scrape_career_page(
        self, company_id: str, company: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Scrape a company's career page via the scraper microservice.

        Args:
            company_id: Company UUID
            company: Company data dict

        Returns:
            Dict with jobs_found count and career_page_url
        """
        from melting.connectors.scraper_client import scraper_client

        company_name = company["name"]

        result = await scraper_client.scrape_career(
            domain=company.get("domain"),
            company_name=company_name,
            career_page_url=company.get("career_page_url"),
        )

        processing_result = await self._process_career_scrape_result(
            company_id=company_id,
            company_name=company_name,
            result=result,
        )

        return {
            "jobs_found": processing_result["jobs_found"],
            "career_page_url": result["career_page_url"],
        }

    async def _process_career_scrape_result(
        self,
        company_id: str,
        company_name: str,
        result: Dict[str, Any],
    ) -> Dict[str, Any]:
        """
        Process scraped jobs - validation, persistence.

        Args:
            company_id: Company ID
            company_name: Company name (for logging)
            result: Dict from scraper service with jobs list

        Returns:
            Dict with jobs_found count
        """
        from melting.core.dao.companies_dao import companies_dao
        from melting.core.dao.jobs_dao import jobs_dao

        # Step 1: Validate jobs
        valid_jobs = [job for job in result["jobs"] if self._is_valid_extracted_job(job)]

        # Step 2: Persist via DAO
        if valid_jobs:
            jobs_data = [
                {
                    "company_id": company_id,
                    "title": job["title"],
                    "application_url": job["application_url"],
                    "location": job.get("location"),
                    "employment_type": job.get("employment_type"),
                    "scraper_source": "career_page",
                }
                for job in valid_jobs
            ]

            # Check if any jobs share the same application URL
            urls = [job_data["application_url"] for job_data in jobs_data]
            has_duplicate_urls = len(urls) != len(set(urls))

            if has_duplicate_urls:
                # Multiple jobs share the same URL - replace all company jobs
                app_logger.info(
                    f"Detected duplicate application URLs for {company_name}, "
                    f"replacing all company jobs with fresh scrape"
                )

                deleted_count = await jobs_dao.delete_by_company(company_id)
                app_logger.info(
                    f"Deleted {deleted_count} existing jobs for {company_name}"
                )

                # Add unique hashes to URLs
                jobs_data = self._add_url_hashes(jobs_data)
                await jobs_dao.bulk_insert(jobs_data)
            else:
                await jobs_dao.bulk_upsert(jobs_data)

        # Step 3: Update company status
        scrape_status = "complete" if valid_jobs else "complete_no_jobs"

        await companies_dao.update(
            company_id,
            {
                "career_page_url": result["career_page_url"],
                "job_scrape_status": scrape_status,
                "last_job_scrape_at": datetime.now(timezone.utc),
            },
        )

        app_logger.info(f"Processed {len(valid_jobs)} jobs for {company_name}")

        return {"jobs_found": len(valid_jobs)}

    def _is_valid_extracted_job(self, job: Dict[str, Any]) -> bool:
        """Validate an extracted job has required fields."""
        from urllib.parse import urlparse

        title = job.get("title")
        if not title or not title.strip():
            return False

        application_url = job.get("application_url")
        if not application_url:
            return False

        try:
            parsed = urlparse(application_url)
            if parsed.scheme not in ("http", "https"):
                return False
            if not parsed.netloc:
                return False
        except Exception:
            return False

        return True

    def _add_url_hashes(self, jobs_data: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Add unique hash fragments to application URLs that share the same base URL.

        Used for companies where all jobs point to the same careers page.
        """
        import hashlib

        for job_data in jobs_data:
            unique_string = f"{job_data['title']}-{job_data['location'] or ''}"
            unique_id = hashlib.sha256(unique_string.encode()).hexdigest()[:8]
            job_data["application_url"] = f"{job_data['application_url']}#{unique_id}"

        return jobs_data

    async def _handle_career_scrape_failure(
        self,
        company_id: str,
        company_name: str,
        error: Exception,
    ) -> None:
        """Handle scrape failure - mark as failed for admin review."""
        from melting.core.dao.companies_dao import companies_dao

        error_msg = str(error)
        app_logger.warning(f"Career scrape failed for {company_name}: {error_msg}")

        await companies_dao.update(
            company_id,
            {
                "job_scrape_status": "failed",
                "scraper_last_error": error_msg[:500],
            },
        )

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

        Updates company with ats_type, career_page_url and upserts jobs.
        """
        from melting.core.dao.companies_dao import companies_dao
        from melting.core.dao.jobs_dao import jobs_dao

        company_update: Dict[str, Any] = {
            "job_scrape_status": "completed",
            "scrape_job_id": None,
            "last_job_scrape_at": datetime.now(timezone.utc),
        }
        if ats_type:
            company_update["ats_type"] = ats_type
        if career_page_url:
            company_update["career_page_url"] = career_page_url

        await companies_dao.update(company_id, company_update)

        if jobs:
            jobs_with_company = [
                {**job, "company_id": company_id, "scraper_source": ats_type or "career_page"}
                for job in jobs
            ]
            await jobs_dao.bulk_upsert(jobs_with_company)

            active_urls = [job["application_url"] for job in jobs if job.get("application_url")]
            if active_urls:
                await jobs_dao.deactivate_missing_jobs(company_id, active_urls)

        app_logger.info(f"Processed career scrape for company {company_id}: {len(jobs or [])} jobs")

    async def handle_career_scrape_failure(
        self,
        company_id: str,
        error: Optional[str],
    ) -> None:
        """Called by webhook when career scrape fails."""
        from melting.core.dao.companies_dao import companies_dao

        await companies_dao.update(company_id, {
            "job_scrape_status": "failed",
            "scrape_job_id": None,
            "job_scrape_error": error,
        })
        app_logger.warning(f"Career scrape failed for company {company_id}: {error}")


# Singleton instance
company_manager = CompanyManager()


def get_company_manager() -> CompanyManager:
    """Get the company manager singleton."""
    return company_manager
