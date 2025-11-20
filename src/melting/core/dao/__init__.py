"""
Centralized Data Access Objects (DAOs)
All database access logic is centralized here following DataLinx patterns.

Export ONLY singleton instances, not classes.
"""

from .users_dao import users_dao
from .jobs_dao import jobs_dao
from .companies_dao import companies_dao
from .scraping_queue_dao import scraping_queue_dao
from .notifications_dao import notifications_dao
from .contacts_dao import contacts_dao
from .user_relations_dao import user_relations_dao

__all__ = [
    "users_dao",
    "jobs_dao",
    "companies_dao",
    "scraping_queue_dao",
    "notifications_dao",
    "contacts_dao",
    "user_relations_dao",
]
