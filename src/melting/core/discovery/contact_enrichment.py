"""Contact enrichment - enriching contacts via Apollo API"""

from datetime import datetime
from typing import Any, Dict, List, Optional

from melting.core.exceptions import ResourceNotFoundException, ValidationException
from melting.core.infrastructure.logging import app_logger

MAX_ENRICH_BATCH = 10


class ContactEnrichment:
    """Enriches contacts with Apollo data (email, phone, etc.)."""

    async def enrich_contact(
        self,
        contact_id: str,
        user_id: str,
        reveal_personal_emails: bool = False,
        reveal_phone_number: bool = False
    ) -> Dict[str, Any]:
        """Enrich existing contact with Apollo data (uses 1 credit)."""
        from melting.connectors.apollo_client import apollo_client
        from melting.core.dao.companies_dao import companies_dao
        from melting.core.dao.contacts_dao import contacts_dao

        if not contact_id or not contact_id.strip():
            raise ValidationException("Contact ID is required")

        if not user_id or not user_id.strip():
            raise ValidationException("User ID is required")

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

        if apollo_data.get('email'):  # noqa: Apollo API response
            update_data['email'] = apollo_data['email']

        if apollo_data.get('phone_numbers'):  # noqa: Apollo API response
            update_data['phone'] = apollo_data['phone_numbers'][0]

        if apollo_data.get('title'):  # noqa: Apollo API response
            update_data['title'] = apollo_data['title']

        if apollo_data.get('linkedin_url'):  # noqa: Apollo API response
            update_data['linkedin_url'] = apollo_data['linkedin_url']

        # Format location
        location = _format_apollo_location(apollo_data)
        if location:
            update_data['location'] = location

        # Update source metadata
        source_metadata = contact['source_metadata']
        source_metadata['apollo_person_id'] = apollo_data.get('id')  # noqa: Apollo API response
        update_data['source_metadata'] = source_metadata

        # Set enriched_at timestamp
        update_data['enriched_at'] = datetime.utcnow()

        # Update contact
        updated = await contacts_dao.update_contact(contact_id, update_data)

        return updated

    async def enrich_contacts_batch(
        self,
        user_id: str,
        contact_ids: Optional[List[str]] = None,
        contact_names: Optional[List[str]] = None,
        company_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """Enrich contacts with email/phone from Apollo (1 credit per contact)."""
        from melting.connectors.apollo_client import apollo_client
        from melting.core.dao.companies_dao import companies_dao
        from melting.core.dao.contacts_dao import contacts_dao

        # Resolve contact_names to contact_ids if provided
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

        # Validate inputs
        if not resolved_ids:
            raise ValidationException("Either contact_ids or contact_names must be provided")

        if len(resolved_ids) > MAX_ENRICH_BATCH:
            raise ValidationException(f"Maximum {MAX_ENRICH_BATCH} contacts can be enriched at once")

        # Load contacts and filter out already-enriched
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

        # Enrich each contact
        enriched = []

        for contact in contacts_to_enrich:
            # Get company domain for better match
            company_domain = None
            if contact.get("company_id"):
                company = await companies_dao.get_by_id(contact["company_id"])
                if company:
                    company_domain = company.domain

            # Enrich from Apollo (uses 1 credit)
            apollo_data = await apollo_client.enrich_person(
                user_id=user_id,
                person_id=contact.get("apollo_person_id"),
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

            if apollo_data.get("email"):  # noqa: Apollo API response
                update_data["email"] = apollo_data["email"]

            if apollo_data.get("phone_numbers"):  # noqa: Apollo API response
                update_data["phone"] = apollo_data["phone_numbers"][0]

            if apollo_data.get("linkedin_url") and not contact.get("linkedin_url"):  # noqa: Apollo API response
                update_data["linkedin_url"] = apollo_data["linkedin_url"]

            updated = await contacts_dao.update_contact(contact["id"], update_data)
            enriched.append(updated)

        return {
            "status": "success",
            "enriched": enriched,
            "already_enriched": already_enriched,
            "not_found": not_found,
            "credits_used": len(enriched),
            "message": f"Enriched {len(enriched)} contacts"
        }


def _format_apollo_location(person: Dict) -> Optional[str]:
    """Format location from Apollo person data."""
    parts = []
    if person.get("city"):  # noqa: Apollo API response
        parts.append(person["city"])
    if person.get("state"):  # noqa: Apollo API response
        parts.append(person["state"])
    if person.get("country"):  # noqa: Apollo API response
        parts.append(person["country"])
    return ", ".join(parts) if parts else None


# Singleton instance
contact_enrichment = ContactEnrichment()


def get_contact_enrichment() -> ContactEnrichment:
    """Get the contact enrichment singleton"""
    return contact_enrichment
