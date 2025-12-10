# Contacts Module

Business logic for contact discovery, enrichment, and user tracking.

## Files

| File | Purpose |
|------|---------|
| `contact_manager.py` | Contact CRUD, Apollo discovery/enrichment |
| `contact_tracking_manager.py` | User-contact relationship tracking |

## Architecture

```
API Routes / Agent Tools
         │
         ▼
   contact_manager ◄────────────────┐
         │                          │
         ▼                          │
    Connectors              contact_tracking_manager
    - apollo_client                 │
         │                          │
         ▼                          ▼
    contacts_dao              user_relations_dao
```

## contact_manager.py

Handles all contact-related business logic:

### CRUD Operations
- `get_contact(contact_id)` - Fetch a contact by ID
- `create_contact(first_name, last_name, **kwargs)` - Create a contact
- `search_contacts(...)` - Query contacts with filters
- `get_company_contacts(company_id)` - Get contacts at a company
- `update_contact(contact_id, **updates)` - Update a contact
- `delete_contact(contact_id)` - Delete a contact
- `search_contacts_with_criteria(user_id, company_id, criteria)` - Structured search

### Apollo Discovery & Enrichment
- `find_contacts_for_company(company_id, title_filter, limit)` - Main entry point
  - Returns cached contacts if fresh (< 7 days)
  - Searches Apollo for people at the company
  - Bulk creates contacts in database
- `search_apollo_people(user_id, **filters)` - Search Apollo (FREE)
- `enrich_contact_from_apollo(contact_id, user_id)` - Enrich single contact (1 credit)
- `create_contact_from_apollo(apollo_person_id, user_id)` - Create from Apollo (1 credit)
- `enrich_contacts_for_company(user_id, contact_ids)` - Batch enrich (N credits)

## contact_tracking_manager.py

Manages user-contact relationships:

### Tracking Operations
- `track_contact(user_id, contact_id, status, notes)` - Start tracking
- `update_contact_tracking(user_id, contact_id, ...)` - Update tracking
- `get_tracked_contacts(user_id, status)` - Get user's tracked contacts
- `untrack_contact(user_id, contact_id)` - Stop tracking
- `record_contact_outreach(user_id, contact_id)` - Mark outreach sent
- `schedule_followup(user_id, contact_id, date)` - Schedule followup
- `get_contacts_needing_followup(user_id)` - Get overdue followups

### Valid Statuses
- `researching` - Initial research phase
- `outreach_sent` - Sent initial outreach
- `responded` - Contact responded
- `lead` - Qualified lead
- `not_interested` - No longer pursuing
