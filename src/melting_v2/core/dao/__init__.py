"""Data Access Objects for database operations.

All DAOs are exported as singleton instances for easy import:
    from melting_v2.core.dao import users_dao, companies_dao
"""

from melting_v2.core.dao.admin_dao import admin_dao
from melting_v2.core.dao.api_usage_dao import api_usage_dao
from melting_v2.core.dao.companies_dao import companies_dao
from melting_v2.core.dao.company_tracking_dao import company_tracking_dao
from melting_v2.core.dao.contact_tracking_dao import contact_tracking_dao
from melting_v2.core.dao.job_tracking_dao import job_tracking_dao
from melting_v2.core.dao.outreach_messages_dao import outreach_messages_dao
from melting_v2.core.dao.outreach_templates_dao import outreach_templates_dao
from melting_v2.core.dao.users_dao import users_dao

__all__ = [
    "admin_dao",
    "api_usage_dao",
    "companies_dao",
    "company_tracking_dao",
    "contact_tracking_dao",
    "job_tracking_dao",
    "outreach_messages_dao",
    "outreach_templates_dao",
    "users_dao",
]
