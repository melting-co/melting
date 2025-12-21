"""
Centralized Data Access Objects (DAOs)
All database access logic is centralized here

Export ONLY singleton instances, not classes.
"""

from .agent_conversations_dao import agent_conversations_dao
from .applications_dao import applications_dao
from .companies_dao import companies_dao
from .contacts_dao import contacts_dao
from .intelligence_dao import intelligence_dao
from .jobs_dao import jobs_dao
from .notifications_dao import notifications_dao
from .pipeline_dao import pipeline_dao
from .scraping_dao import scraping_dao
from .users_dao import users_dao

__all__ = [
    "users_dao",
    "jobs_dao",
    "companies_dao",
    "scraping_dao",
    "notifications_dao",
    "intelligence_dao",
    "contacts_dao",
    "agent_conversations_dao",
    "applications_dao",
    "pipeline_dao",
]
