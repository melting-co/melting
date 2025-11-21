# Apollo.io Integration Guide

**Version:** v0.6.0
**Last Updated:** 2025-11-21
**Status:** Production Ready

---

## Table of Contents

1. [Overview](#overview)
2. [Credit System](#credit-system)
3. [API Endpoints](#api-endpoints)
4. [Workflows & Best Practices](#workflows--best-practices)
5. [Configuration](#configuration)
6. [Error Handling](#error-handling)
7. [Known Limitations](#known-limitations)
8. [Monitoring & Troubleshooting](#monitoring--troubleshooting)

---

## Overview

Melting.io integrates with Apollo.io to provide:

- **Company Enrichment**: Get detailed company data (revenue, funding, employee count, tech stack)
- **Job Discovery**: Find open positions from Apollo's job database
- **Contact Discovery**: Search for and enrich contacts with email addresses and phone numbers

### Key Features

✅ **Two-Level Credit System** - Prevents resource exhaustion and ensures fair distribution
✅ **Smart Workflow** - Search first (free), enrich selectively (paid)
✅ **Rate Limiting** - Automatic enforcement to prevent API bans
✅ **Real-Time Tracking** - Monitor credit usage and remaining quotas
✅ **Comprehensive Error Handling** - Clear, actionable error messages

---

## Credit System

### How Credits Work

Apollo.io uses a credit-based system where certain operations consume credits from your monthly allowance.

#### Free Operations (0 Credits)
- **Search People**: Browse candidates without consuming credits (no contact details returned)
- **Search Companies**: Find companies by filters (already implemented)

#### Paid Operations
| Operation | Credits | Notes |
|-----------|---------|-------|
| Enrich Organization | 1 | Per company |
| Get Job Postings | 1 | Per company |
| Enrich Person | 1 | Per person |
| Bulk Enrich (up to 10) | N | 1 per item |

### Two-Level Credit System

Melting.io implements a **two-level credit enforcement system** to ensure fair distribution and prevent resource exhaustion:

#### Level 1: Global Limit
- **Total credits** available for the entire organization
- Default: 1000 credits/month
- Tracks **all users combined**
- Prevents exhaustion of shared API key

#### Level 2: Per-User Quota
- **Equal share** for each user
- Default: 200 credits/month per user
- Prevents monopolization by single user
- Ensures fair access for everyone

#### Example Scenario
```
Organization Settings:
- APOLLO_MONTHLY_CREDITS=1000 (global pool)
- APOLLO_PER_USER_CREDITS=200 (per-user quota)

Usage:
- User A uses 200 credits → blocked (personal quota exhausted)
- User B can still use their 200 credits → succeeds
- Global pool: 400/1000 used (600 remaining across all users)

Result: Fair distribution prevents any single user from consuming all credits
```

### Checking Your Credits

```bash
# Get your remaining credits
curl http://localhost:8000/api/users/me/apollo-credits \
  -H "Authorization: Bearer ${TOKEN}"

# Response:
{
  "status": "success",
  "data": {
    "global_remaining": 650,
    "user_remaining": 150,
    "global_limit": 1000,
    "user_quota": 200,
    "reset_date": "2025-12-01"
  }
}
```

### Credit Reset
- Credits reset on the **1st day of each month**
- Both global and per-user counters reset simultaneously
- No rollover - unused credits do not carry forward

---

## API Endpoints

### Authentication
All endpoints require authentication. Include your JWT token in the Authorization header:
```bash
-H "Authorization: Bearer ${YOUR_JWT_TOKEN}"
```

---

### 1. Check Apollo Credits

**Endpoint:** `GET /api/users/me/apollo-credits`

**Description:** Get your remaining Apollo credits (global and personal quota)

**Credits Used:** 0 (free)

**Request:**
```bash
curl http://localhost:8000/api/users/me/apollo-credits \
  -H "Authorization: Bearer ${TOKEN}"
```

**Response:**
```json
{
  "status": "success",
  "data": {
    "global_remaining": 750,
    "user_remaining": 180,
    "global_limit": 1000,
    "user_quota": 200,
    "reset_date": "2025-12-01"
  }
}
```

---

### 2. Enrich Company

**Endpoint:** `POST /api/companies/{company_id}/enrich-apollo`

**Description:** Enrich a company with Apollo data (revenue, funding, employees, tech stack)

**Credits Used:** 1

**Prerequisites:** Company must have a domain

**Request:**
```bash
curl -X POST http://localhost:8000/api/companies/550e8400-e29b-41d4-a716-446655440000/enrich-apollo \
  -H "Authorization: Bearer ${TOKEN}" \
  -H "Content-Type: application/json"
```

**Response:**
```json
{
  "status": "success",
  "data": {
    "id": "550e8400-e29b-41d4-a716-446655440000",
    "name": "Stripe",
    "domain": "stripe.com",
    "industry": "Financial Services",
    "company_size": "5000",
    "location": "San Francisco, CA, USA",
    "revenue": 7400000000,
    "funding_stage": "Series H",
    "funding_total": 2200000000,
    "phone": "+1-888-926-2289",
    "technologies": ["Python", "Ruby", "React", "AWS"],
    "apollo_organization_id": "apollo_org_123",
    "enriched_at": "2025-11-21T10:30:00Z"
  }
}
```

**Error Responses:**
```json
// Company not found
{
  "status": "failed",
  "message": "Company not found"
}

// Missing domain
{
  "status": "failed",
  "message": "Company must have domain for Apollo enrichment"
}

// Insufficient credits (per-user quota)
{
  "status": "failed",
  "message": "Your Apollo credit quota exhausted. You've used 200/200 credits this month. Credits reset on 2025-12-01."
}

// Insufficient credits (global limit)
{
  "status": "failed",
  "message": "Apollo credits exhausted for organization. Used 1000/1000 this month. Credits reset on 2025-12-01."
}
```

---

### 3. Fetch Company Jobs

**Endpoint:** `POST /api/companies/{company_id}/fetch-apollo-jobs`

**Description:** Fetch job postings for a company from Apollo's database

**Credits Used:** 1

**Prerequisites:** Company must be enriched first (have `apollo_organization_id`)

**Request:**
```bash
curl -X POST http://localhost:8000/api/companies/550e8400-e29b-41d4-a716-446655440000/fetch-apollo-jobs \
  -H "Authorization: Bearer ${TOKEN}" \
  -H "Content-Type: application/json"
```

**Response:**
```json
{
  "status": "success",
  "data": [
    {
      "id": "job_uuid_1",
      "company_id": "550e8400-e29b-41d4-a716-446655440000",
      "title": "Senior Backend Engineer",
      "location": "San Francisco, CA (Hybrid)",
      "description": "Join our payments infrastructure team...",
      "application_url": "https://stripe.com/jobs/listing/senior-backend-engineer",
      "posted_date": "2025-11-15T00:00:00Z",
      "scraper_source": "apollo",
      "external_id": "apollo_job_456"
    },
    {
      "id": "job_uuid_2",
      "title": "Engineering Manager, Platform",
      "location": "Remote (US)",
      "application_url": "https://stripe.com/jobs/listing/engineering-manager",
      "scraper_source": "apollo"
    }
  ]
}
```

**Error Responses:**
```json
// Company not enriched
{
  "status": "failed",
  "message": "Company must be enriched with Apollo first"
}
```

---

### 4. Search People (Free)

**Endpoint:** `POST /api/contacts/search-apollo`

**Description:** Search for people in Apollo's database (does NOT return contact details)

**Credits Used:** 0 (FREE)

**Use Case:** Browse candidates before deciding who to enrich

**Request:**
```bash
curl -X POST http://localhost:8000/api/contacts/search-apollo \
  -H "Authorization: Bearer ${TOKEN}" \
  -H "Content-Type: application/json" \
  -d '{
    "organization_ids": ["apollo_org_123"],
    "person_titles": ["Engineering Manager", "Head of Engineering"],
    "person_locations": ["San Francisco, CA"],
    "page": 1,
    "per_page": 25
  }'
```

**Request Body:**
```json
{
  "organization_ids": ["apollo_org_123"],      // Optional: Filter by companies
  "person_titles": ["Engineering Manager"],     // Optional: Filter by job titles
  "person_locations": ["San Francisco, CA"],    // Optional: Filter by location
  "page": 1,                                    // Optional: Default 1
  "per_page": 25                                // Optional: Default 25
}
```

**Response:**
```json
{
  "status": "success",
  "data": {
    "people": [
      {
        "id": "apollo_person_111",
        "first_name": "Jane",
        "last_name": "Smith",
        "title": "Engineering Manager, Payments",
        "linkedin_url": "https://linkedin.com/in/janesmith",
        "city": "San Francisco",
        "state": "CA",
        "country": "USA",
        "email": null,       // NOT included in free search
        "phone": null        // NOT included in free search
      }
    ],
    "pagination": {
      "page": 1,
      "per_page": 25,
      "total": 47
    }
  }
}
```

**Important:** Email and phone are NOT returned in search results. Use enrichment to get contact details.

---

### 5. Enrich Existing Contact

**Endpoint:** `POST /api/contacts/{contact_id}/enrich-apollo`

**Description:** Enrich an existing contact with Apollo data (email, phone, job details)

**Credits Used:** 1

**Prerequisites:** Contact must exist in database

**Request:**
```bash
curl -X POST http://localhost:8000/api/contacts/contact_uuid_123/enrich-apollo \
  -H "Authorization: Bearer ${TOKEN}" \
  -H "Content-Type: application/json" \
  -d '{
    "reveal_personal_emails": false,
    "reveal_phone_number": false
  }'
```

**Request Body:**
```json
{
  "reveal_personal_emails": false,  // Optional: Default false (uses work emails)
  "reveal_phone_number": false      // Optional: Default false (requires webhook support)
}
```

**Response:**
```json
{
  "status": "success",
  "data": {
    "id": "contact_uuid_123",
    "first_name": "Jane",
    "last_name": "Smith",
    "email": "jane.smith@stripe.com",
    "phone": "+1-415-555-0123",
    "title": "Engineering Manager, Payments",
    "company_id": "550e8400-e29b-41d4-a716-446655440000",
    "linkedin_url": "https://linkedin.com/in/janesmith",
    "location": "San Francisco, CA, USA",
    "source": "manual",
    "source_metadata": {
      "apollo_person_id": "apollo_person_111",
      "enriched_at": "2025-11-21T11:00:00Z"
    }
  }
}
```

---

### 6. Create Contact from Apollo

**Endpoint:** `POST /api/contacts/create-from-apollo`

**Description:** Create a new contact from an Apollo person ID (from search results)

**Credits Used:** 1

**Use Case:** After searching, user selects a person to add to contacts

**Request:**
```bash
curl -X POST http://localhost:8000/api/contacts/create-from-apollo \
  -H "Authorization: Bearer ${TOKEN}" \
  -H "Content-Type: application/json" \
  -d '{
    "apollo_person_id": "apollo_person_111",
    "company_id": "550e8400-e29b-41d4-a716-446655440000",
    "reveal_personal_emails": false,
    "reveal_phone_number": false
  }'
```

**Request Body:**
```json
{
  "apollo_person_id": "apollo_person_111",              // Required: From search results
  "company_id": "550e8400-e29b-41d4-a716-446655440000", // Optional: Link to company
  "reveal_personal_emails": false,                       // Optional: Default false
  "reveal_phone_number": false                           // Optional: Default false
}
```

**Response:**
```json
{
  "status": "success",
  "data": {
    "id": "contact_uuid_new",
    "first_name": "Jane",
    "last_name": "Smith",
    "email": "jane.smith@stripe.com",
    "phone": "+1-415-555-0123",
    "title": "Engineering Manager, Payments",
    "company_id": "550e8400-e29b-41d4-a716-446655440000",
    "linkedin_url": "https://linkedin.com/in/janesmith",
    "location": "San Francisco, CA, USA",
    "source": "apollo",
    "source_metadata": {
      "apollo_person_id": "apollo_person_111",
      "enriched_at": "2025-11-21T11:00:00Z"
    },
    "created_at": "2025-11-21T11:00:00Z"
  }
}
```

---

## Workflows & Best Practices

### Workflow 1: Efficient Contact Discovery (Recommended)

**Goal:** Find hiring managers while minimizing credit usage

**Steps:**

1. **Search people (FREE)**
```bash
# Step 1: Search for engineering managers at target company
curl -X POST http://localhost:8000/api/contacts/search-apollo \
  -H "Authorization: Bearer ${TOKEN}" \
  -d '{
    "organization_ids": ["apollo_org_123"],
    "person_titles": ["Engineering Manager", "VP Engineering"],
    "page": 1
  }'

# Returns: 47 candidates (no contact info, no credits used)
```

2. **User reviews and selects** - Review search results in UI, select 3 most relevant people

3. **Enrich selected contacts (PAID)**
```bash
# Step 2: Create contact for selected person (1 credit)
curl -X POST http://localhost:8000/api/contacts/create-from-apollo \
  -H "Authorization: Bearer ${TOKEN}" \
  -d '{
    "apollo_person_id": "apollo_person_111",
    "company_id": "550e8400-e29b-41d4-a716-446655440000"
  }'

# Repeat for 2 more selected people (2 more credits)
```

**Credits Used:** 3 (instead of 47 if enriching all)
**Savings:** 93% reduction in credit usage

---

### Workflow 2: Company Intelligence + Job Discovery

**Goal:** Research a company and find their open positions

**Steps:**

```bash
# Step 1: Enrich company (1 credit)
curl -X POST http://localhost:8000/api/companies/${COMPANY_ID}/enrich-apollo \
  -H "Authorization: Bearer ${TOKEN}"

# Returns: Revenue, funding, tech stack, apollo_organization_id

# Step 2: Fetch jobs (1 credit)
curl -X POST http://localhost:8000/api/companies/${COMPANY_ID}/fetch-apollo-jobs \
  -H "Authorization: Bearer ${TOKEN}"

# Returns: List of open positions from Apollo
```

**Credits Used:** 2
**Data Obtained:** Company details + all open positions

---

### Workflow 3: Enrich Existing Contact

**Goal:** Add contact details to a manually created contact

**Steps:**

```bash
# You have a contact with name and LinkedIn, but no email/phone
# Enrich with Apollo (1 credit)
curl -X POST http://localhost:8000/api/contacts/${CONTACT_ID}/enrich-apollo \
  -H "Authorization: Bearer ${TOKEN}" \
  -d '{"reveal_personal_emails": false, "reveal_phone_number": false}'

# Returns: Updated contact with email and phone
```

**Credits Used:** 1

---

### Best Practices

#### ✅ DO: Search First, Enrich Second
```bash
# Good: Search 50 people (free) → Select 5 → Enrich 5 (5 credits)
Total cost: 5 credits
```

#### ❌ DON'T: Enrich Everything Blindly
```bash
# Bad: Enrich all 50 people without reviewing
Total cost: 50 credits (10x more expensive)
```

#### ✅ DO: Check Enrichment Timestamp
```python
# Don't re-enrich recently enriched companies
if company.enriched_at and company.enriched_at > 30 days ago:
    # Data is fresh, skip enrichment
    pass
else:
    # Enrich company
    enrich_from_apollo(company.id)
```

#### ❌ DON'T: Re-enrich Frequently
```bash
# Bad: Enrich same company every day
# Company data doesn't change that often!
```

#### ✅ DO: Monitor Credit Usage
```bash
# Check credits regularly
curl http://localhost:8000/api/users/me/apollo-credits

# Set alerts at 80% usage
```

#### ✅ DO: Use Bulk Operations (When Available)
```python
# Good: Bulk enrich 10 companies (10 credits, 1 API call)
bulk_enrich_organizations(domains[:10])

# Bad: Loop individual enrichment (10 credits, 10 API calls)
for domain in domains:
    enrich_organization(domain)
```

---

## Configuration

### Environment Variables

Add these to your `.env` file:

```bash
# Apollo API Configuration
APOLLO_API_KEY=your_apollo_api_key_here
APOLLO_MONTHLY_CREDITS=1000       # Total pool for organization
APOLLO_PER_USER_CREDITS=200       # Each user's quota
```

### Calculating Per-User Quotas

```
per_user_quota = monthly_credits / expected_users

Examples:
- 5 users  → 1000 / 5  = 200 credits/user
- 10 users → 1000 / 10 = 100 credits/user
- 20 users → 1000 / 20 = 50 credits/user

Tip: Leave some buffer for new users
```

### Database Migration

If upgrading from an earlier version:

```bash
# Run migration to v0.6.0
python scripts/run_migrations.py

# Or setup fresh database
./scripts/setup_test_database.sh
```

The migration adds:
- 7 new fields to `companies` table (apollo_organization_id, revenue, etc.)
- `apollo_usage` table for credit tracking
- 5 indexes for performance

---

## Error Handling

### Common Errors

#### 1. Insufficient Credits (Per-User Quota)
```json
{
  "status": "failed",
  "message": "Your Apollo credit quota exhausted. You've used 200/200 credits this month. Credits reset on 2025-12-01."
}
```

**Solution:** Wait until next month, or ask admin to increase `APOLLO_PER_USER_CREDITS`

---

#### 2. Insufficient Credits (Global Limit)
```json
{
  "status": "failed",
  "message": "Apollo credits exhausted for organization. Used 1000/1000 this month. Credits reset on 2025-12-01."
}
```

**Solution:** Organization has used all credits. Wait until next month or upgrade Apollo plan.

---

#### 3. Company Not Enriched
```json
{
  "status": "failed",
  "message": "Company must be enriched with Apollo first"
}
```

**Solution:** Enrich the company first using `/api/companies/{id}/enrich-apollo`

---

#### 4. Company Missing Domain
```json
{
  "status": "failed",
  "message": "Company must have domain for Apollo enrichment"
}
```

**Solution:** Add a domain to the company record first

---

#### 5. Rate Limit Exceeded
```json
{
  "status": "failed",
  "message": "Apollo API rate limit exceeded. Please try again in 60 seconds."
}
```

**Solution:** Wait 60 seconds. Rate limiting is automatic, but if making many concurrent requests, slow down.

---

#### 6. Invalid API Key
```json
{
  "status": "failed",
  "message": "Apollo API authentication failed"
}
```

**Solution:** Check `APOLLO_API_KEY` in `.env` is correct

---

## Known Limitations

### 1. Phone Number Revelation Disabled

**Issue:** Apollo requires a `webhook_url` for phone number revelation because it's an asynchronous operation:
1. Request with `reveal_phone_number: true` + `webhook_url`
2. Apollo returns enriched data (without phone)
3. Apollo processes phone revelation in background
4. Apollo calls your webhook with phone number when ready

**Status:** Currently disabled (`reveal_phone_number: false` by default)

**Workaround:**
- Company phone numbers are available via organization enrichment (main company lines)
- Mobile/direct phone numbers require webhook implementation

**Future Enhancement:** Implement `/api/webhooks/apollo/phone-revealed` endpoint

---

### 2. Test Data Isolation

**Issue:** Real Apollo emails (e.g., "jane.smith@microsoft.com") can cause duplicate errors on test re-runs.

**Solution:** Tests handle both 200 (success) and 400 (duplicate) responses gracefully.

---

## Monitoring & Troubleshooting

### Check Logs

```bash
# Development server logs
tail -f logs/server.log

# Test server logs
tail -f logs/test_server.log

# Look for:
# - Apollo API requests/responses
# - Credit consumption events
# - Rate limiting events
# - Error traces
```

### Database Queries

#### Current Month Usage
```sql
SELECT SUM(credits_used) as total
FROM apollo_usage
WHERE created_at >= DATE_TRUNC('month', NOW());
```

#### Usage by User
```sql
SELECT
    u.username,
    COUNT(*) as requests,
    SUM(au.credits_used) as total_credits
FROM apollo_usage au
JOIN users u ON u.id = au.user_id
WHERE au.created_at >= DATE_TRUNC('month', NOW())
GROUP BY u.username
ORDER BY total_credits DESC;
```

#### Usage by Operation
```sql
SELECT
    operation_type,
    COUNT(*) as count,
    SUM(credits_used) as total_credits
FROM apollo_usage
WHERE created_at >= DATE_TRUNC('month', NOW())
GROUP BY operation_type
ORDER BY total_credits DESC;
```

#### Users Approaching Quota
```sql
-- Assuming APOLLO_PER_USER_CREDITS=200
SELECT
    u.username,
    SUM(au.credits_used) as used,
    200 - SUM(au.credits_used) as remaining,
    ROUND(SUM(au.credits_used)::numeric / 200 * 100, 1) as usage_pct
FROM apollo_usage au
JOIN users u ON u.id = au.user_id
WHERE au.created_at >= DATE_TRUNC('month', NOW())
GROUP BY u.username
HAVING SUM(au.credits_used) > 160  -- >80% used
ORDER BY used DESC;
```

### Recommended Alerts

Set up monitoring alerts for:
- ⚠️ 80% of global credits used
- 🚨 90% of global credits used
- ⚠️ User approaching their quota (80%)
- 🚨 Rate limit exceeded
- 🚨 API errors (401, 429, 500)

---

## Support & Resources

### Internal Documentation
- **Architecture Decision:** `features/full_apollo_integration/architecture_decision.md`
- **Implementation Checklist:** `features/full_apollo_integration/implementation_checklist.md`
- **Usage Workflows:** `features/full_apollo_integration/usage_workflows.md`
- **Status & Updates:** `features/full_apollo_integration/STATUS.md`

### Apollo.io Official Documentation
- **API Reference:** https://docs.apollo.io/reference/introduction
- **Credit System:** https://docs.apollo.io/docs/credits

### Development Guidelines
- **CLAUDE.md:** Architecture guidelines and coding principles
- **Test Suite:** `tests/e2e/test_apollo_integration.py` - 10 comprehensive E2E tests
- **Module Tests:** `tests/module/test_apollo_*.py` - 56 unit tests

---

## Summary: Credit Costs

| Operation | Credits | Free? | Notes |
|-----------|---------|-------|-------|
| Search people | 0 | ✅ FREE | No contact info returned |
| Search companies | 0 | ✅ FREE | Already implemented |
| Enrich organization | 1 | ❌ | Per company |
| Get job postings | 1 | ❌ | Per company |
| Enrich person | 1 | ❌ | Per person |
| Bulk enrich (up to 10) | N | ❌ | 1 per item |

**Best Practice:** Use free search to discover, then selectively enrich only relevant results.

**Example Monthly Budget (1000 credits):**
- Enrich 200 companies: 200 credits
- Fetch jobs for 100 companies: 100 credits
- Create 500 contacts: 500 credits
- **Total:** 800 credits (200 remaining buffer)

---

**Questions or Issues?** Check logs first, then review the troubleshooting section. For implementation details, see the feature documentation in `features/full_apollo_integration/`.
