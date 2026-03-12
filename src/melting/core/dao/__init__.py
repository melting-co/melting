"""Data Access Objects for database operations.

All DAOs are exported as singleton instances for easy import:
    from melting.core.dao import users_dao, companies_dao
"""

from melting.core.dao.admin_dao import admin_dao
from melting.core.dao.api_usage_dao import api_usage_dao
from melting.core.dao.companies_dao import companies_dao
from melting.core.dao.company_tracking_dao import company_tracking_dao
from melting.core.dao.contact_tracking_dao import contact_tracking_dao
from melting.core.dao.interview_dao import interview_dao
from melting.core.dao.job_tracking_dao import job_tracking_dao
from melting.core.dao.outreach_messages_dao import outreach_messages_dao
from melting.core.dao.outreach_templates_dao import outreach_templates_dao
from melting.core.dao.tasks_dao import tasks_dao
from melting.core.dao.users_dao import users_dao

__all__ = [
    "admin_dao",
    "api_usage_dao",
    "companies_dao",
    "company_tracking_dao",
    "contact_tracking_dao",
    "interview_dao",
    "job_tracking_dao",
    "outreach_messages_dao",
    "outreach_templates_dao",
    "tasks_dao",
    "users_dao",
]
