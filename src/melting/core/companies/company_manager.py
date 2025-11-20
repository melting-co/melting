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
        from melting.core.dao import companies_dao
        from urllib.parse import urlparse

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
        from melting.core.dao.user_relations_dao import user_relations_dao
        from melting.core.dao import companies_dao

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


# Global singleton instance
company_manager = CompanyManager()


def get_company_manager() -> CompanyManager:
    """Get the company manager singleton"""
    return company_manager
