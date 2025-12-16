"""Contacts repository - CRUD operations for contact entities"""

from datetime import datetime
from typing import Any, Dict, List, Optional

from melting.core.exceptions import (
    ResourceNotFoundException,
    ValidationException,
)
from melting.core.infrastructure.logging import app_logger


class ContactRepository:
    """Repository for contact entity CRUD operations.

    Contains:
    - Create/read/update/delete operations
    - Input validation and duplicate checking
    - Search/filter operations

    Does NOT contain:
    - Apollo API calls (people search, enrichment)
    - User-specific tracking state
    - Workflow orchestration
    """

    async def get(self, contact_id: str) -> Dict[str, Any]:
        """
        Fetch contact by ID.

        Args:
            contact_id: Contact UUID

        Returns:
            Contact data dict
        """
        from melting.core.dao.contacts_dao import contacts_dao

        if not contact_id or not contact_id.strip():
            raise ValidationException("Contact ID is required")

        contact = await contacts_dao.get_by_id(contact_id)
        if not contact:
            raise ResourceNotFoundException("Contact not found")

        return contact

    async def create(
        self,
        first_name: str,
        last_name: str,
        email: Optional[str] = None,
        phone: Optional[str] = None,
        title: Optional[str] = None,
        company_id: Optional[str] = None,
        linkedin_url: Optional[str] = None,
        source: Optional[str] = None,
        source_metadata: Optional[Dict[str, Any]] = None,
        location: Optional[str] = None,
        bio: Optional[str] = None,
        notes: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Create a new contact with validation and duplicate checking.

        Args:
            first_name: Contact's first name (required)
            last_name: Contact's last name (required)
            email: Email address
            phone: Phone number
            title: Job title
            company_id: Associated company ID
            linkedin_url: LinkedIn profile URL
            source: Source of contact (apollo, linkedin, manual, referral)
            source_metadata: Additional source-specific metadata
            location: Location/city
            bio: Bio/description
            notes: Internal notes

        Returns:
            Created contact dict
        """
        from melting.core.dao.companies_dao import companies_dao
        from melting.core.dao.contacts_dao import contacts_dao

        if not first_name or not first_name.strip():
            raise ValidationException("First name is required")

        if not last_name or not last_name.strip():
            raise ValidationException("Last name is required")

        if company_id:
            company = await companies_dao.get_by_id(company_id)
            if not company:
                raise ValidationException("Invalid company ID")

        if email:
            existing = await contacts_dao.get_by_email(email)
            if existing:
                raise ValidationException(f"Contact with email {email} already exists")

        if linkedin_url:
            existing = await contacts_dao.get_by_linkedin_url(linkedin_url)
            if existing:
                raise ValidationException(f"Contact with LinkedIn URL {linkedin_url} already exists")

        data = {
            "first_name": first_name.strip(),
            "last_name": last_name.strip(),
            "email": email,
            "phone": phone,
            "title": title,
            "company_id": company_id,
            "linkedin_url": linkedin_url,
            "source": source,
            "source_metadata": source_metadata or {},
            "location": location,
            "bio": bio,
            "notes": notes
        }

        contact = await contacts_dao.create_contact(data)
        return contact

    async def update(self, contact_id: str, **updates) -> Dict[str, Any]:
        """
        Update contact with validation.

        Args:
            contact_id: Contact UUID
            **updates: Fields to update

        Returns:
            Updated contact dict
        """
        from melting.core.dao.companies_dao import companies_dao
        from melting.core.dao.contacts_dao import contacts_dao

        if not contact_id or not contact_id.strip():
            raise ValidationException("Contact ID is required")

        existing = await contacts_dao.get_by_id(contact_id)
        if not existing:
            raise ResourceNotFoundException("Contact not found")

        if "company_id" in updates and updates["company_id"]:
            company = await companies_dao.get_by_id(updates["company_id"])
            if not company:
                raise ValidationException("Invalid company ID")

        if "email" in updates and updates["email"]:
            email_conflict = await contacts_dao.get_by_email(updates["email"])
            if email_conflict and email_conflict["id"] != contact_id:
                raise ValidationException(f"Contact with email {updates['email']} already exists")

        if "linkedin_url" in updates and updates["linkedin_url"]:
            linkedin_conflict = await contacts_dao.get_by_linkedin_url(updates["linkedin_url"])
            if linkedin_conflict and linkedin_conflict["id"] != contact_id:
                raise ValidationException(f"Contact with LinkedIn URL {updates['linkedin_url']} already exists")

        contact = await contacts_dao.update_contact(contact_id, updates)
        if not contact:
            raise ResourceNotFoundException("Contact not found")

        return contact

    async def delete(self, contact_id: str) -> bool:
        """
        Delete a contact.

        Args:
            contact_id: Contact UUID

        Returns:
            True if deleted
        """
        from melting.core.dao.contacts_dao import contacts_dao

        if not contact_id or not contact_id.strip():
            raise ValidationException("Contact ID is required")

        deleted = await contacts_dao.delete_contact(contact_id)
        if not deleted:
            raise ResourceNotFoundException("Contact not found")

        return deleted

    async def search(
        self,
        name: Optional[str] = None,
        company_id: Optional[str] = None,
        source: Optional[str] = None,
        created_after: Optional[datetime] = None,
        limit: int = 100,
        offset: int = 0
    ) -> Dict[str, Any]:
        """
        Query contacts with optional filters.

        Args:
            name: Filter by name (partial match)
            company_id: Filter by company
            source: Filter by source
            created_after: Filter by creation timestamp
            limit: Maximum results
            offset: Pagination offset

        Returns:
            Dict with contacts list, count, limit, offset
        """
        from melting.core.dao.contacts_dao import contacts_dao

        contacts = await contacts_dao.search_contacts(
            name=name,
            company_id=company_id,
            source=source,
            created_after=created_after,
            limit=limit,
            offset=offset
        )

        return {
            "contacts": contacts,
            "count": len(contacts),
            "limit": limit,
            "offset": offset
        }

    async def get_by_company_with_tracking(
        self,
        company_id: str,
        user_id: str
    ) -> List[Dict[str, Any]]:
        """
        Get contacts at a company with user tracking status.

        Includes is_tracked and tracking_status fields in each contact.

        Args:
            company_id: Company UUID
            user_id: User UUID (for tracking status)

        Returns:
            List of contact dicts with tracking fields
        """
        from melting.core.dao.contacts_dao import contacts_dao

        if not company_id or not company_id.strip():
            raise ValidationException("Company ID is required")
        if not user_id or not user_id.strip():
            raise ValidationException("User ID is required")

        return await contacts_dao.get_contacts_by_company_with_tracking(company_id, user_id)

    async def search_with_criteria(
        self,
        user_id: str,
        company_id: str,
        criteria: List[Dict[str, Any]],
        limit: int = 10
    ) -> List[Dict[str, Any]]:
        """
        Search contacts with structured criteria for agent tool use.

        Args:
            user_id: User UUID
            company_id: Company UUID to search within
            criteria: List of search criteria dicts with:
                - field: 'name', 'title', 'location', or 'email'
                - value: search string
                - exclude: bool (optional, default False) for NOT conditions
            limit: Maximum results to return

        Returns:
            List of contact dicts with relevance scores
        """
        from melting.core.dao.contacts_dao import contacts_dao

        contacts = await contacts_dao.search_with_criteria(
            user_id=user_id,
            company_id=company_id,
            criteria=criteria,
            limit=limit
        )

        app_logger.info(
            f"Contact search - user: {user_id}, company: {company_id}, "
            f"criteria: {len(criteria)}, results: {len(contacts)}"
        )

        return contacts

    async def bulk_create(self, contacts_data: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Bulk create contacts.

        Used by discovery to insert multiple contacts efficiently.

        Args:
            contacts_data: List of contact dicts
        """
        from melting.core.dao.contacts_dao import contacts_dao

        if not contacts_data:
            return []

        return await contacts_dao.bulk_create_contacts(contacts_data)


# Singleton instance
contact_repository = ContactRepository()


def get_contact_repository() -> ContactRepository:
    """Get the contact repository singleton"""
    return contact_repository
