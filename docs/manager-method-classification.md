# Manager Method Classification

**Generated:** 2025-12-01
**Updated:** 2026-01-07 (Contact relationship data moved to SequenceManager + ContactRelationshipsDAO)
**Purpose:** Track which manager methods add business value vs. pure pass-throughs

## Summary

| Manager | Total Methods | Pass-through | Value-adding |
|---------|---------------|--------------|--------------|
| UserManager | 8 | 2 | 6 |
| CompanyManager | 14 | 1 | 13 |
| JobManager | 13 | 0 | 13 |
| ContactManager | 17 | 0 | 17 |
| CompanyLifecycleManager | 8 | 0 | 8 |
| SequenceManager | 10+ | 0 | 10+ |
| JobLifecycleManager | 5 | 0 | 5 |
| AuthManager | 14 | 0 | 14 |
| ScrapingManager | 4 | 0 | 4 |
| MessageManager | 15 | 1 | 14 |
| DashboardManager | 1 | 0 | 1 |
| DocumentManager | 3 | 0 | 3 |
| **Total** | **109+** | **4** | **105+** |

---

## Detailed Classification

### UserManager (`src/melting/core/user_manager.py`)

#### Pass-through Methods
| Method | Line | DAO Called | Notes |
|--------|------|------------|-------|
| `get_user_context()` | 203 | `users_dao.get_user_context()` | Pure delegation, no transformation |
| `get_gmail_credentials()` | 253 | `users_dao.get_gmail_credentials()` | Pure delegation, no transformation |

#### Value-adding Methods
| Method | Line | Value Added |
|--------|------|-------------|
| `upload_resume()` | 35 | Validates file, deletes old resume from GCS, uploads to GCS, extracts text, coordinates multiple DAOs/services, generates download URL |
| `get_resume_info()` | 120 | Transforms DB fields to camelCase response format |
| `get_resume_download_url()` | 142 | Coordinates DAO lookup + document_manager signed URL generation |
| `delete_resume()` | 156 | Coordinates GCS deletion + DB field clearing, logging |
| `update_details()` | 178 | Validates details is a dict, logging |
| `update_gmail_credentials()` | 216 | Audit logging after DAO call |
| `clear_gmail_credentials()` | 243 | Audit logging after DAO call |

---

### CompanyManager (`src/melting/core/companies/company_manager.py`)

#### Pass-through Methods
| Method | Line | DAO Called | Notes |
|--------|------|------------|-------|
| `list_companies()` | 222 | `companies_dao.list_all()` | Simple model_dump transformation only |

#### Value-adding Methods
| Method | Line | Value Added |
|--------|------|-------------|
| `get_company()` | 11 | Validates company_id, raises ResourceNotFoundException if not found |
| `create_company()` | 24 | Validates name, checks for duplicates, logging |
| `search_companies()` | 71 | Validates query, searches local DB first, falls back to Apollo API if no results, adds source field |
| `select_apollo_company()` | 135 | Validates inputs, checks existing by domain, enriches from Apollo, creates company, updates with Apollo-specific fields |
| `update_job_board_urls()` | 229 | Validates company_id, verifies company exists, builds job_board_urls dict, logging |
| `track_company()` | 285 | Validates user_id/company_id, verifies company exists, validates status values, coordinates with user_relations_dao |
| `untrack_company()` | 325 | Validates inputs |
| `update_company_tracking()` | 337 | Validates inputs and status, raises ResourceNotFoundException |
| `get_tracked_companies()` | 365 | Validates user_id |
| `get_company_tracking_status()` | 374 | Validates inputs |
| `enrich_from_apollo()` | 390 | Validates inputs, verifies company exists and has domain, calls Apollo API, transforms response, updates company |
| `fetch_apollo_jobs()` | 469 | Validates inputs, verifies company enriched with Apollo, fetches jobs from Apollo, creates jobs via job_manager |
| `_transform_apollo_job()` | 523 | Transforms Apollo job posting format to internal job model |

---

### JobManager (`src/melting/core/jobs/job_manager.py`)

#### Pass-through Methods
*None identified*

#### Value-adding Methods
| Method | Line | Value Added |
|--------|------|-------------|
| `get_job()` | 24 | Validates job_id, raises ResourceNotFoundException |
| `create_job()` | 37 | Validates company_id/title/application_url, verifies company exists |
| `search_jobs()` | 73 | Transforms results with model_dump, adds pagination metadata |
| `get_active_jobs_by_company()` | 105 | Validates company_id |
| `deactivate_job()` | 123 | Validates job_id, raises ResourceNotFoundException |
| `bulk_upsert_jobs()` | 136 | Validates each job has required fields |
| `track_job()` | 163 | Validates user_id/job_id, verifies job exists, validates status values |
| `untrack_job()` | 205 | Validates inputs |
| `update_job_tracking()` | 217 | Validates inputs and status, raises ResourceNotFoundException |
| `mark_job_applied()` | 246 | Sets default applied_at timestamp, delegates to update_job_tracking |
| `get_tracked_jobs()` | 267 | Validates user_id |
| `get_job_tracking_status()` | 276 | Validates inputs |
| `find_jobs_for_company()` | 292 | Complex orchestration: validates company, checks for fresh jobs (cache), handles concurrency (scrape in progress), discovers domain/job boards, scrapes with timeout, coordinates multiple managers |

---

### ContactManager (`src/melting/core/contacts/contact_manager.py`)

#### Pass-through Methods
*None identified*

#### Value-adding Methods
| Method | Line | Value Added |
|--------|------|-------------|
| `create_contact()` | 13 | Validates first/last name, validates company_id if provided, checks for duplicate email/LinkedIn, builds data dict |
| `get_contact()` | 98 | Validates contact_id, raises ResourceNotFoundException |
| `search_contacts()` | 111 | Adds pagination metadata to results |
| `get_company_contacts()` | 139 | Validates company_id |
| `update_contact()` | 149 | Validates contact_id, verifies contact exists, validates company_id if being updated, checks email/LinkedIn uniqueness |
| `delete_contact()` | 187 | Validates contact_id, raises ResourceNotFoundException |
| `track_contact()` | 204 | Validates user_id/contact_id, verifies contact exists, validates status values |
| `untrack_contact()` | 255 | Validates inputs |
| `update_contact_tracking()` | 267 | Validates inputs and status, raises ResourceNotFoundException |
| `record_contact_outreach()` | 305 | Convenience method: sets status to outreach_sent and last_contact_date to now |
| `schedule_followup()` | 315 | Convenience method for setting followup date |
| `get_tracked_contacts()` | 324 | Validates user_id |
| `get_contacts_needing_followup()` | 333 | Validates user_id |
| `search_apollo_people()` | 346 | Validates user_id, calls external Apollo API |
| `enrich_contact_from_apollo()` | 394 | Validates inputs, gets company domain, calls Apollo API, transforms response, updates contact with enriched data |
| `find_contacts_for_company()` | 516 | Complex orchestration: validates company, checks for fresh contacts, handles concurrency, searches Apollo, bulk creates contacts |
| `enrich_contacts_for_company()` | 736 | Resolves names to IDs, validates inputs, skips already-enriched contacts, enriches each from Apollo |
| `search_contacts_with_criteria()` | 858 | Logging for audit/debugging |

---

### CompanyLifecycleManager (`src/melting/core/company_lifecycle_manager.py`)

*Note: Consolidated from TrackingManager (company tracking) + CompanyPursuitManager (pursuit workflow) on 2026-01-06*

#### Pass-through Methods
*None identified*

#### Value-adding Methods
| Method | Value Added |
|--------|-------------|
| `track_company()` | Validates user_id/company_id, verifies company exists, validates status values, coordinates with user_relations_dao |
| `untrack_company()` | Validates inputs |
| `get_tracked_companies()` | Validates user_id, filters by status/priority |
| `update_company_status()` | Validates new_status, gets current tracking, validates status transition rules, logging |
| `update_company_priority()` | Validates priority, verifies company is tracked, logging |
| `get_company_tracking_status()` | Validates inputs |
| `start_pursuit()` | Initiates outreach sequence for company, enrolls contacts |
| `stop_pursuit()` | Stops active pursuit, pauses sequences |

---

### SequenceManager (`src/melting/core/outreach/sequence_manager.py`)

*Note: Handles outreach sequences, enrollments, and contact relationships (notes, tags, how_we_met)*

#### Pass-through Methods
*None identified*

#### Value-adding Methods
| Method | Value Added |
|--------|-------------|
| `create_sequence()` | Creates outreach sequence for company |
| `get_sequence_with_stats()` | Gets sequence with enriched enrollments and contact relationship data |
| `enroll_contact()` | Validates contact, creates enrollment, updates sequence stats |
| `update_enrollment_status()` | Validates status transitions, updates enrollment |
| `get_contact_relationship()` | Gets user's relationship data (notes, tags) for a contact via ContactRelationshipsDAO |
| `update_contact_relationship()` | Upserts relationship data (notes, tags, how_we_met, can_refer_me, is_starred) |
| `toggle_contact_starred()` | Toggles starred status for a contact |
| `pause_enrollment()` | Pauses active enrollment |
| `resume_enrollment()` | Resumes paused enrollment |

---

### JobLifecycleManager (`src/melting/core/job_lifecycle_manager.py`)

#### Pass-through Methods
*None identified*

#### Value-adding Methods
| Method | Value Added |
|--------|-------------|
| `add_activity()` | Validates job tracking, adds activity to job's activity log |
| `update_status()` | Validates status transitions, updates job application status |
| `get_activities()` | Retrieves activity history for a job |
| `schedule_interview()` | Creates interview activity, updates job status |
| `record_decision()` | Records offer/rejection, updates final job status |

---

### AuthManager (`src/melting/core/auth/auth_manager.py`)

#### Pass-through Methods
*None identified*

#### Value-adding Methods
| Method | Line | Value Added |
|--------|------|-------------|
| `register_user()` | 37 | Validates username/email/password, checks for existing username/email, hashes password, logging |
| `login_user()` | 90 | Account lock checking, password verification, failed login tracking, lockout calculation, resets failed attempts on success, creates JWT token, logging |
| `_create_jwt_token_from_dict()` | 194 | Creates JWT token from dict config |
| `_create_jwt_token()` | 209 | Creates JWT token from User model or dict |
| `logout_user()` | 236 | Clears request context cache, logging |
| `invalidate_user_cache()` | 271 | Invalidates cache for user, logging |
| `invalidate_current_user_cache()` | 285 | Gets current user context and invalidates cache |
| `change_user_password()` | 311 | Gets user, verifies current password, hashes new password |
| `set_session_data()` | 344 | Gets current user, manages session data in cache |
| `get_session_data()` | 369 | Gets current user, retrieves session data from cache |
| `delete_session_data()` | 393 | Gets current user, deletes specific session data |
| `clear_session_data()` | 422 | Gets current user, clears all session data |
| `get_all_session_data()` | 448 | Gets current user, returns all session data |

---

### ScrapingManager (`src/melting/core/scraping/scraping_manager.py`)

#### Pass-through Methods
*None identified*

#### Value-adding Methods
| Method | Line | Value Added |
|--------|------|-------------|
| `scrape_company_greenhouse_jobs()` | 29 | Validates company exists and has Greenhouse URL, handles pagination, upserts jobs with deduplication, error handling per job, logging |
| `scrape_company_ashby_jobs()` | 203 | Validates company exists and has Ashby URL, upserts jobs with deduplication, error handling per job, logging |
| `scrape_company_lever_jobs()` | 326 | Validates company exists and has Lever URL, upserts jobs with deduplication, error handling per job, logging |
| `scrape_in_house_jobs()` | 445 | Validates company exists and has domain, discovers career page URL, extracts jobs via OpenAI, upserts with deduplication |

---

### MessageManager (`src/melting/core/message_manager.py`)

#### Pass-through Methods
| Method | Line | DAO Called | Notes |
|--------|------|------------|-------|
| `get_templates()` | 87 | `templates_dao.get_all_templates()` | Pure delegation |

#### Value-adding Methods
| Method | Line | Value Added |
|--------|------|-------------|
| `_get_valid_access_token()` | 23 | Checks token expiry, refreshes if needed, stores refreshed token |
| `get_gmail_email()` | 68 | Returns specific field from credentials |
| `get_template()` | 104 | Validates template_id, raises ResourceNotFoundException |
| `render_template()` | 128 | Gathers variables from user/contact/company, performs variable substitution |
| `send_email()` | 226 | Validates inputs, validates draft if provided, gets access token, sends via Gmail, creates/updates message record, updates contact status, triggers company tracking |
| `send_template_email()` | 344 | Validates contact_id, gets contact, renders template, calls send_email |
| `get_message()` | 408 | Validates message_id, verifies ownership |
| `get_messages()` | 442 | Adds pagination metadata to results |
| `get_conversation()` | 483 | Validates contact_id |
| `check_for_replies()` | 512 | Complex orchestration: gets sent messages, builds contact email set, queries Gmail, processes incoming messages, updates contact statuses, triggers company tracking |
| `_process_incoming_message()` | 640 | Parses Gmail message headers/body, matches to contact, creates message record |
| `create_or_update_draft()` | 723 | Gets contact, validates email, gets sender email, implements upsert logic for drafts, logging |
| `list_messages_for_company()` | 837 | Adds pagination metadata |
| `update_draft()` | 875 | Validates message exists and is a draft, logging |
| `delete_draft()` | 920 | Validates message exists and is a draft, logging |

---

### DashboardManager (`src/melting/core/dashboard_manager.py`)

#### Pass-through Methods
*None identified*

#### Value-adding Methods
| Method | Line | Value Added |
|--------|------|-------------|
| `get_stats()` | 10 | Aggregates multiple DAO calls (companies, jobs, contacts, messages, recent activity), calculates totals |

---

### DocumentManager (`src/melting/core/document_manager.py`)

#### Pass-through Methods
*None identified*

#### Value-adding Methods
| Method | Line | Value Added |
|--------|------|-------------|
| `upload_resume()` | 61 | Validates user_id/filename/file_size, generates unique GCS key, uploads to GCS with metadata |
| `get_download_url()` | 117 | Generates signed URL with configurable expiry |
| `delete_resume()` | 151 | Deletes from GCS with logging |

---

## Recommendations

### 1. Methods That Could Be Consolidated

**UserManager Gmail Methods:**
- `update_gmail_credentials()` (line 216) and `clear_gmail_credentials()` (line 243) only add logging. Consider:
  - If audit logging is critical, keep as-is
  - If not, could become direct DAO calls from routes (with route-level logging)

**CompanyManager Tracking Methods:**
- `get_tracked_companies()` (line 365) and `get_company_tracking_status()` (line 374) only validate inputs
- Could potentially expose DAO directly if validation moved to Pydantic models at route level

### 2. Methods That Should Have Validation Added

**UserManager:**
- `get_gmail_credentials()` (line 253): No validation of user_id - should validate format

**CompanyManager:**
- `list_companies()` (line 222): No validation of limit/offset parameters

### 3. Methods That Are Truly Unnecessary Indirection

**Pass-throughs with no clear value:**

| Manager | Method | Recommendation |
|---------|--------|----------------|
| UserManager | `get_user_context()` | Consider exposing DAO directly if no future business logic planned |
| UserManager | `get_gmail_credentials()` | Pure pass-through - consider direct DAO access |
| CompanyManager | `list_companies()` | Only transforms to dict - could be done at route level |
| MessageManager | `get_templates()` | Pure pass-through - consider direct DAO access |

**Note:** Before removing any pass-through methods:
1. Verify no future business logic is planned for these operations
2. Consider that managers provide a consistent API layer and easier testing
3. Evaluate if the consistency benefit outweighs the indirection cost

### 4. High-Value Patterns to Preserve

The following patterns demonstrate excellent value-add and should be preserved:

1. **Orchestration patterns** (JobManager.find_jobs_for_company, ContactManager.find_contacts_for_company)
   - Coordinate multiple services/DAOs
   - Handle concurrency control
   - Implement caching/freshness logic

2. **Validation with transformation** (CompanyManager.search_companies)
   - Validate input
   - Search local first, fallback to external
   - Transform and enrich results

3. **Status transition enforcement** (CompanyLifecycleManager.update_company_status)
   - Validate transitions against rules
   - Prevent invalid state changes

4. **Lifecycle management** (SequenceManager, JobLifecycleManager)
   - Track entity state through workflow
   - Coordinate updates across related entities
   - SequenceManager handles contact relationships (notes, tags, how_we_met) via ContactRelationshipsDAO
