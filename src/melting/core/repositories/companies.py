"""Companies repository - CRUD operations for company entities"""

from typing import Any, Dict, List, Optional

from melting.core.exceptions import (
    ResourceNotFoundException,
    ValidationException,
)
from melting.core.infrastructure.logging import app_logger


class CompanyRepository:
    """Repository for company entity CRUD operations.

    Contains:
    - Create/read/update/delete operations
    - Input validation
    - Local database search

    Does NOT contain:
    - Apollo API calls (enrichment, search fallback)
    - Job board URL discovery
    - User-specific tracking state
    """

    async def get(self, company_id: str) -> Dict[str, Any]:
        """
        Fetch company by ID.

        Args:
            company_id: Company UUID

        Returns:
            Company data dict
        """
        from melting.core.dao import companies_dao

        if not company_id or not company_id.strip():
            raise ValidationException("Company ID is required")

        company = await companies_dao.get_by_id(company_id)
        if not company:
            raise ResourceNotFoundException("Company not found")

        return company.model_dump()

    async def get_by_domain(self, domain: str) -> Optional[Dict[str, Any]]:
        """
        Fetch company by domain.

        Args:
            domain: Company domain (e.g., 'stripe.com')

        Returns:
            Company data dict or None if not found
        """
        from melting.core.dao import companies_dao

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
        **kwargs
    ) -> Dict[str, Any]:
        """
        Create a new company.

        Note: Job board URL discovery happens later when finding jobs,
        not during company creation (for performance).

        Args:
            name: Company name
            website: Company website
            career_page_url: Career page URL
            **kwargs: Additional fields (domain, description, industry, etc.)

        Returns:
            Company data dict
        """
        from melting.core.dao import companies_dao

        if not name or not name.strip():
            raise ValidationException("Company name is required")

        existing = await companies_dao.get_by_name(name)
        if existing:
            raise ValidationException(f"Company with name '{name}' already exists")

        data = {
            "name": name.strip(),
            "website": website,
            "career_page_url": career_page_url,
            **kwargs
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
        """
        from melting.core.dao import companies_dao

        if not company_id or not company_id.strip():
            raise ValidationException("Company ID is required")

        company = await companies_dao.update(company_id, data)
        if not company:
            raise ResourceNotFoundException("Company not found")

        return company.model_dump()

    async def search(self, query: str, limit: int = 20) -> List[Dict[str, Any]]:
        """
        Search companies by name in local database.

        This is a local-only search. For Apollo fallback, use CompanyManager.

        Args:
            query: Company name to search
            limit: Maximum number of results

        Returns:
            List of companies with 'source': 'local'
        """
        from melting.core.dao import companies_dao

        if not query or not query.strip():
            raise ValidationException("Search query is required")

        query = query.strip()

        companies = await companies_dao.search(query, limit=limit)

        results = []
        for c in companies:
            company_dict = c.model_dump()
            company_dict["source"] = "local"
            results.append(company_dict)

        app_logger.info(f"Local search '{query}' found {len(results)} results")
        return results

    async def list_all(self, limit: int = 100, offset: int = 0) -> List[Dict[str, Any]]:
        """
        List companies with pagination.

        Args:
            limit: Maximum results (default 100)
            offset: Pagination offset

        Returns:
            List of company dicts
        """
        from melting.core.dao import companies_dao

        companies = await companies_dao.list_all(limit=limit, offset=offset)
        return [c.model_dump() for c in companies]

    # =========================================================================
    # Career Page Scrape Status Queries
    # =========================================================================

    async def get_by_job_scrape_status(self, status: str) -> List[Dict[str, Any]]:
        """
        Get companies by job_scrape_status.

        Args:
            status: Status to filter by ('pending', 'processing', 'complete', 'complete_no_jobs', 'failed')

        Returns:
            List of company dicts
        """
        from melting.core.dao import companies_dao
        return await companies_dao.get_by_job_scrape_status(status)

    async def get_pending_career_scrapes(self) -> List[Dict[str, Any]]:
        """Get companies pending career page scrape."""
        return await self.get_by_job_scrape_status('pending')

    async def get_failed_career_scrapes(self) -> List[Dict[str, Any]]:
        """Get companies that failed career page scraping."""
        return await self.get_by_job_scrape_status('failed')

    async def get_no_jobs_career_scrapes(self) -> List[Dict[str, Any]]:
        """Get companies where scrape succeeded but found 0 jobs."""
        return await self.get_by_job_scrape_status('complete_no_jobs')


# Singleton instance
company_repository = CompanyRepository()


def get_company_repository() -> CompanyRepository:
    """Get the company repository singleton"""
    return company_repository
