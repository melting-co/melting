"""Business logic for managing companies"""
from typing import Optional, List, Dict, Any
from melting.core.exceptions import ValidationException, ResourceNotFoundException
from melting.core.common.logging import app_logger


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

    async def create_company(
        self,
        name: str,
        website: Optional[str] = None,
        career_page_url: Optional[str] = None,
        auto_discover_job_boards: bool = True,
        **kwargs
    ) -> Dict[str, Any]:
        """
        Create new company with optional job board URL discovery.

        Args:
            name: Company name
            website: Company website (helps with discovery)
            career_page_url: Career page URL
            auto_discover_job_boards: If True, use OpenAI to find job board URLs
            **kwargs: Additional company fields

        Returns:
            Dict with:
                - company: Company data
                - discovered_urls: Job board URLs found by OpenAI (if auto_discover_job_boards=True)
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

        # Auto-discover job board URLs using pattern matching + OpenAI fallback
        discovered_urls = None
        if auto_discover_job_boards:
            try:
                from melting.core.common.job_board_discovery import discover_job_boards

                discovery_result = await discover_job_boards(
                    company_name=name,
                    company_website=website,
                    use_openai_fallback=True
                )

                discovered_urls = discovery_result['urls']
                source = discovery_result['source']
                openai_used = discovery_result['api_calls_made']['openai']

                # Build JSONB object for storage
                job_board_urls = {}
                if discovered_urls.get('greenhouse_url'):
                    job_board_urls['greenhouse'] = discovered_urls['greenhouse_url']
                if discovered_urls.get('lever_url'):
                    job_board_urls['lever'] = discovered_urls['lever_url']
                if discovered_urls.get('ashby_url'):
                    job_board_urls['ashby'] = discovered_urls['ashby_url']
                if discovered_urls.get('careers_page_url'):
                    job_board_urls['careers_page'] = discovered_urls['careers_page_url']

                # Update company with discovered URLs
                if job_board_urls:
                    await companies_dao.update_job_board_urls(
                        company.id,
                        job_board_urls
                    )
                    app_logger.info(
                        f"Discovered job boards for {name} via {source}: {list(job_board_urls.keys())} "
                        f"(OpenAI used: {openai_used})"
                    )

                    # Refresh company object to include updated job_board_urls
                    company = await companies_dao.get_by_id(company.id)

            except Exception as e:
                # Don't fail company creation if job board discovery fails
                app_logger.warning(f"Job board discovery failed for {name}: {e}")

        return {
            'company': company.model_dump(),
            'discovered_urls': discovered_urls
        }

    async def search_companies(self, query: str, limit: int = 100) -> List[Dict[str, Any]]:
        """Search companies by name"""
        from melting.core.dao import companies_dao

        if not query or not query.strip():
            raise ValidationException("Search query is required")

        companies = await companies_dao.search(query.strip(), limit=limit)
        return [c.model_dump() for c in companies]

    async def list_companies(self, limit: int = 100, offset: int = 0) -> List[Dict[str, Any]]:
        """List all companies with pagination"""
        from melting.core.dao import companies_dao

        companies = await companies_dao.list_all(limit=limit, offset=offset)
        return [c.model_dump() for c in companies]


# Global singleton instance
company_manager = CompanyManager()


def get_company_manager() -> CompanyManager:
    """Get the company manager singleton"""
    return company_manager
