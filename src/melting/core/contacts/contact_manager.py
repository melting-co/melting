"""Business logic for managing contacts"""
from datetime import datetime
from typing import Any, Dict, List, Optional

from melting.core.exceptions import ResourceNotFoundException, ValidationException


class ContactManager:
    """Manager for contact business logic"""

    async def create_contact(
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

        Raises:
            ValidationException: If validation fails or duplicates found
        """
        from melting.core.dao.companies_dao import companies_dao
        from melting.core.dao.contacts_dao import contacts_dao

        # Validation
        if not first_name or not first_name.strip():
            raise ValidationException("First name is required")

        if not last_name or not last_name.strip():
            raise ValidationException("Last name is required")

        # Validate company_id if provided
        if company_id:
            company = await companies_dao.get_by_id(company_id)
            if not company:
                raise ValidationException("Invalid company ID")

        # Check for duplicates by email
        if email:
            existing = await contacts_dao.get_by_email(email)
            if existing:
                raise ValidationException(f"Contact with email {email} already exists")

        # Check for duplicates by LinkedIn URL
        if linkedin_url:
            existing = await contacts_dao.get_by_linkedin_url(linkedin_url)
            if existing:
                raise ValidationException(f"Contact with LinkedIn URL {linkedin_url} already exists")

        # Create contact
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

    async def get_contact(self, contact_id: str) -> Dict[str, Any]:
        """Get contact by ID"""
        from melting.core.dao.contacts_dao import contacts_dao

        if not contact_id or not contact_id.strip():
            raise ValidationException("Contact ID is required")

        contact = await contacts_dao.get_by_id(contact_id)
        if not contact:
            raise ResourceNotFoundException("Contact not found")

        return contact

    async def search_contacts(
        self,
        name: Optional[str] = None,
        company_id: Optional[str] = None,
        source: Optional[str] = None,
        limit: int = 100,
        offset: int = 0
    ) -> Dict[str, Any]:
        """Search contacts with filters"""
        from melting.core.dao.contacts_dao import contacts_dao

        contacts = await contacts_dao.search_contacts(
            name=name,
            company_id=company_id,
            source=source,
            limit=limit,
            offset=offset
        )

        return {
            "contacts": contacts,
            "count": len(contacts),
            "limit": limit,
            "offset": offset
        }

    async def get_company_contacts(self, company_id: str) -> List[Dict[str, Any]]:
        """Get all contacts at a specific company"""
        from melting.core.dao.contacts_dao import contacts_dao

        if not company_id or not company_id.strip():
            raise ValidationException("Company ID is required")

        contacts = await contacts_dao.get_contacts_by_company(company_id)
        return contacts

    async def update_contact(self, contact_id: str, **updates) -> Dict[str, Any]:
        """Update contact with validation"""
        from melting.core.dao.companies_dao import companies_dao
        from melting.core.dao.contacts_dao import contacts_dao

        if not contact_id or not contact_id.strip():
            raise ValidationException("Contact ID is required")

        # Verify contact exists
        existing = await contacts_dao.get_by_id(contact_id)
        if not existing:
            raise ResourceNotFoundException("Contact not found")

        # Validate company_id if being updated
        if "company_id" in updates and updates["company_id"]:
            company = await companies_dao.get_by_id(updates["company_id"])
            if not company:
                raise ValidationException("Invalid company ID")

        # Check email uniqueness if being updated
        if "email" in updates and updates["email"]:
            email_conflict = await contacts_dao.get_by_email(updates["email"])
            if email_conflict and email_conflict["id"] != contact_id:
                raise ValidationException(f"Contact with email {updates['email']} already exists")

        # Check LinkedIn URL uniqueness if being updated
        if "linkedin_url" in updates and updates["linkedin_url"]:
            linkedin_conflict = await contacts_dao.get_by_linkedin_url(updates["linkedin_url"])
            if linkedin_conflict and linkedin_conflict["id"] != contact_id:
                raise ValidationException(f"Contact with LinkedIn URL {updates['linkedin_url']} already exists")

        # Update contact
        contact = await contacts_dao.update_contact(contact_id, updates)
        if not contact:
            raise ResourceNotFoundException("Contact not found")

        return contact

    async def delete_contact(self, contact_id: str) -> bool:
        """Delete a contact"""
        from melting.core.dao.contacts_dao import contacts_dao

        if not contact_id or not contact_id.strip():
            raise ValidationException("Contact ID is required")

        deleted = await contacts_dao.delete_contact(contact_id)
        if not deleted:
            raise ResourceNotFoundException("Contact not found")

        return deleted

    # ============================================
    # CONTACT TRACKING METHODS
    # ============================================

    async def track_contact(
        self,
        user_id: str,
        contact_id: str,
        status: str = "researching",
        notes: Optional[str] = None,
        last_contact_date: Optional[datetime] = None,
        next_followup_date: Optional[datetime] = None
    ) -> Dict[str, Any]:
        """
        Track a contact for a user.

        Args:
            user_id: User ID
            contact_id: Contact ID
            status: Tracking status (researching, outreach_sent, responded, lead, not_interested)
            notes: Tracking notes
            last_contact_date: When user last contacted this person
            next_followup_date: Planned next followup date

        Returns:
            User-contact relationship dict
        """
        from melting.core.dao.contacts_dao import contacts_dao
        from melting.core.dao.user_relations_dao import user_relations_dao

        if not user_id or not user_id.strip():
            raise ValidationException("User ID is required")

        if not contact_id or not contact_id.strip():
            raise ValidationException("Contact ID is required")

        # Verify contact exists
        contact = await contacts_dao.get_by_id(contact_id)
        if not contact:
            raise ResourceNotFoundException("Contact not found")

        # Valid statuses
        valid_statuses = ["researching", "outreach_sent", "responded", "lead", "not_interested"]
        if status not in valid_statuses:
            raise ValidationException(f"Invalid status. Must be one of: {', '.join(valid_statuses)}")

        return await user_relations_dao.track_contact(
            user_id=user_id,
            contact_id=contact_id,
            status=status,
            notes=notes,
            last_contact_date=last_contact_date,
            next_followup_date=next_followup_date
        )

    async def untrack_contact(self, user_id: str, contact_id: str) -> bool:
        """Stop tracking a contact"""
        from melting.core.dao.user_relations_dao import user_relations_dao

        if not user_id or not user_id.strip():
            raise ValidationException("User ID is required")

        if not contact_id or not contact_id.strip():
            raise ValidationException("Contact ID is required")

        return await user_relations_dao.untrack_contact(user_id, contact_id)

    async def update_contact_tracking(
        self,
        user_id: str,
        contact_id: str,
        status: Optional[str] = None,
        notes: Optional[str] = None,
        last_contact_date: Optional[datetime] = None,
        next_followup_date: Optional[datetime] = None
    ) -> Dict[str, Any]:
        """Update contact tracking status or metadata"""
        from melting.core.dao.user_relations_dao import user_relations_dao

        if not user_id or not user_id.strip():
            raise ValidationException("User ID is required")

        if not contact_id or not contact_id.strip():
            raise ValidationException("Contact ID is required")

        # Validate status if provided
        if status:
            valid_statuses = ["researching", "outreach_sent", "responded", "lead", "not_interested"]
            if status not in valid_statuses:
                raise ValidationException(f"Invalid status. Must be one of: {', '.join(valid_statuses)}")

        tracking = await user_relations_dao.update_contact_tracking(
            user_id=user_id,
            contact_id=contact_id,
            status=status,
            notes=notes,
            last_contact_date=last_contact_date,
            next_followup_date=next_followup_date
        )

        if not tracking:
            raise ResourceNotFoundException("Contact tracking not found")

        return tracking

    async def record_contact_outreach(self, user_id: str, contact_id: str, notes: Optional[str] = None) -> Dict[str, Any]:
        """Record that user sent outreach to a contact"""
        return await self.update_contact_tracking(
            user_id=user_id,
            contact_id=contact_id,
            status="outreach_sent",
            last_contact_date=datetime.now(),
            notes=notes
        )

    async def schedule_followup(self, user_id: str, contact_id: str, followup_date: datetime, notes: Optional[str] = None) -> Dict[str, Any]:
        """Schedule next followup with a contact"""
        return await self.update_contact_tracking(
            user_id=user_id,
            contact_id=contact_id,
            next_followup_date=followup_date,
            notes=notes
        )

    async def get_tracked_contacts(self, user_id: str, status: Optional[str] = None) -> List[Dict[str, Any]]:
        """Get all contacts user is tracking"""
        from melting.core.dao.user_relations_dao import user_relations_dao

        if not user_id or not user_id.strip():
            raise ValidationException("User ID is required")

        return await user_relations_dao.get_user_contacts(user_id, status)

    async def get_contacts_needing_followup(self, user_id: str) -> List[Dict[str, Any]]:
        """Get contacts with upcoming or overdue followup dates"""
        from melting.core.dao.user_relations_dao import user_relations_dao

        if not user_id or not user_id.strip():
            raise ValidationException("User ID is required")

        return await user_relations_dao.get_contacts_needing_followup(user_id)

    # ============================================
    # APOLLO.IO INTEGRATION METHODS
    # ============================================

    async def search_apollo_people(
        self,
        user_id: str,
        organization_ids: Optional[List[str]] = None,
        person_titles: Optional[List[str]] = None,
        person_locations: Optional[List[str]] = None,
        page: int = 1,
        per_page: int = 25
    ) -> Dict[str, Any]:
        """
        Search people in Apollo database (FREE - no credits).

        Returns basic info only (no emails/phones).
        Use enrich_contact_from_apollo() or create_contact_from_apollo() to get contact details.

        Args:
            user_id: User making the request
            organization_ids: Filter by Apollo organization IDs
            person_titles: Filter by job titles
            person_locations: Filter by locations
            page: Page number
            per_page: Results per page (max 100)

        Returns:
            {
                "people": [...],
                "pagination": {...}
            }

        Raises:
            ValidationException: If user_id missing
            SystemOperationException: If Apollo API fails
        """
        from melting.connectors.apollo_client import apollo_client

        if not user_id or not user_id.strip():
            raise ValidationException("User ID is required")

        results = await apollo_client.search_people(
            organization_ids=organization_ids,
            person_titles=person_titles,
            person_locations=person_locations,
            page=page,
            per_page=per_page
        )

        return results

    async def enrich_contact_from_apollo(
        self,
        contact_id: str,
        user_id: str,
        reveal_personal_emails: bool = False,
        reveal_phone_number: bool = False
    ) -> Dict[str, Any]:
        """
        Enrich existing contact with Apollo data (uses 1 credit).

        Args:
            contact_id: Contact ID
            user_id: User making the request
            reveal_personal_emails: Include personal email addresses
            reveal_phone_number: Include phone numbers

        Returns:
            Enriched contact data

        Raises:
            ValidationException: If contact not found or insufficient credits
            SystemOperationException: If Apollo API fails
        """
        from melting.connectors.apollo_client import apollo_client
        from melting.core.dao.companies_dao import companies_dao
        from melting.core.dao.contacts_dao import contacts_dao

        if not contact_id or not contact_id.strip():
            raise ValidationException("Contact ID is required")

        if not user_id or not user_id.strip():
            raise ValidationException("User ID is required")

        # Get contact
        contact = await contacts_dao.get_by_id(contact_id)
        if not contact:
            raise ResourceNotFoundException("Contact not found")

        # Prepare identifiers for Apollo
        identifiers = {}
        if contact.get('email'):
            identifiers['email'] = contact['email']
        if contact.get('first_name'):
            identifiers['first_name'] = contact['first_name']
        if contact.get('last_name'):
            identifiers['last_name'] = contact['last_name']

        # Get company domain if available
        if contact.get('company_id'):
            company = await companies_dao.get_by_id(contact['company_id'])
            if company and company.domain:
                identifiers['domain'] = company.domain

        # Enrich from Apollo (uses 1 credit)
        apollo_data = await apollo_client.enrich_person(
            user_id=user_id,
            reveal_personal_emails=reveal_personal_emails,
            reveal_phone_number=reveal_phone_number,
            **identifiers
        )

        # Transform and update contact
        update_data = {}

        # Update email if we got one and don't have one
        if apollo_data.get('email'):
            update_data['email'] = apollo_data['email']

        # Update phone if we got one
        if apollo_data.get('phone_numbers'):
            update_data['phone'] = apollo_data['phone_numbers'][0]

        # Update other fields if not already set
        if apollo_data.get('title'):
            update_data['title'] = apollo_data['title']

        if apollo_data.get('linkedin_url'):
            update_data['linkedin_url'] = apollo_data['linkedin_url']

        # Format location
        location_parts = []
        if apollo_data.get('city'):
            location_parts.append(apollo_data['city'])
        if apollo_data.get('state'):
            location_parts.append(apollo_data['state'])
        if apollo_data.get('country'):
            location_parts.append(apollo_data['country'])

        if location_parts:
            update_data['location'] = ", ".join(location_parts)

        # Update source metadata
        source_metadata = contact.get('source_metadata', {})
        source_metadata['apollo_person_id'] = apollo_data.get('id')
        source_metadata['enriched_at'] = datetime.now().isoformat()
        update_data['source_metadata'] = source_metadata

        # Update contact
        updated = await contacts_dao.update_contact(contact_id, update_data)

        return updated

    async def create_contact_from_apollo(
        self,
        apollo_person_id: str,
        user_id: str,
        company_id: Optional[str] = None,
        first_name: Optional[str] = None,
        last_name: Optional[str] = None,
        domain: Optional[str] = None,
        reveal_personal_emails: bool = False,
        reveal_phone_number: bool = False
    ) -> Dict[str, Any]:
        """
        Create contact from Apollo person ID (uses 1 credit).

        Use case: User searches people, selects one, creates contact.

        Args:
            apollo_person_id: Apollo person ID (from search results)
            user_id: User making the request
            company_id: Associate with this company
            first_name: Person's first name (from search results, helps Apollo match)
            last_name: Person's last name (from search results, helps Apollo match)
            domain: Company domain (from search results, helps Apollo match)
            reveal_personal_emails: Include personal email addresses
            reveal_phone_number: Include phone numbers (requires webhook support)

        Returns:
            Created contact data

        Raises:
            ValidationException: If insufficient credits or validation fails
            SystemOperationException: If Apollo API fails
        """
        from melting.connectors.apollo_client import apollo_client

        if not apollo_person_id or not apollo_person_id.strip():
            raise ValidationException("Apollo person ID is required")

        if not user_id or not user_id.strip():
            raise ValidationException("User ID is required")

        # Enrich person from Apollo (uses 1 credit)
        # Pass identifying fields to help Apollo match the person
        apollo_data = await apollo_client.enrich_person(
            user_id=user_id,
            person_id=apollo_person_id,
            first_name=first_name,
            last_name=last_name,
            domain=domain,
            reveal_personal_emails=reveal_personal_emails,
            reveal_phone_number=reveal_phone_number
        )

        # Extract phone number
        phone = None
        if apollo_data.get('phone_numbers'):
            phone = apollo_data['phone_numbers'][0]

        # Format location
        location_parts = []
        if apollo_data.get('city'):
            location_parts.append(apollo_data['city'])
        if apollo_data.get('state'):
            location_parts.append(apollo_data['state'])
        if apollo_data.get('country'):
            location_parts.append(apollo_data['country'])

        location = ", ".join(location_parts) if location_parts else None

        # Create contact via normal flow
        contact = await self.create_contact(
            first_name=apollo_data.get('first_name'),
            last_name=apollo_data.get('last_name'),
            email=apollo_data.get('email'),
            phone=phone,
            title=apollo_data.get('title'),
            company_id=company_id,
            linkedin_url=apollo_data.get('linkedin_url'),
            location=location,
            source="apollo",
            source_metadata={
                "apollo_person_id": apollo_person_id,
                "enriched_at": datetime.now().isoformat()
            }
        )

        return contact


# Singleton instance
contact_manager = ContactManager()
