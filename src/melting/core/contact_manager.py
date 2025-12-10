"""Business logic for managing contacts"""
import asyncio
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

from melting.core.infrastructure.logging import app_logger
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
        """Get contact by ID."""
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
        created_after: Optional[datetime] = None,
        limit: int = 100,
        offset: int = 0
    ) -> Dict[str, Any]:
        """Search contacts with filters"""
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

    async def get_company_contacts(self, company_id: str) -> List[Dict[str, Any]]:
        """Get contacts at a company. Thin wrapper with validation for architectural consistency."""
        from melting.core.dao.contacts_dao import contacts_dao
        if not company_id or not company_id.strip():
            raise ValidationException("Company ID is required")
        return await contacts_dao.get_contacts_by_company(company_id)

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
        """Delete a contact."""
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
        """Stop tracking a contact."""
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
        """Get contacts user is tracking. Thin wrapper with validation for architectural consistency."""
        from melting.core.dao.user_relations_dao import user_relations_dao
        if not user_id or not user_id.strip():
            raise ValidationException("User ID is required")
        return await user_relations_dao.get_user_contacts(user_id, status)

    async def get_contacts_needing_followup(self, user_id: str) -> List[Dict[str, Any]]:
        """Get contacts needing followup."""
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
        source_metadata = contact['source_metadata']  # DB DEFAULT '{}'
        source_metadata['apollo_person_id'] = apollo_data.get('id')
        update_data['source_metadata'] = source_metadata

        # Set enriched_at timestamp (top-level field)
        update_data['enriched_at'] = datetime.utcnow()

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

    # ============================================
    # CONTACT DISCOVERY METHODS
    # ============================================

    CONTACTS_FRESHNESS_DAYS = 7
    CONTACTS_SEARCH_TIMEOUT = 60  # seconds
    MAX_ENRICH_BATCH = 10

    async def find_contacts_for_company(
        self,
        company_id: str,
        title_filter: Optional[str] = None,
        limit: int = 50
    ) -> Dict[str, Any]:
        """
        Find contacts at a company, discovering via Apollo if needed.

        Args:
            company_id: Company ID
            title_filter: Optional filter for job title (e.g., 'engineer', 'recruiter')
            limit: Max contacts to return

        Returns:
            Dict with contacts list, count, and metadata

        Raises:
            ValidationException: If company_id invalid
            ResourceNotFoundException: If company not found
        """
        from melting.connectors.apollo_client import apollo_client
        from melting.core.companies.company_manager import company_manager
        from melting.core.dao.companies_dao import companies_dao
        from melting.core.dao.contacts_dao import contacts_dao

        # 1. Validate company exists
        company = await company_manager.get_company(company_id)

        # 2. Check for fresh contacts (fast path)
        cutoff = datetime.utcnow() - timedelta(days=self.CONTACTS_FRESHNESS_DAYS)
        existing = await self.search_contacts(
            company_id=company_id,
            name=title_filter,
            created_after=cutoff,
            limit=limit
        )

        if existing["contacts"]:
            return {
                "contacts": existing["contacts"],
                "count": len(existing["contacts"]),
                "source": "cache",
                "message": f"Found {len(existing['contacts'])} cached contacts"
            }

        # 3. Check if search already in progress (concurrency control)
        search_started = company.get("contacts_search_started_at")
        if search_started:
            elapsed = (datetime.utcnow() - search_started).total_seconds()
            if elapsed < self.CONTACTS_SEARCH_TIMEOUT:
                app_logger.info(f"Contact search in progress for {company_id}, waiting...")
                await asyncio.sleep(10)
                result = await self.search_contacts(
                    company_id=company_id,
                    name=title_filter,
                    limit=limit
                )
                return {
                    "contacts": result["contacts"],
                    "count": len(result["contacts"]),
                    "source": "in_progress",
                    "message": "Another search was in progress. Returning available contacts."
                }

        # 4. Mark search started
        await companies_dao.update(company_id, {"contacts_search_started_at": datetime.utcnow()})

        try:
            # 5. Search Apollo for people (FREE)
            apollo_org_id = company["apollo_organization_id"]
            all_people = []
            page = 1
            per_page = 100

            while True:
                result = await apollo_client.search_people(
                    organization_ids=[apollo_org_id],
                    page=page,
                    per_page=per_page
                )

                people = result.get("people", [])  # noqa: ignore principle linter - Apollo API
                all_people.extend(people)

                pagination = result.get("pagination", {})  # noqa: ignore principle linter - Apollo API
                total_pages = pagination.get("total_pages", 1)  # noqa: ignore principle linter - Apollo API

                if page >= total_pages or page >= 10:  # Max 10 pages = 1000 contacts
                    break

                page += 1

            if not all_people:
                return {
                    "contacts": [],
                    "count": 0,
                    "source": "apollo",
                    "message": "No contacts found at this company in Apollo."
                }

            # 6. Bulk create contacts
            contacts_to_create = []
            for person in all_people:
                contacts_to_create.append({
                    "first_name": person.get("first_name") or "Unknown",
                    "last_name": person.get("last_name") or "Unknown",
                    "title": person.get("title"),
                    "company_id": company_id,
                    "linkedin_url": person.get("linkedin_url"),
                    "location": _format_apollo_location(person),
                    "source": "apollo",
                    "apollo_person_id": person.get("id"),
                    "source_metadata": {
                        "searched_at": datetime.utcnow().isoformat()
                    }
                })

            created_contacts = await contacts_dao.bulk_create_contacts(contacts_to_create)

            # 7. Apply title filter in-memory if provided, then limit
            if title_filter:
                filter_lower = title_filter.lower()
                created_contacts = [
                    c for c in created_contacts
                    if c.get("title") and filter_lower in c["title"].lower()
                ]

            contacts_to_return = created_contacts[:limit]

            return {
                "contacts": contacts_to_return,
                "count": len(contacts_to_return),
                "source": "apollo",
                "total_discovered": len(all_people),
                "message": f"Discovered {len(all_people)} contacts from Apollo"
            }

        finally:
            # 8. Clear search in progress (always runs)
            await companies_dao.update(company_id, {"contacts_search_started_at": None})

    async def enrich_contacts_for_company(
        self,
        user_id: str,
        contact_ids: Optional[List[str]] = None,
        contact_names: Optional[List[str]] = None,
        company_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Enrich contacts with email/phone from Apollo (1 credit per contact).

        Args:
            user_id: User making the request (for credit check)
            contact_ids: List of contact IDs to enrich (max 10)
            contact_names: List of contact names to look up and enrich (e.g., 'John Smith')
            company_id: Company ID to narrow down name search (recommended when using contact_names)

        Returns:
            Dict with enriched contacts and any failures

        Raises:
            ValidationException: If too many contacts, no contacts specified, or contact not found
            SystemOperationException: If Apollo API fails
        """
        from melting.connectors.apollo_client import apollo_client
        from melting.core.dao.companies_dao import companies_dao
        from melting.core.dao.contacts_dao import contacts_dao

        # 1. Resolve contact_names to contact_ids if provided
        resolved_ids = list(contact_ids) if contact_ids else []

        if contact_names:
            for name in contact_names:
                results = await contacts_dao.search_contacts(
                    name=name,
                    company_id=company_id,
                    limit=1
                )
                if results:
                    resolved_ids.append(results[0]["id"])
                else:
                    raise ValidationException(f"Contact not found: {name}")

        # 2. Validate inputs
        if not resolved_ids:
            raise ValidationException("Either contact_ids or contact_names must be provided")

        if len(resolved_ids) > self.MAX_ENRICH_BATCH:
            raise ValidationException(f"Maximum {self.MAX_ENRICH_BATCH} contacts can be enriched at once")

        # 3. Load contacts and filter out already-enriched
        contacts_to_enrich = []
        already_enriched = []
        not_found = []

        for contact_id in resolved_ids:
            contact = await contacts_dao.get_by_id(contact_id)
            if not contact:
                not_found.append(contact_id)
            elif contact.get("enriched_at"):
                already_enriched.append(contact)
            else:
                contacts_to_enrich.append(contact)

        if not contacts_to_enrich:
            return {
                "status": "success",
                "enriched": [],
                "already_enriched": already_enriched,
                "not_found": not_found,
                "message": "No contacts needed enrichment"
            }

        # 4. Enrich each contact (credits checked per-call by apollo_client)
        enriched = []

        for contact in contacts_to_enrich:
            # Get company domain for better match
            company_domain = None
            if contact.get("company_id"):
                company = await companies_dao.get_by_id(contact["company_id"])
                if company:
                    company_domain = company.domain

            # Enrich from Apollo (uses 1 credit) - let exceptions propagate
            # Note: reveal_phone_number requires webhook_url, so disabled for now
            apollo_data = await apollo_client.enrich_person(
                user_id=user_id,
                person_id=contact["apollo_person_id"],
                first_name=contact["first_name"],
                last_name=contact["last_name"],
                domain=company_domain,
                reveal_personal_emails=True,
                reveal_phone_number=False
            )

            # Update contact
            update_data = {
                "enriched_at": datetime.utcnow()
            }

            if apollo_data.get("email"):
                update_data["email"] = apollo_data["email"]

            if apollo_data.get("phone_numbers"):
                update_data["phone"] = apollo_data["phone_numbers"][0]

            if apollo_data.get("linkedin_url") and not contact.get("linkedin_url"):
                update_data["linkedin_url"] = apollo_data["linkedin_url"]

            updated = await contacts_dao.update_contact(contact["id"], update_data)
            enriched.append(updated)

        # 3. Return results
        return {
            "status": "success",
            "enriched": enriched,
            "already_enriched": already_enriched,
            "not_found": not_found,
            "credits_used": len(enriched),
            "message": f"Enriched {len(enriched)} contacts"
        }

    async def search_contacts_with_criteria(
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

        Raises:
            ValidationException: If invalid field in criteria (from DAO)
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


def _format_apollo_location(person: Dict) -> Optional[str]:
    """Format location from Apollo person data"""
    parts = []
    if person.get("city"):
        parts.append(person["city"])
    if person.get("state"):
        parts.append(person["state"])
    if person.get("country"):
        parts.append(person["country"])
    return ", ".join(parts) if parts else None


# Singleton instance
contact_manager = ContactManager()
