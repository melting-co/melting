"""Business logic for managing companies"""
from typing import Optional, List, Dict, Any
from melting.core.exceptions import ValidationException, ResourceNotFoundException


class CompanyManager:
    """Manager for company business logic"""

    async def get_company(self, company_id: str) -> Dict[str, Any]:
        """Get company by ID"""
        from melting.core.companies.companies_dao import companies_dao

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
        **kwargs
    ) -> Dict[str, Any]:
        """Create new company"""
        from melting.core.companies.companies_dao import companies_dao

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
        return company.model_dump()

    async def search_companies(self, query: str, limit: int = 100) -> List[Dict[str, Any]]:
        """Search companies by name"""
        from melting.core.companies.companies_dao import companies_dao

        if not query or not query.strip():
            raise ValidationException("Search query is required")

        companies = await companies_dao.search(query.strip(), limit=limit)
        return [c.model_dump() for c in companies]

    async def list_companies(self, limit: int = 100, offset: int = 0) -> List[Dict[str, Any]]:
        """List all companies with pagination"""
        from melting.core.companies.companies_dao import companies_dao

        companies = await companies_dao.list_all(limit=limit, offset=offset)
        return [c.model_dump() for c in companies]


# Global singleton instance
company_manager = CompanyManager()


def get_company_manager() -> CompanyManager:
    """Get the company manager singleton"""
    return company_manager
