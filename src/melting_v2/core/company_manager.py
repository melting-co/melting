"""
CompanyManager - V2

Hub for all per-company operations.

V2 Design:
- Uses companies_dao for all entity CRUD (companies, jobs, contacts)
- External clients: apollo_client, scraper_client
- Simplified: no tracking methods (those are in company_tracking_manager)
"""

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from melting_v2.connectors.apollo_client import apollo_client
from melting_v2.connectors.scraper_client import scraper_client
from melting_v2.core.dao.companies_dao import companies_dao
from melting_v2.core.exceptions import ResourceNotFoundException, ValidationException
from melting_v2.core.llm.llm_manager import LLMMessage, get_llm_manager
from melting_v2.infra.logging import app_logger


async def _summarize_article(title: str, content: str) -> Optional[str]:
    """
    Generate 2-3 sentence summary using cheap LLM model.

    Returns None if summarization fails (caller should use content preview fallback).
    """
    if not content or len(content.strip()) < 50:
        return None

    try:
        llm_manager = get_llm_manager()
        response = await llm_manager.chat_untracked(
            messages=[
                LLMMessage(
                    role="user",
                    content=f"""Write a concise TLDR (2-3 sentences) of this article. Focus on the key points and what's newsworthy.

Title: {title}
Content: {content[:2000]}""",
                )
            ],
            model="gpt-4o-mini",
            temperature=0.3,
            context_label="NEWS_SUMMARY",
        )
        return response.message.content
    except Exception as e:
        app_logger.warning(f"LLM summarization failed for article '{title}': {e}")
        return None


class CompanyManager:
    """
    Hub for all per-company operations.

    Responsibilities:
    - Company CRUD (get, get_by_domain, create, search, update)
    - Job operations (get_jobs, get_job, trigger_job_discovery)
    - Contact operations (get_contacts, get_contact, trigger_contact_search)
    - Enrichment (Apollo integration)
    - News discovery (scraper integration)
    - Research reports
    """

    # =========================================================================
    # COMPANY CRUD
    # =========================================================================

    async def get(self, company_id: str) -> Dict[str, Any]:
        """
        Get company by ID.

        Raises:
            ValidationException: Empty company_id
            ResourceNotFoundException: Company not found
        """
        if not company_id or not company_id.strip():
            raise ValidationException("Company ID is required")

        company = await companies_dao.get_by_id(company_id)
        if not company:
            raise ResourceNotFoundException("Company not found")

        return self._company_to_dict(company)

    async def get_by_domain(self, domain: str) -> Optional[Dict[str, Any]]:
        """
        Get company by domain (case-insensitive).

        Returns:
            Company dict or None if not found

        Raises:
            ValidationException: Empty domain
        """
        if not domain or not domain.strip():
            raise ValidationException("Domain is required")

        company = await companies_dao.get_by_domain(domain.strip().lower())
        if not company:
            return None

        return self._company_to_dict(company)

    async def create(self, domain: str) -> Dict[str, Any]:
        """
        Get existing company by domain, or create with Apollo enrichment.

        Args:
            domain: Company domain (e.g., 'stripe.com')

        Returns:
            Company dict (existing or newly created)

        Raises:
            ValidationException: Empty domain or Apollo enrichment failed
        """
        if not domain or not domain.strip():
            raise ValidationException("Company domain is required")

        domain = domain.strip().lower()

        # Check if company already exists
        existing = await companies_dao.get_by_domain(domain)
        if existing:
            return self._company_to_dict(existing)

        # Enrich with Apollo
        try:
            apollo_data = await apollo_client.enrich_organization(domain=domain)
            organization = apollo_data.get("organization")
        except Exception as e:
            raise ValidationException(f"Could not find company for domain: {domain}", e)

        if not organization:
            raise ValidationException(f"Could not find company for domain: {domain}")

        # Map Apollo data to company fields
        data = self._map_apollo_to_company(domain, organization)
        company = await companies_dao.create(data)

        app_logger.info(f"Created company: {data['name']} (ID: {company.id})")

        return self._company_to_dict(company)

    async def search(
        self,
        query: str,
        limit: int = 20,
        include_apollo: bool = False,
    ) -> List[Dict[str, Any]]:
        """
        Search companies by name.

        Args:
            query: Search query string
            limit: Max results (default 20)
            include_apollo: If True, also search Apollo when no/few local results

        Returns:
            List of companies with 'source' field ('local' or 'apollo')
        """
        if not query or not query.strip():
            return []

        query = query.strip()

        # Search local DB first
        companies = await companies_dao.search(query, limit=limit)

        results = []
        local_domains = set()

        for c in companies:
            company_dict = self._company_to_dict(c)
            company_dict["source"] = "local"
            results.append(company_dict)
            if c.domain:
                local_domains.add(c.domain.lower())

        app_logger.info(f"Local search '{query}' found {len(results)} results")

        # When include_apollo=True, also search Apollo
        if include_apollo:
            apollo_results = await apollo_client.search_organizations(query, limit=limit)

            # Add Apollo results that aren't already in local results (by domain)
            for ar in apollo_results:
                domain = ar.get("domain", "").lower()
                if domain and domain not in local_domains:
                    ar["source"] = "apollo"
                    results.append(ar)
                    local_domains.add(domain)

            app_logger.info(f"Combined search '{query}' found {len(results)} total results")

        return results

    async def update(
        self,
        company_id: str,
        **updates: Any,
    ) -> Dict[str, Any]:
        """
        Update company fields.

        Raises:
            ResourceNotFoundException: Company not found
        """
        company = await companies_dao.update(company_id, updates)
        if not company:
            raise ResourceNotFoundException("Company not found")

        app_logger.info(f"Updated company: {company_id}")

        return self._company_to_dict(company)

    # =========================================================================
    # JOB OPERATIONS
    # =========================================================================

    async def get_job(self, job_id: str) -> Dict[str, Any]:
        """
        Get job by ID.

        Raises:
            ValidationException: Empty job_id
            ResourceNotFoundException: Job not found
        """
        if not job_id or not job_id.strip():
            raise ValidationException("Job ID is required")

        job = await companies_dao.get_job(job_id)
        if not job:
            raise ResourceNotFoundException("Job not found")

        return self._job_to_dict(job)

    async def get_jobs(
        self,
        company_id: str,
        department: Optional[str] = None,
        active_only: bool = True,
        limit: int = 100,
    ) -> List[Dict[str, Any]]:
        """
        Get jobs for a company.

        Raises:
            ResourceNotFoundException: Company not found
        """
        # Verify company exists
        company = await companies_dao.get_by_id(company_id)
        if not company:
            raise ResourceNotFoundException("Company not found")

        jobs = await companies_dao.get_jobs(
            company_id=company_id,
            department=department,
            active_only=active_only,
            limit=limit,
        )

        return [self._job_to_dict(j) for j in jobs]

    async def trigger_job_discovery(self, company_id: str) -> Dict[str, Any]:
        """
        Trigger job discovery for company via scraper microservice.

        The scraper will find the career page if not already known.
        Results arrive via webhook and are persisted to the jobs table.

        Raises:
            ResourceNotFoundException: Company not found
            ValidationException: Company has no domain configured
        """
        company = await companies_dao.get_by_id(company_id)
        if not company:
            raise ResourceNotFoundException("Company not found")

        if not company.domain:
            raise ValidationException(
                "Company does not have a domain configured. "
                "Please set domain first."
            )

        # Check if job discovery already in progress
        if company.jobs_scrape_status in ("queued", "processing"):
            app_logger.info(
                f"Job discovery already in progress for {company.name} (ID: {company_id})"
            )
            return {
                "status": "pending",
                "company_id": company_id,
                "message": "Job discovery already in progress. Results will appear shortly.",
            }

        # Queue scrape job (career_page_url is optional - scraper will find it)
        queue_result = await scraper_client.queue_career_scrape(
            company_id=company_id,
            domain=company.domain,
            company_name=company.name,
            career_page_url=company.career_page_url,
        )

        # Update status
        await companies_dao.set_jobs_scrape_status(company_id, "queued")

        app_logger.info(f"Queued job discovery for company: {company_id}")

        return {
            "status": "queued",
            "company_id": company_id,
            "job_id": queue_result.get("job_id"),
        }

    # =========================================================================
    # CONTACT OPERATIONS
    # =========================================================================

    async def get_contact(self, contact_id: str) -> Dict[str, Any]:
        """
        Get contact by ID.

        Raises:
            ValidationException: Empty contact_id
            ResourceNotFoundException: Contact not found
        """
        if not contact_id or not contact_id.strip():
            raise ValidationException("Contact ID is required")

        contact = await companies_dao.get_contact(contact_id)
        if not contact:
            raise ResourceNotFoundException("Contact not found")

        return self._contact_to_dict(contact)

    async def get_contacts(
        self,
        company_id: str,
        title_filter: Optional[str] = None,
        limit: int = 100,
    ) -> List[Dict[str, Any]]:
        """
        Get contacts for a company.

        Raises:
            ResourceNotFoundException: Company not found
        """
        # Verify company exists
        company = await companies_dao.get_by_id(company_id)
        if not company:
            raise ResourceNotFoundException("Company not found")

        contacts = await companies_dao.get_contacts(
            company_id=company_id,
            title_filter=title_filter,
            limit=limit,
        )

        return [self._contact_to_dict(c) for c in contacts]

    async def trigger_contact_search(
        self,
        company_id: str,
        title_keywords: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        """
        Search for contacts at company via Apollo.

        Args:
            company_id: Company UUID
            title_keywords: Optional list of title keywords to filter by

        Raises:
            ResourceNotFoundException: Company not found
            ValidationException: Company has no domain
        """
        company = await companies_dao.get_by_id(company_id)
        if not company:
            raise ResourceNotFoundException("Company not found")

        if not company.domain:
            raise ValidationException(
                "Company does not have a domain configured. "
                "Please set domain first."
            )

        # Update status
        await companies_dao.set_contact_search_status(company_id, "processing")

        try:
            # Get Apollo org ID - either from company or via enrichment
            apollo_org_id = company.apollo_id
            if not apollo_org_id:
                org_data = await apollo_client.enrich_organization(company.domain)
                organization = org_data.get("organization")
                if organization:
                    apollo_org_id = organization.get("id")
                    await companies_dao.update(company_id, {"apollo_id": apollo_org_id})

            if not apollo_org_id:
                raise ValidationException(f"Could not find Apollo organization for domain: {company.domain}")

            # Search people via Apollo with pagination (up to 10 pages = 1000 contacts)
            all_people = []
            page = 1
            per_page = 100

            while True:
                result = await apollo_client.search_people(
                    organization_ids=[apollo_org_id],
                    person_titles=title_keywords,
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

            contacts_data = []

            for person in all_people:
                # Filter out Apollo placeholder emails (not real emails)
                email = person.get("email")
                if email and ("not_unlocked" in email or "email_not_" in email):
                    email = None

                contacts_data.append({
                    "company_id": company_id,
                    "first_name": person.get("first_name"),
                    "last_name": person.get("last_name"),
                    "email": email,
                    "linkedin_url": person.get("linkedin_url"),
                    "title": person.get("title"),
                    "department": person.get("department"),
                    "seniority": person.get("seniority"),
                    "apollo_id": person.get("id"),
                    "source": "apollo",
                    "discovered_at": datetime.now(timezone.utc),
                })

            # Bulk upsert contacts
            if contacts_data:
                await companies_dao.bulk_upsert_contacts(contacts_data)

            # Update status
            await companies_dao.set_contact_search_status(company_id, "complete")

            app_logger.info(f"Contact search complete for company {company_id}: {len(all_people)} found")

            return {
                "status": "complete",
                "company_id": company_id,
                "contacts_found": len(all_people),
            }

        except Exception as e:
            await companies_dao.set_contact_search_status(
                company_id, "failed", str(e)
            )
            raise

    # =========================================================================
    # ENRICHMENT
    # =========================================================================

    async def enrich(self, company_id: str) -> Dict[str, Any]:
        """
        Enrich company with Apollo data.

        Raises:
            ResourceNotFoundException: Company not found
            ValidationException: Company has no domain
        """
        company = await companies_dao.get_by_id(company_id)
        if not company:
            raise ResourceNotFoundException("Company not found")

        if not company.domain:
            raise ValidationException(
                "Company does not have a domain configured. "
                "Please set domain first."
            )

        # Enrich with Apollo
        apollo_data = await apollo_client.enrich_organization(domain=company.domain)
        organization = apollo_data.get("organization")

        if organization:
            enrichment = {
                "apollo_id": organization.get("id"),
                "industry": organization.get("industry"),
                "description": organization.get("short_description"),
                "employees": organization.get("estimated_num_employees"),
                "revenue": organization.get("estimated_annual_revenue"),
                "funding_stage": organization.get("funding_stage"),
                "funding_total": organization.get("total_funding"),
                "technologies": organization.get("technologies"),
                "linkedin_url": organization.get("linkedin_url"),
            }

            # Update company with enrichment data
            updated = await companies_dao.update(company_id, {
                "enrichment": enrichment,
                "enriched_at": datetime.now(timezone.utc),
                "apollo_id": organization.get("id"),
            })

            app_logger.info(f"Enriched company: {company_id}")

            return self._company_to_dict(updated)

        return self._company_to_dict(company)

    async def enrich_contact(self, contact_id: str, user_id: str) -> Dict[str, Any]:
        """
        Enrich contact with Apollo data.

        Uses Apollo person enrichment to get additional info like
        email, phone, employment history, etc.

        Supports enrichment via:
        - apollo_id (person_id) if available
        - name + company domain lookup
        - email lookup

        Args:
            contact_id: Contact UUID
            user_id: User ID for quota tracking

        Returns:
            Enriched contact dict

        Raises:
            ValidationException: Empty contact_id or insufficient identifiers
            ResourceNotFoundException: Contact not found
        """
        if not contact_id or not contact_id.strip():
            raise ValidationException("Contact ID is required")

        contact = await companies_dao.get_contact(contact_id)
        if not contact:
            raise ResourceNotFoundException("Contact not found")

        # Build identifiers for Apollo enrichment (like V1)
        identifiers: Dict[str, Any] = {}

        # Use apollo_id if available (most reliable)
        if contact.apollo_id:
            identifiers["person_id"] = contact.apollo_id

        # Add email if available
        if contact.email:
            identifiers["email"] = contact.email

        # Add name if available
        if contact.first_name:
            identifiers["first_name"] = contact.first_name
        if contact.last_name:
            identifiers["last_name"] = contact.last_name

        # Add company domain if available
        if contact.company_id:
            company = await companies_dao.get_by_id(contact.company_id)
            if company and company.domain:
                identifiers["domain"] = company.domain

        # Need at least person_id OR (name + domain) OR email
        has_person_id = "person_id" in identifiers
        has_name_domain = ("first_name" in identifiers and "last_name" in identifiers and "domain" in identifiers)
        has_email = "email" in identifiers

        if not (has_person_id or has_name_domain or has_email):
            raise ValidationException(
                "Contact must have apollo_id, email, or name with company domain for enrichment"
            )

        # Enrich with Apollo
        person = await apollo_client.enrich_person(
            user_id=user_id,
            **identifiers,
        )

        if person:
            enrichment = {
                "apollo_id": person.get("id"),
                "headline": person.get("headline"),
                "photo_url": person.get("photo_url"),
                "employment_history": person.get("employment_history"),
                "education": person.get("education"),
                "phone_numbers": person.get("phone_numbers"),
                "city": person.get("city"),
                "state": person.get("state"),
                "country": person.get("country"),
            }

            # Update contact with enrichment data
            updates = {
                "enrichment": enrichment,
                "enriched_at": datetime.now(timezone.utc),
                "apollo_id": person.get("id"),
            }

            # Also update fields if Apollo has better data
            if person.get("first_name") and not contact.first_name:
                updates["first_name"] = person["first_name"]
            if person.get("last_name") and not contact.last_name:
                updates["last_name"] = person["last_name"]
            if person.get("email") and not contact.email:
                updates["email"] = person["email"]
            if person.get("linkedin_url") and not contact.linkedin_url:
                updates["linkedin_url"] = person["linkedin_url"]
            if person.get("title") and not contact.title:
                updates["title"] = person["title"]

            updated = await companies_dao.update_contact(contact_id, updates)

            app_logger.info(f"Enriched contact: {contact_id}")

            return self._contact_to_dict(updated)

        return self._contact_to_dict(contact)

    # =========================================================================
    # NEWS DISCOVERY
    # =========================================================================

    async def trigger_news_discovery(self, company_id: str) -> Dict[str, Any]:
        """
        Trigger news discovery for company via scraper microservice.

        Raises:
            ResourceNotFoundException: Company not found
            ValidationException: Company has no domain
        """
        company = await companies_dao.get_by_id(company_id)
        if not company:
            raise ResourceNotFoundException("Company not found")

        if not company.domain:
            raise ValidationException(
                "Company does not have a domain configured. "
                "Please set domain first."
            )

        # Queue news discovery (site crawl)
        await scraper_client.queue_site_crawl(
            company_id=company_id,
            domain=company.domain,
        )

        # Update status
        await companies_dao.update_news_status(company_id, "processing")

        app_logger.info(f"Queued news discovery for company: {company_id}")

        return {"status": "queued", "company_id": company_id}

    async def get_news(
        self,
        company_id: str,
        limit: int = 10,
    ) -> List[Dict[str, Any]]:
        """
        Get news articles for a company from company_news table.

        Args:
            company_id: Company UUID
            limit: Maximum number of articles to return (default 10)

        Returns:
            List of news articles: [{id, article_url, headline, tldr, published_date, ...}, ...]

        Raises:
            ResourceNotFoundException: Company not found
        """
        company = await companies_dao.get_by_id(company_id)
        if not company:
            raise ResourceNotFoundException("Company not found")

        return await companies_dao.get_news_articles(company_id, limit=limit)

    async def save_news_article(
        self,
        company_id: str,
        article_url: str,
        headline: Optional[str] = None,
        tldr: Optional[str] = None,
        published_date: Optional[datetime] = None,
    ) -> Dict[str, Any]:
        """
        Save a single news article for a company.

        Uses upsert - will update existing article if URL matches.

        Args:
            company_id: Company UUID
            article_url: URL of the article
            headline: Article headline
            tldr: Claude-generated summary
            published_date: When the article was published

        Returns:
            Saved article dict with id

        Raises:
            ResourceNotFoundException: Company not found
            ValidationException: Missing article_url
        """
        if not article_url or not article_url.strip():
            raise ValidationException("Article URL is required")

        company = await companies_dao.get_by_id(company_id)
        if not company:
            raise ResourceNotFoundException("Company not found")

        article = await companies_dao.upsert_news_article(
            company_id=company_id,
            article_url=article_url.strip(),
            headline=headline,
            tldr=tldr,
            published_date=published_date,
        )

        app_logger.info(f"Saved news article for company {company_id}: {article_url}")

        return article

    # =========================================================================
    # SCRAPER WEBHOOK PROCESSING
    # =========================================================================

    async def process_career_scrape_result(
        self,
        company_id: str,
        jobs: Optional[List[Dict[str, Any]]],
        ats_type: Optional[str] = None,
        career_page_url: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Process successful career scrape from scraper microservice.

        Updates company with ats_type/career_page_url, upserts jobs,
        deactivates missing jobs.

        Args:
            company_id: Company UUID
            jobs: List of job dicts from scraper
            ats_type: Detected ATS type (greenhouse, lever, etc.)
            career_page_url: Career page or job board URL

        Returns:
            Result dict for SSE: {status, job_count}
        """
        # Build company update
        company_update: Dict[str, Any] = {
            "jobs_scrape_status": "complete",
            "last_jobs_scrape_at": datetime.now(timezone.utc),
        }

        # Store job board URL if ATS detected, otherwise career page URL
        if ats_type and career_page_url:
            # ATS detected - career_page_url is actually the job board URL
            company_update["job_board_url"] = career_page_url
        elif career_page_url:
            # Custom career page (no ATS)
            company_update["career_page_url"] = career_page_url

        await companies_dao.update(company_id, company_update)

        # Process jobs
        job_count = 0
        if jobs:
            jobs_with_company = [
                {**job, "company_id": company_id, "source": ats_type or "career_page"}
                for job in jobs
            ]
            job_count = await companies_dao.bulk_upsert_jobs(jobs_with_company)

            # Deactivate jobs no longer on career page
            active_urls = [j["application_url"] for j in jobs if j.get("application_url")]
            if active_urls:
                await companies_dao.deactivate_missing_jobs(company_id, active_urls)

        app_logger.info(f"Processed career scrape for company {company_id}: {job_count} jobs")

        return {"status": "success", "job_count": job_count}

    async def process_career_scrape_failure(
        self,
        company_id: str,
        error: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Process failed career scrape from scraper microservice.

        Args:
            company_id: Company UUID
            error: Error message from scraper

        Returns:
            Result dict for SSE: {status, error}
        """
        await companies_dao.update(company_id, {
            "jobs_scrape_status": "failed",
            "jobs_scrape_error": error,
        })

        app_logger.warning(f"Career scrape failed for company {company_id}: {error}")

        return {"status": "failed", "error": error or "Scrape failed"}

    async def process_job_enrichment_result(
        self,
        job_id: str,
        raw_content: str,
        scraper_source: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Process successful job detail scrape from scraper microservice.

        Extracts structured data via LLM and updates job.

        Args:
            job_id: Job UUID
            raw_content: Raw job page content (HTML/markdown)
            scraper_source: Source identifier for logging

        Returns:
            Result dict for SSE: {status, job} or {status, error}
        """
        from melting_v2.core.job_extractor import extract_job_details

        try:
            # Extract structured data via LLM
            job_details = await extract_job_details(
                raw_content=raw_content,
                scraper_source=scraper_source,
            )

            # Update job with extracted details
            updated_job = await companies_dao.update_job(job_id, {
                "enrichment": job_details,
                "enrichment_status": "complete",
                "enrichment_error": None,
                "enriched_at": datetime.now(timezone.utc),
            })

            app_logger.info(f"Job enrichment complete for job {job_id}")

            return {
                "status": "success",
                "job": self._job_to_dict(updated_job) if updated_job else None,
            }

        except Exception as e:
            app_logger.error(f"Job enrichment failed for job {job_id}: {e}")

            await companies_dao.update_job(job_id, {
                "enrichment_status": "failed",
                "enrichment_error": "Failed to extract job details",
            })

            return {
                "status": "failed",
                "error": "Failed to extract job details",
            }

    async def process_job_enrichment_failure(
        self,
        job_id: str,
        error: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Process failed job detail scrape from scraper microservice.

        Args:
            job_id: Job UUID
            error: Error message from scraper

        Returns:
            Result dict for SSE: {status, error}
        """
        error_msg = error or "Scraper failed to fetch job content"

        await companies_dao.update_job(job_id, {
            "enrichment_status": "failed",
            "enrichment_error": error_msg,
        })

        app_logger.warning(f"Job detail scrape failed for job {job_id}: {error}")

        return {"status": "failed", "error": error_msg}

    async def process_news_crawl_result(
        self,
        company_id: str,
        articles: List[Dict[str, Any]],
        blog_url: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Process successful news crawl from scraper microservice.

        Stores articles in DB with LLM-generated summaries.

        Args:
            company_id: Company UUID
            articles: List of article dicts [{url, title, content_preview, published_date}, ...]
            blog_url: Discovered blog URL

        Returns:
            Result dict for SSE: {status, article_count}
        """
        for article in articles:
            title = article.get("title", "") #FALLBACK
            content_preview = article.get("content_preview", "") #FALLBACK

            # Generate LLM summary, fallback to truncated content preview
            summary = await _summarize_article(title, content_preview)
            tldr = summary if summary else (content_preview[:500] if content_preview else None)

            await companies_dao.upsert_news_article(
                company_id=company_id,
                article_url=article["url"],
                headline=title,
                tldr=tldr,
                published_date=article.get("published_date"),
            )

        # Update company status
        await companies_dao.update_news_status(
            company_id=company_id,
            status="complete",
            blog_url=blog_url,
        )

        app_logger.info(f"Processed news crawl for company {company_id}: {len(articles)} articles")

        return {"status": "success", "article_count": len(articles)}

    async def process_news_crawl_failure(
        self,
        company_id: str,
        error: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Process failed news crawl from scraper microservice.

        Args:
            company_id: Company UUID
            error: Error message from scraper

        Returns:
            Result dict for SSE: {status, error}
        """
        await companies_dao.update_news_status(
            company_id=company_id,
            status="failed",
            error=error,
        )

        app_logger.warning(f"News crawl failed for company {company_id}: {error}")

        return {"status": "failed", "error": error or "News discovery failed"}

    # =========================================================================
    # JOB ENRICHMENT TRIGGER
    # =========================================================================

    async def trigger_job_enrichment(
        self,
        job_id: str,
    ) -> Dict[str, Any]:
        """
        Trigger job detail enrichment via scraper microservice.

        Args:
            job_id: Job UUID

        Returns:
            Status dict: {status, job_id}

        Raises:
            ResourceNotFoundException: Job not found
            ValidationException: Job has no application URL
        """
        job = await companies_dao.get_job(job_id)
        if not job:
            raise ResourceNotFoundException("Job not found")

        if not job.application_url:
            raise ValidationException("Job does not have an application URL")

        # Queue enrichment job
        await scraper_client.queue_job_detail_scrape(
            job_id=job_id,
            application_url=job.application_url,
        )

        # Update status
        await companies_dao.update_job(job_id, {
            "enrichment_status": "processing",
        })

        app_logger.info(f"Queued job enrichment for job: {job_id}")

        return {"status": "queued", "job_id": job_id}

    # =========================================================================
    # RESEARCH REPORTS
    # =========================================================================

    async def get_research(self, company_id: str) -> Optional[Dict[str, Any]]:
        """
        Get research report for company.

        Raises:
            ResourceNotFoundException: Company not found
        """
        company = await companies_dao.get_by_id(company_id)
        if not company:
            raise ResourceNotFoundException("Company not found")

        return await companies_dao.get_research_report(company_id)

    # =========================================================================
    # HELPERS
    # =========================================================================

    def _map_apollo_to_company(self, domain: str, org: Dict[str, Any]) -> Dict[str, Any]:
        """Map Apollo organization data to company fields."""
        data: Dict[str, Any] = {
            "domain": domain,
            "name": org.get("name") or domain,
            "apollo_id": org.get("id"),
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

        # Build location string
        location_parts = [org.get("city"), org.get("state"), org.get("country")]
        location_parts = [p for p in location_parts if p]
        if location_parts:
            data["location"] = ", ".join(location_parts)

        # V2: Store detailed enrichment fields in JSONB enrichment column
        enrichment: Dict[str, Any] = {}
        if org.get("estimated_annual_revenue"):
            enrichment["revenue"] = org["estimated_annual_revenue"]
        if org.get("funding_stage"):
            enrichment["funding_stage"] = org["funding_stage"]
        if org.get("total_funding"):
            enrichment["funding_total"] = org["total_funding"]
        if org.get("phone"):
            enrichment["phone"] = org["phone"]
        if org.get("technologies"):
            enrichment["technologies"] = org["technologies"]
        if org.get("linkedin_url"):
            enrichment["linkedin_url"] = org["linkedin_url"]

        if enrichment:
            data["enrichment"] = enrichment

        return data

    def _company_to_dict(self, company) -> Dict[str, Any]:
        """Convert company model to dict."""
        return {
            "id": company.id,
            "name": company.name,
            "domain": company.domain,
            "website": company.website,
            "career_page_url": company.career_page_url,
            "logo_url": company.logo_url,
            "description": company.description,
            "industry": company.industry,
            "company_size": company.company_size,
            "location": company.location,
            "job_board_url": company.job_board_url,
            "apollo_id": company.apollo_id,
            "enrichment": company.enrichment,
            "enriched_at": company.enriched_at,
            "jobs_scrape_status": company.jobs_scrape_status,
            "last_jobs_scrape_at": company.last_jobs_scrape_at,
            "contact_search_status": company.contact_search_status,
            "last_contact_search_at": company.last_contact_search_at,
            "research_status": company.research_status,
            "research_generated_at": company.research_generated_at,
            "news_status": company.news_status,
            "news_updated_at": company.news_updated_at,
            "blog_url": company.blog_url,
            "signals": company.signals,
            "created_at": company.created_at,
            "updated_at": company.updated_at,
        }

    def _job_to_dict(self, job) -> Dict[str, Any]:
        """Convert job model to dict."""
        return {
            "id": job.id,
            "company_id": job.company_id,
            "title": job.title,
            "location": job.location,
            "department": job.department,
            "seniority": job.seniority,
            "employment_type": job.employment_type,
            "remote_policy": job.remote_policy,
            "salary_min": job.salary_min,
            "salary_max": job.salary_max,
            "salary_currency": job.salary_currency,
            "application_url": job.application_url,
            "source": job.source,
            "external_id": job.external_id,
            "is_active": job.is_active,
            "posted_at": job.posted_at,
            "discovered_at": job.discovered_at,
            "enrichment": job.enrichment,
            "enrichment_status": job.enrichment_status,
            "created_at": job.created_at,
            "updated_at": job.updated_at,
        }

    def _contact_to_dict(self, contact) -> Dict[str, Any]:
        """Convert contact model to dict."""
        return {
            "id": contact.id,
            "company_id": contact.company_id,
            "first_name": contact.first_name,
            "last_name": contact.last_name,
            "email": contact.email,
            "linkedin_url": contact.linkedin_url,
            "title": contact.title,
            "department": contact.department,
            "seniority": contact.seniority,
            "apollo_id": contact.apollo_id,
            "enrichment": contact.enrichment,
            "enriched_at": contact.enriched_at,
            "source": contact.source,
            "discovered_at": contact.discovered_at,
            "created_at": contact.created_at,
            "updated_at": contact.updated_at,
        }


# Singleton instance
company_manager = CompanyManager()
