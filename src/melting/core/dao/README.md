


# Melting V2 DAO Layer

Data Access Objects for the V2 schema. Each DAO handles a specific domain with clear table ownership.

## Architecture

```
┌─────────────────────────────────────────────────────────────────────┐
│                         GLOBAL ENTITIES                              │
│  (Objective data - shared across all users)                         │
├─────────────────────────────────────────────────────────────────────┤
│  companies_dao      │  Handles: companies, jobs, contacts, news     │
└─────────────────────────────────────────────────────────────────────┘
                                    ↕
┌─────────────────────────────────────────────────────────────────────┐
│                       USER TRACKING DAOs                             │
│  (Subjective data - per-user relationships)                         │
├─────────────────────────────────────────────────────────────────────┤
│  company_tracking_dao  │  company_tracking                          │
│  job_tracking_dao      │  job_tracking, job_activities              │
│  contact_tracking_dao  │  contact_tracking, sequences, contact_act. │
└─────────────────────────────────────────────────────────────────────┘
```

## DAO Files

### base_dao.py
Base class with connection management.

| Method | Description |
|--------|-------------|
| `_execute_query(query_func, error_message)` | Execute single query with auto connection |
| `_execute_in_transaction(tx_func, error_message)` | Execute atomic transaction |

---

### companies_dao.py
Global entity CRUD for companies, jobs, contacts, news, and research.

**Tables:** `companies`, `jobs`, `contacts`, `company_news`

#### Company Operations
| Method | Description |
|--------|-------------|
| `get_by_id(company_id)` | Fetch company by UUID |
| `get_by_domain(domain)` | Fetch company by domain |
| `get_by_name(name)` | Fetch company by exact name |
| `create(data)` | Insert new company |
| `update(company_id, updates)` | Apply partial updates |
| `search(query_str, limit)` | Search by name/domain |
| `upsert_by_domain(domain, extra_data)` | Insert or update by domain |

#### Job Operations
| Method | Description |
|--------|-------------|
| `create_job(data)` | Insert new job |
| `get_job(job_id)` | Fetch job by UUID |
| `get_jobs(company_id, is_active, limit, offset)` | List jobs with filters |
| `get_job_by_url(company_id, application_url)` | Find job by URL |
| `update_job(job_id, updates)` | Apply partial updates |
| `bulk_upsert_jobs(jobs)` | Batch insert/update jobs |
| `deactivate_missing_jobs(company_id, current_urls)` | Mark removed jobs inactive |
| `search_jobs_by_title(query_str, company_id, limit)` | Search jobs by title |

#### Contact Operations
| Method | Description |
|--------|-------------|
| `create_contact(data)` | Insert new contact |
| `get_contact(contact_id)` | Fetch contact by UUID |
| `get_contacts(company_id, limit, offset)` | List contacts at company |
| `get_contact_by_email(company_id, email)` | Find contact by email |
| `update_contact(contact_id, updates)` | Apply partial updates |
| `bulk_upsert_contacts(contacts)` | Batch insert/update contacts |
| `search_contacts_by_title(query_str, company_id, limit)` | Search by title |

#### News & Research
| Method | Description |
|--------|-------------|
| `upsert_news_article(company_id, url, title, ...)` | Insert/update news article |
| `get_news_articles(company_id, limit)` | List company news |
| `update_news_status(company_id, status, error, blog_url)` | Update news discovery status |
| `save_research_report(company_id, report)` | Save Claude research report |
| `get_research_report(company_id)` | Fetch research report |
| `set_research_status(company_id, status)` | Update research status |
| `set_jobs_scrape_status(company_id, status, error)` | Update scrape status |
| `set_contact_search_status(company_id, status, error)` | Update contact search status |

---

### company_tracking_dao.py
User's tracking relationship with companies.

**Tables:** `company_tracking`

| Method | Description |
|--------|-------------|
| `track_company(user_id, company_id, interest_level, notes)` | Add company to tracking (upsert) |
| `untrack_company(user_id, company_id)` | Remove from tracking |
| `update_tracking(user_id, company_id, interest_level, notes)` | Update tracking fields |
| `get_tracked_company(user_id, company_id)` | Get single tracking record |
| `is_tracking_company(user_id, company_id)` | Check if tracking |
| `get_tracked_companies(user_id, interest_level, limit, offset)` | List tracked companies with details |
| `get_tracked_companies_count(user_id)` | Count by interest level |
| `get_users_tracking_company(company_id)` | Get all users tracking a company |
| `get_priority_companies(user_id)` | Get priority companies with details |

---

### job_tracking_dao.py
User's tracking relationship with jobs and job application timeline.

**Tables:** `job_tracking`, `job_activities`

#### Job Tracking
| Method | Description |
|--------|-------------|
| `track_job(user_id, job_id, status, notes)` | Add job to tracking (upsert) |
| `untrack_job(user_id, job_id)` | Remove from tracking |
| `update_tracking(user_id, job_id, status, notes, applied_at, interview_date, offer)` | Update tracking fields |
| `get_tracked_job(user_id, job_id)` | Get single tracking record |
| `is_tracking_job(user_id, job_id)` | Check if tracking |
| `get_tracked_jobs(user_id, company_id, status, limit, offset)` | List tracked jobs with details |
| `get_tracked_jobs_count_by_status(user_id)` | Count by status |
| `get_jobs_by_company(user_id, company_id)` | Get tracked jobs at company |
| `get_upcoming_interviews(user_id, days_ahead)` | Get interviews in next N days |

#### Job Activities
| Method | Description |
|--------|-------------|
| `create_activity(user_id, job_id, activity_type, title, notes, occurred_at, contact_id, metadata)` | Create timeline event |
| `get_activities(user_id, job_id, limit)` | Get job timeline |
| `get_activities_for_company(user_id, company_id, limit)` | Get activities across company jobs |
| `get_recent_activities(user_id, limit)` | Get recent activities across all jobs |
| `get_activities_by_type(user_id, activity_type, limit)` | Filter activities by type |

---

### contact_tracking_dao.py
User's tracking relationship with contacts, sequence management, and contact timeline.

**Tables:** `contact_tracking`, `sequences`, `contact_activities`

#### Contact Tracking
| Method | Description |
|--------|-------------|
| `track_contact(user_id, contact_id, status, notes, tags)` | Add contact to tracking (upsert) |
| `untrack_contact(user_id, contact_id)` | Remove from tracking |
| `update_tracking(user_id, contact_id, ...)` | Update tracking fields |
| `update_status(user_id, contact_id, status)` | Update status only |
| `get_tracked_contact(user_id, contact_id)` | Get single tracking record |
| `get_tracked_contacts(user_id, status, is_enrolled, sequence_id, limit, offset)` | List with filters |
| `get_contacts_ready_for_next_step()` | Get contacts due for sequence advancement |
| `get_pending_drafts(user_id)` | Get contacts with drafts awaiting approval |

#### Sequences
| Method | Description |
|--------|-------------|
| `create_sequence(user_id, company_id, name, steps, status)` | Create outreach sequence |
| `get_sequence(user_id, company_id)` | Get sequence for user+company |
| `get_sequence_by_id(sequence_id, user_id)` | Get sequence by UUID (validates ownership) |
| `update_sequence(sequence_id, user_id, status, steps, name)` | Update sequence fields (validates ownership) |
| `delete_sequence(sequence_id, user_id)` | Delete sequence (validates ownership) |

#### Enrollment
| Method | Description |
|--------|-------------|
| `enroll_contact(user_id, contact_id, sequence_id, draft_message_id)` | Start contact in sequence |
| `unenroll_contact(user_id, contact_id, new_status)` | Remove from sequence |
| `advance_step(user_id, contact_id, next_step, next_step_at, draft_message_id)` | Move to next step |
| `mark_sent(user_id, contact_id, next_step_at)` | Record message sent, update next step time |
| `mark_exhausted(user_id, contact_id)` | Mark sequence complete |
| `get_enrolled_contacts(sequence_id, user_id)` | Get contacts in sequence (validates ownership) |

#### Contact Activities
| Method | Description |
|--------|-------------|
| `create_activity(user_id, contact_id, activity_type, title, notes, occurred_at, message_id, metadata)` | Create timeline event |
| `get_activities(user_id, contact_id, limit)` | Get contact timeline |
| `get_activities_for_company(user_id, company_id, limit)` | Get activities across company contacts |
| `get_recent_activities(user_id, limit)` | Get recent activities across all contacts |

---

### outreach_messages_dao.py
Outreach message storage and lifecycle.

**Tables:** `outreach_messages`

#### Query
| Method | Description |
|--------|-------------|
| `get_by_id(message_id)` | Fetch message by UUID |
| `get_by_id_and_user(message_id, user_id)` | Fetch with user ownership check |
| `get_by_external_message_id(external_message_id)` | Find by external message ID |
| `get_thread_messages(external_thread_id)` | Get all messages in a thread |
| `get_conversation_with_contact(user_id, contact_id)` | Get message history with contact |
| `get_user_messages(user_id, status, channel, direction, contact_id, limit, offset)` | List with filters |
| `get_drafts_for_user(user_id)` | Get pending drafts |
| `get_bounced_messages(user_id)` | Get bounced messages |
| `has_message_by_external_id(user_id, external_message_id)` | Check if message exists |
| `get_sent_messages_with_thread_ids(user_id, since)` | Get sent messages for inbox monitoring |
| `get_messages_for_sequence(sequence_id)` | Get messages for sequence |
| `count_by_status(user_id)` | Count by status |
| `count_for_contact(user_id, contact_id)` | Count messages to contact |

#### Create/Update
| Method | Description |
|--------|-------------|
| `create(user_id, contact_id, body, ...)` | Create outbound message |
| `create_inbound(user_id, contact_id, body, ...)` | Create inbound message |
| `update_content(message_id, user_id, subject, body)` | Update draft content |
| `delete(message_id, user_id)` | Delete draft message |

#### Status Updates
| Method | Description |
|--------|-------------|
| `mark_queued(message_id, user_id)` | Mark as queued for sending |
| `mark_sent(message_id, external_message_id, external_thread_id)` | Mark as sent |
| `mark_delivered(message_id)` | Mark as delivered |
| `mark_opened(message_id)` | Mark as opened |
| `mark_replied(message_id)` | Mark as replied |
| `mark_bounced(message_id, bounce_type)` | Mark as bounced |
| `mark_failed(message_id, error_message)` | Mark as failed |

---

### outreach_templates_dao.py
Email/message template CRUD.

**Tables:** `outreach_templates`

| Method | Description |
|--------|-------------|
| `get_by_id(template_id)` | Fetch template by UUID |
| `get_user_templates(user_id, channel, category, sort_by, limit, offset)` | List with filters |
| `get_by_category(user_id, category)` | Get templates by category |
| `check_name_exists(user_id, name)` | Check for duplicate name |
| `create(user_id, name, body, subject, channel, category, variables)` | Create template |
| `update(template_id, user_id, name, body, subject, category, variables)` | Update template |
| `increment_usage(template_id)` | Bump usage counter |
| `delete(template_id, user_id)` | Delete template |
| `duplicate(template_id, user_id, new_name)` | Copy template |

---

### users_dao.py
User account management.

**Tables:** `users`

#### Core CRUD
| Method | Description |
|--------|-------------|
| `get_by_id(user_id)` | Fetch user by UUID |
| `get_by_email(email)` | Fetch user by email |
| `get_all_users()` | List all users |
| `get_admin_users()` | List admin users |
| `create(email, password_hash)` | Create user |
| `delete(user_id)` | Delete user |
| `update_user_info(user_id, first_name, last_name, linkedin_url, github_username, phone_number)` | Update profile info |

#### Authentication
| Method | Description |
|--------|-------------|
| `update_last_login(user_id)` | Record login timestamp |
| `update_failed_login(user_id, locked_until)` | Increment failed attempts |
| `reset_failed_login(user_id)` | Clear failed attempts |
| `update_password(user_id, password_hash)` | Update password |
| `set_admin_status(user_id, is_admin)` | Toggle admin flag |

#### Password Reset
| Method | Description |
|--------|-------------|
| `store_password_reset_token(user_id, token_hash, expires_at)` | Store reset token |
| `get_by_reset_token_hash(token_hash)` | Find user by reset token |
| `clear_password_reset_token(user_id)` | Clear reset token |

#### Temporary Password (Invites)
| Method | Description |
|--------|-------------|
| `create_with_temp_password(email, password_hash, expires_at)` | Create invited user |
| `update_password_and_clear_temp(user_id, password_hash)` | Set permanent password |
| `update_temp_password(user_id, password_hash, expires_at)` | Update temp password |

#### Resume
| Method | Description |
|--------|-------------|
| `update_resume(user_id, text, gcs_key, gcs_bucket, file_name, size_bytes)` | Store resume |
| `get_resume(user_id)` | Get resume JSONB |
| `delete_resume(user_id)` | Clear resume |

#### Profile
| Method | Description |
|--------|-------------|
| `get_profile(user_id)` | Get profile JSONB |
| `update_profile(user_id, updates)` | Merge profile updates |
| `replace_profile(user_id, profile)` | Replace entire profile |

#### Gmail
| Method | Description |
|--------|-------------|
| `update_gmail_credentials(user_id, email, access_token, refresh_token, expires_at)` | Store Gmail OAuth |
| `update_gmail_access_token(user_id, access_token, expires_at)` | Refresh access token |
| `get_gmail_credentials(user_id)` | Get Gmail JSONB |
| `clear_gmail_credentials(user_id)` | Disconnect Gmail |
| `get_users_with_gmail_connected()` | List users with Gmail |

#### Context
| Method | Description |
|--------|-------------|
| `get_user_context(user_id)` | Get full user context for agents |

---

### admin_dao.py
Admin operations and platform metrics.

**Tables:** `applications` (onboarding waitlist)

#### Applications
| Method | Description |
|--------|-------------|
| `create_application(email, name, job_search_stage, urgency, current_status, ...)` | Create waitlist application |
| `get_application(application_id)` | Fetch by UUID |
| `get_application_by_email(email)` | Fetch by email |
| `get_applications(status, limit, offset)` | List with filters |
| `get_applications_count(status)` | Count applications |
| `update_application(application_id, status, admin_notes, reviewed_by)` | Update application |
| `exists_by_email(email)` | Check if email exists |

#### Platform Metrics (computed on-demand)
| Method | Description |
|--------|-------------|
| `get_platform_stats()` | Aggregate stats (users, companies, jobs, contacts) |
| `get_problematic_scrapes(limit)` | Companies with failed job scrapes |
| `get_news_discovery_failures(limit)` | Companies with failed news discovery |
| `get_contact_search_failures(limit)` | Companies with failed contact searches |
| `get_sourcing_stats(days)` | Sourcing metrics over N days |

---

### api_usage_dao.py
API usage tracking for quotas and visibility.

**Tables:** `api_usage`

| Method | Description |
|--------|-------------|
| `record_usage(data)` | Record API call |
| `get_monthly_usage(service_type, year, month)` | Global monthly usage |
| `get_daily_usage(service_type, date)` | Global daily usage |
| `get_user_monthly_usage(user_id, service_type, year, month)` | User monthly usage |
| `get_user_daily_usage(user_id, service_type, date)` | User daily usage |
| `get_user_usage_breakdown(user_id, service_type, days)` | User usage by operation |
| `get_usage_breakdown_by_user(service_type, days)` | Usage by user |
| `get_usage_breakdown_by_operation(service_type, days)` | Usage by operation |
| `get_all_services_usage_for_user(user_id, days)` | All services for user |
| `get_detailed_usage_for_user(user_id, service_type, days, limit)` | Detailed usage history |
| `get_platform_usage_summary(days)` | Platform-wide summary |

---

### models.py
Pydantic models for all database entities. See file for full model definitions.

**Core Entities:** `User`, `Company`, `Job`, `Contact`

**Tracking Models:** `CompanyTracking`, `JobTracking`, `ContactTracking`

**Outreach Models:** `Sequence`, `OutreachMessage`, `OutreachTemplate`

**Activity Models:** `JobActivity`, `ContactActivity`

**Admin Models:** `Application`

**Enums:** `ContactStatus`, `JobTrackingStatus`, `CompanyInterestLevel`, `SequenceStatus`, `MessageStatus`, `MessageDirection`, `MessageChannel`
