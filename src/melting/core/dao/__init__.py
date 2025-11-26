"""
Centralized Data Access Objects (DAOs)
All database access logic is centralized here following DataLinx patterns.

Export ONLY singleton instances, not classes.
"""

from .agent_conversations_dao import agent_conversations_dao
from .companies_dao import companies_dao
from .contacts_dao import contacts_dao
from .jobs_dao import jobs_dao
from .notifications_dao import notifications_dao
from .scraping_queue_dao import scraping_queue_dao
from .user_relations_dao import user_relations_dao
from .users_dao import users_dao

__all__ = [
    "users_dao",
    "jobs_dao",
    "companies_dao",
    "scraping_queue_dao",
    "notifications_dao",
    "contacts_dao",
    "user_relations_dao",
    "agent_conversations_dao",
]
