"""Companies domain - company management"""
from melting.core.companies.company_manager import company_manager, get_company_manager
from melting.core.dao import companies_dao

__all__ = ["company_manager", "get_company_manager", "companies_dao"]
