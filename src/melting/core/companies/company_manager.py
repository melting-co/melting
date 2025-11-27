"""Business logic for managing companies"""
from typing import Any, Dict, List, Optional

from melting.core.common.logging import app_logger
from melting.core.exceptions import ResourceNotFoundException, ValidationException


class CompanyManager:
    """Manager for company business logic"""

    async def get_company(self, company_id: str) -> Dict[str, Any]:
        """Get company by ID"""
        from melting.core.dao import companies_dao

        if not company_id or not company_id.strip():
            raise ValidationException("Company ID is required")

        company = await companies_dao.get_by_id(company_id)
        if not company:
            raise ResourceNotFoundException("Company not found")

        return company.model_dump()

    async def get_or_create_company(
        self,
        company_name: Optional[str] = None,
        company_website: Optional[str] = None,
        **kwargs
    ) -> Dict[str, Any]:
        """
        Get existing company or create new one with domain discovery.

        This is the recommended method for agents and APIs to use.

        Flow:
        1. Check DB by name (if provided)
        2. Check DB by domain/website (if provided)
        3. If not found, discover domain (only if company_name provided)
        4. Create company

        Note: Job board URL discovery happens later when finding jobs,
        not during company creation (for performance).

        Args:
            company_name: Company name (e.g., "Modular")
            company_website: Company website or domain (e.g., "modular.com" or "https://modular.com")
            **kwargs: Additional company fields

        Returns:
            Dict with:
                - company: Company data (existing or newly created)
                - created: True if newly created, False if existing

        Raises:
            ValidationException: If neither company_name nor company_website provided
        """
        from urllib.parse import urlparse

        from melting.core.dao import companies_dao

        if not company_name and not company_website:
            raise ValidationException("Either company_name or company_website must be provided")

        # Step 1: Try to find by name
        if company_name:
            existing = await companies_dao.get_by_name(company_name)
            if existing:
                app_logger.info(f"Found existing company by name: {company_name} (ID: {existing.id})")
                return {
                    'company': existing.model_dump(),
                    'created': False
                }

        # Step 2: Try to find by domain (extracted from website)
        domain = None
        if company_website:
            # Extract domain from website URL
            url = company_website if '://' in company_website else f'https://{company_website}'
            parsed = urlparse(url)
            domain = parsed.netloc or parsed.path.split('/')[0]
            # Remove www. prefix
            if domain.startswith('www.'):
                domain = domain[4:]

            if domain:
                existing = await companies_dao.get_by_domain(domain)
                if existing:
                    app_logger.info(f"Found existing company by domain: {domain} (ID: {existing.id})")
                    return {
                        'company': existing.model_dump(),
                        'created': False
                    }

        # Step 3: Company doesn't exist - need to create it
        name_to_use = company_name or domain  # Use domain as name if no name provided
        domain_to_use = kwargs.get('domain')  # Allow explicit override

        # Step 4: Discover domain (only if company_name provided and no domain yet)
        if company_name and not domain_to_use:
            # Call domain_finder to discover domain from company name
            try:
                from melting.core.utils.domain_finder import find_domain
                domain_result = await find_domain(company_name=company_name, force_refresh=False)
                domain_to_use = domain_result.get('domain')
                app_logger.info(
                    f"Discovered domain for {company_name}: {domain_to_use} "
                    f"(source: {domain_result.get('source')})"
                )
            except Exception as e:
                app_logger.warning(f"Domain discovery failed for {company_name}: {e}")
                domain_to_use = None
        elif not domain_to_use and domain:
            # We already have domain from company_website, use it
            domain_to_use = domain
            app_logger.info(f"Using domain from provided website: {domain_to_use}")

        # Step 5: Create company
        company = await self.create_company(
            name=name_to_use,
            website=company_website,
            domain=domain_to_use,
            **kwargs
        )

        return {
            'company': company,
            'created': True
        }

    async def create_company(
        self,
        name: str,
        website: Optional[str] = None,
        career_page_url: Optional[str] = None,
        **kwargs
    ) -> Dict[str, Any]:
        """
        Create new company.

        Note: Job board URL discovery happens later when finding jobs,
        not during company creation (for performance).

        Args:
            name: Company name
            website: Company website
            career_page_url: Career page URL
            **kwargs: Additional company fields (e.g., domain, description, etc.)

        Returns:
            Company data dict
        """
        from melting.core.dao import companies_dao

        # Validation
        if not name or not name.strip():
            raise ValidationException("Company name is required")

        # Check for duplicate
        existing = await companies_dao.get_by_name(name)
        if existing:
            raise ValidationException(f"Company with name '{name}' already exists")

        # Create company
        data = {
            "name": name.strip(),
            "website": website,
            "career_page_url": career_page_url,
            **kwargs
        }

        company = await companies_dao.create(data)

        app_logger.info(f"Created company: {name} (ID: {company.id})")

        return company.model_dump()

    async def search_companies(self, query: str, limit: int = 20) -> List[Dict[str, Any]]:
        """
        Search companies by name with Apollo fallback.

        1. Search local DB first
        2. If no results, search Apollo
        3. Return results with 'source' field ('local' or 'apollo')

        Args:
            query: Company name to search
            limit: Maximum number of results

        Returns:
            List of companies with source field
        """
        from melting.core.dao import companies_dao

        if not query or not query.strip():
            raise ValidationException("Search query is required")

        query = query.strip()

        # Step 1: Search local DB
        companies = await companies_dao.search(query, limit=limit)

        if companies:
            # Found in local DB
            results = []
            for c in companies:
                company_dict = c.model_dump()
                company_dict["source"] = "local"
                results.append(company_dict)
            app_logger.info(f"Search '{query}' found {len(results)} results in local DB")
            return results

        # Step 2: No local results - search Apollo
        app_logger.info(f"No local results for '{query}', searching Apollo")
        try:
            from melting.connectors.apollo_client import apollo_client

            apollo_results = await apollo_client.search_organizations(query, limit=limit)

            results = []
            for org in apollo_results:
                results.append({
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
                })

            app_logger.info(f"Apollo search for '{query}' returned {len(results)} results")
            return results

        except Exception as e:
            app_logger.warning(f"Apollo search failed for '{query}': {e}")
            return []

    async def select_apollo_company(self, apollo_id: str, domain: str) -> Dict[str, Any]:
        """
        Select an Apollo search result, enrich it, and save to local DB.

        Args:
            apollo_id: Apollo organization ID from search results
            domain: Company domain (e.g., 'stripe.com')

        Returns:
            Saved company data with 'source': 'local'

        Raises:
            ValidationException: If apollo_id or domain missing
            SystemOperationException: If Apollo API fails
        """
        from datetime import datetime

        from melting.connectors.apollo_client import apollo_client
        from melting.core.dao import companies_dao

        if not apollo_id or not apollo_id.strip():
            raise ValidationException("Apollo ID is required")
        if not domain or not domain.strip():
            raise ValidationException("Domain is required")

        domain = domain.strip().lower()

        # Check if company already exists by domain
        existing = await companies_dao.get_by_domain(domain)
        if existing:
            app_logger.info(f"Company already exists for domain {domain}: {existing.id}")
            result = existing.model_dump()
            result["source"] = "local"
            return result

        # Enrich from Apollo (free - no credit tracking)
        app_logger.info(f"Enriching company from Apollo: {domain}")
        apollo_data = await apollo_client.enrich_organization(domain)
        organization = apollo_data.get("organization", {})

        # Build location from Apollo data
        location_parts = []
        if organization.get("city"):
            location_parts.append(organization["city"])
        if organization.get("state"):
            location_parts.append(organization["state"])
        if organization.get("country"):
            location_parts.append(organization["country"])

        # Build basic company data for create (matching DAO's create method fields)
        company_data = {
            "name": organization.get("name", domain),
            "domain": domain,
            "website": organization.get("website_url"),
            "industry": organization.get("industry"),
            "description": organization.get("short_description"),
            "company_size": str(organization.get("estimated_num_employees")) if organization.get("estimated_num_employees") else None,
            "location": ", ".join(location_parts) if location_parts else None,
            "logo_url": organization.get("logo_url"),
        }

        # Remove None values
        company_data = {k: v for k, v in company_data.items() if v is not None}

        # Create company in DB (passing dict, not kwargs)
        company = await companies_dao.create(company_data)
        app_logger.info(f"Created company from Apollo: {company.name} (ID: {company.id})")

        # Update with Apollo-specific fields that aren't in create method
        apollo_fields = {
            "apollo_organization_id": organization.get("id") or apollo_id,
            "revenue": organization.get("estimated_annual_revenue"),
            "funding_stage": organization.get("funding_stage"),
            "funding_total": organization.get("total_funding"),
            "technologies": organization.get("technologies", []),
            "enriched_at": datetime.now(),
        }
        # Remove None values
        apollo_fields = {k: v for k, v in apollo_fields.items() if v is not None}

        if apollo_fields:
            company = await companies_dao.update(company.id, apollo_fields)

        result = company.model_dump()
        result["source"] = "local"
        return result

    async def list_companies(self, limit: int = 100, offset: int = 0) -> List[Dict[str, Any]]:
        """List all companies with pagination"""
        from melting.core.dao import companies_dao

        companies = await companies_dao.list_all(limit=limit, offset=offset)
        return [c.model_dump() for c in companies]

    async def update_job_board_urls(
        self,
        company_id: str,
        greenhouse_url: Optional[str] = None,
        lever_url: Optional[str] = None,
        ashby_url: Optional[str] = None,
        careers_page_url: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Update company's job board URLs.

        Args:
            company_id: Company ID
            greenhouse_url: Greenhouse job board URL
            lever_url: Lever job board URL
            ashby_url: Ashby job board URL
            careers_page_url: Generic careers page URL

        Returns:
            Updated company data

        Raises:
            ValidationException: If company_id invalid
            ResourceNotFoundException: If company not found
        """
        from melting.core.dao import companies_dao

        if not company_id or not company_id.strip():
            raise ValidationException("Company ID is required")

        company = await companies_dao.get_by_id(company_id)
        if not company:
            raise ResourceNotFoundException("Company not found")

        # Build job_board_urls dict, only including non-None values
        job_board_urls = {}
        if greenhouse_url:
            job_board_urls["greenhouse"] = greenhouse_url
        if lever_url:
            job_board_urls["lever"] = lever_url
        if ashby_url:
            job_board_urls["ashby"] = ashby_url
        if careers_page_url:
            job_board_urls["careers_page"] = careers_page_url

        if job_board_urls:
            await companies_dao.update_job_board_urls(company_id, job_board_urls)
            app_logger.info(f"Updated job board URLs for company {company_id}: {list(job_board_urls.keys())}")

        updated = await companies_dao.get_by_id(company_id)
        return updated.model_dump()

    # ============================================
    # COMPANY TRACKING METHODS
    # ============================================

    async def track_company(
        self,
        user_id: str,
        company_id: str,
        status: str = "interested",
        notes: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Track a company for a user.

        Args:
            user_id: User ID
            company_id: Company ID
            status: Tracking status (interested, researching, not_interested)
            notes: Tracking notes

        Returns:
            User-company relationship dict
        """
        from melting.core.dao import companies_dao
        from melting.core.dao.user_relations_dao import user_relations_dao

        if not user_id or not user_id.strip():
            raise ValidationException("User ID is required")

        if not company_id or not company_id.strip():
            raise ValidationException("Company ID is required")

        # Verify company exists
        company = await companies_dao.get_by_id(company_id)
        if not company:
            raise ResourceNotFoundException("Company not found")

        # Valid statuses
        valid_statuses = ["interested", "researching", "not_interested"]
        if status not in valid_statuses:
            raise ValidationException(f"Invalid status. Must be one of: {', '.join(valid_statuses)}")

        return await user_relations_dao.track_company(user_id, company_id, status, notes)

    async def untrack_company(self, user_id: str, company_id: str) -> bool:
        """Stop tracking a company"""
        from melting.core.dao.user_relations_dao import user_relations_dao

        if not user_id or not user_id.strip():
            raise ValidationException("User ID is required")

        if not company_id or not company_id.strip():
            raise ValidationException("Company ID is required")

        return await user_relations_dao.untrack_company(user_id, company_id)

    async def update_company_tracking(
        self,
        user_id: str,
        company_id: str,
        status: Optional[str] = None,
        notes: Optional[str] = None
    ) -> Dict[str, Any]:
        """Update company tracking status or notes"""
        from melting.core.dao.user_relations_dao import user_relations_dao

        if not user_id or not user_id.strip():
            raise ValidationException("User ID is required")

        if not company_id or not company_id.strip():
            raise ValidationException("Company ID is required")

        # Validate status if provided
        if status:
            valid_statuses = ["interested", "researching", "not_interested"]
            if status not in valid_statuses:
                raise ValidationException(f"Invalid status. Must be one of: {', '.join(valid_statuses)}")

        tracking = await user_relations_dao.update_company_tracking(user_id, company_id, status, notes)
        if not tracking:
            raise ResourceNotFoundException("Company tracking not found")

        return tracking

    async def get_tracked_companies(self, user_id: str, status: Optional[str] = None) -> List[Dict[str, Any]]:
        """Get all companies user is tracking"""
        from melting.core.dao.user_relations_dao import user_relations_dao

        if not user_id or not user_id.strip():
            raise ValidationException("User ID is required")

        return await user_relations_dao.get_user_companies(user_id, status)

    async def get_company_tracking_status(self, user_id: str, company_id: str) -> Optional[Dict[str, Any]]:
        """Get tracking status for a specific company"""
        from melting.core.dao.user_relations_dao import user_relations_dao

        if not user_id or not user_id.strip():
            raise ValidationException("User ID is required")

        if not company_id or not company_id.strip():
            raise ValidationException("Company ID is required")

        return await user_relations_dao.get_company_tracking(user_id, company_id)

    # ============================================
    # APOLLO.IO INTEGRATION METHODS
    # ============================================

    async def enrich_from_apollo(self, company_id: str, user_id: str) -> Dict[str, Any]:
        """
        Enrich company with Apollo data (uses 1 credit).

        Args:
            company_id: Company ID
            user_id: User making the request

        Returns:
            Enriched company data

        Raises:
            ValidationException: If company not found or no domain, or insufficient credits
            SystemOperationException: If Apollo API fails
        """
        from datetime import datetime

        from melting.connectors.apollo_client import apollo_client
        from melting.core.dao import companies_dao

        # Validate inputs
        if not company_id or not company_id.strip():
            raise ValidationException("Company ID is required")

        if not user_id or not user_id.strip():
            raise ValidationException("User ID is required")

        # Get company
        company = await companies_dao.get_by_id(company_id)
        if not company:
            raise ResourceNotFoundException("Company not found")

        if not company.domain:
            raise ValidationException("Company must have domain for Apollo enrichment")

        # Get Apollo data (free - no credit tracking)
        apollo_data = await apollo_client.enrich_organization(
            domain=company.domain
        )

        # Transform Apollo data to our model
        organization = apollo_data.get("organization", {})

        update_data = {
            "apollo_organization_id": organization.get("id"),
            "revenue": organization.get("estimated_annual_revenue"),
            "funding_stage": organization.get("funding_stage"),
            "funding_total": organization.get("total_funding"),
            "phone": organization.get("phone"),
            "technologies": organization.get("technologies", []),
            "enriched_at": datetime.now()
        }

        # Also update basic fields if they're better
        if organization.get("industry") and not company.industry:
            update_data["industry"] = organization.get("industry")

        if organization.get("estimated_num_employees"):
            update_data["company_size"] = str(organization.get("estimated_num_employees"))

        # Format location from Apollo data
        location_parts = []
        if organization.get("city"):
            location_parts.append(organization["city"])
        if organization.get("state"):
            location_parts.append(organization["state"])
        if organization.get("country"):
            location_parts.append(organization["country"])

        if location_parts and not company.location:
            update_data["location"] = ", ".join(location_parts)

        # Update company
        updated = await companies_dao.update(company_id, update_data)

        app_logger.info(f"Enriched company {company.name} with Apollo data (user={user_id})")

        return updated.model_dump()

    async def fetch_apollo_jobs(self, company_id: str, user_id: str) -> List[Dict[str, Any]]:
        """
        Fetch job postings from Apollo for a company (uses 1 credit).

        Args:
            company_id: Company ID
            user_id: User making the request

        Returns:
            List of created/updated job records

        Raises:
            ValidationException: If company not enriched with Apollo or insufficient credits
            SystemOperationException: If Apollo API fails
        """
        from melting.connectors.apollo_client import apollo_client
        from melting.core.dao import companies_dao

        # Validate inputs
        if not company_id or not company_id.strip():
            raise ValidationException("Company ID is required")

        if not user_id or not user_id.strip():
            raise ValidationException("User ID is required")

        # Get company
        company = await companies_dao.get_by_id(company_id)
        if not company:
            raise ResourceNotFoundException("Company not found")

        apollo_org_id = company.apollo_organization_id
        if not apollo_org_id:
            raise ValidationException("Company must be enriched with Apollo first")

        # Fetch jobs from Apollo
        postings = await apollo_client.get_organization_job_postings(
            organization_id=apollo_org_id,
            user_id=user_id
        )

        # Create jobs via job_manager (handles deduplication)
        created_jobs = []
        for posting in postings:
            job_data = self._transform_apollo_job(posting, company_id)

            # Use job_manager to create or update (handles deduplication)
            from melting.core.jobs.job_manager import job_manager as jm
            job = await jm.create_or_update_job(job_data)
            created_jobs.append(job)

        app_logger.info(f"Fetched {len(created_jobs)} jobs from Apollo for company {company.name} (user={user_id})")

        return created_jobs

    def _transform_apollo_job(self, posting: Dict[str, Any], company_id: str) -> Dict[str, Any]:
        """Transform Apollo job posting to our job model"""
        return {
            "company_id": company_id,
            "title": posting.get("title"),
            "location": posting.get("location"),
            "description": posting.get("description"),
            "application_url": posting.get("url"),
            "posted_date": posting.get("posted_at"),
            "scraper_source": "apollo",
            "external_id": posting.get("id"),
            "scraper_metadata": posting
        }


# Global singleton instance
company_manager = CompanyManager()


def get_company_manager() -> CompanyManager:
    """Get the company manager singleton"""
    return company_manager
