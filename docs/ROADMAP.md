# Melting.io Development Roadmap
## From Current State to Production-Ready MVP

> **Last Updated**: November 2025
> **Current Phase**: Phase 2 - Foundation Solidification
> **Target MVP Launch**: Q2 2026

---

## Executive Summary

**Vision**: Build the "Clay.ai for Job Searchers" - an AI-powered job search automation platform.

**Current Status**:
- ✅ Core infrastructure (Jobs, Companies domains)
- ✅ Scraping system (Greenhouse, Lever, Ashby, generic)
- ✅ Apollo.io integration for contact enrichment
- ✅ 97 tests passing (32 E2E + 65 module)

**Next Milestone**: Complete foundation → Build messaging → Ship MVP

---

## Completed Work ✅

### Phase 1: Core Infrastructure (DONE)
- PostgreSQL database with migrations system
- Jobs domain (DAO, Manager, API routes, models)
- Companies domain (DAO, Manager, API routes, models)
- Authentication system with session management
- Test framework (module + E2E tests)
- Exception handling and logging system

### Phase 2a: Scraping System (DONE)
- Job board scrapers (Greenhouse, Lever, Ashby)
- Generic HTML scraper with fallbacks
- Domain finder + career page discovery utilities
- Scraping queue DAO for background processing
- Integration with jobs domain

### Phase 2b: Apollo Integration (DONE)
- Apollo.io client for contact enrichment
- Contacts domain (DAO, Manager, basic routes)
- Database-first caching strategy
- Contact search functionality

**🎯 Current Position**: Ready to solidify foundation and build user-facing features.

---

## Phase 2: Foundation Solidification 🔄
**Timeline**: Weeks 1-2
**Status**: IN PROGRESS

### Goals
Ensure current systems are production-ready before adding complexity.

### Deliverables

#### 1. Test Suite Enhancement ⭐ PRIORITY
**Why**: Fast tests = faster iteration. Good docs = easier development.

**Tasks**:
- [x] Speed optimization for E2E tests ✅
  - DataLinx test runner pattern implemented
  - Pre-configured environment (no redundant setup)
  - Restore pattern for fast isolation
  - 45% faster E2E test execution

- [x] Test runner pattern (DataLinx) ✅
  - Session-scoped fixtures with pre-configured resources
  - Structured logging with timing
  - Helper methods for common operations
  - Early return pattern for failures

- [x] Test documentation ✅
  - `docs/testing_guide.md` updated with test runner pattern
  - `tests/e2e/README.md` created with complete documentation
  - Examples refactored (test_jobs_flow.py, test_workflow_integration.py)
  - Migration guide for converting old tests to new pattern

- [x] Debugging improvements ✅
  - `--info-logs` flag for application-level logs
  - `--test-output` flag for test-level output
  - Comprehensive debugging guide in testing_guide.md

- [ ] Test coverage report
  - Generate coverage reports
  - Identify gaps in coverage
  - Add tests for critical paths

**Acceptance Criteria**:
- ✅ E2E test suite runs in < 30 seconds (achieved ~27s)
- ✅ 30-40% less code per test (via test runner pattern)
- ✅ Clear README in `tests/e2e/` directory
- ✅ Structured logging shows timing for each operation
- [ ] Coverage report accessible via command

---

#### 2. Error Handling Validation
**Why**: Prevent production issues with invalid data.

**Tasks**:
- [ ] Domain/website/career page finder edge cases
  - Test with invalid company names
  - Test with companies that have no website
  - Test with websites that have no career page
  - Test with dead/broken URLs

- [ ] Add proper ValidationException handling
  - Missing company domain → ValidationException (no default!)
  - Invalid URLs → ValidationException
  - Empty responses → SystemOperationException

- [ ] Manual test scenarios
  - Document test cases in `docs/TEST_SCENARIOS.md`
  - Run each scenario manually
  - Record results and edge cases

- [ ] Scraper error handling
  - Handle HTTP errors (404, 500, timeout)
  - Handle malformed HTML
  - Handle missing job data fields
  - Proper logging for debugging

**Acceptance Criteria**:
- All edge cases throw appropriate exceptions
- No silent failures or default values masking errors
- Clear error messages in logs
- Documented test scenarios

---

#### 3. Documentation Update
**Why**: Clear docs = faster onboarding and less confusion.

**Tasks**:
- [ ] Update CLAUDE.md
  - Document current architecture state
  - Add scraping system patterns
  - Add Apollo integration patterns
  - Update layer boundaries with examples

- [ ] Create docs/SCRAPING.md
  - How scrapers work
  - How to add new scrapers
  - Scraping queue system
  - Error handling patterns

- [ ] Create docs/APOLLO_INTEGRATION.md
  - How Apollo integration works
  - Caching strategy details
  - Rate limiting approach
  - Cost optimization patterns

- [ ] Create docs/TEST_SCENARIOS.md
  - Manual test procedures
  - Edge cases to verify
  - Expected behaviors
  - Known limitations

**Acceptance Criteria**:
- New developer can understand architecture in < 30 min
- Scraping system documented with examples
- Apollo integration patterns clear
- Test scenarios documented

---

#### 4. Refactoring & Code Quality
**Why**: Clean code = easier to extend and maintain.

**Tasks**:
- [ ] Review DAO layer consistency
  - Ensure all DAOs use BaseDAO pattern
  - Consistent error handling
  - Consistent return types

- [ ] Review Manager layer consistency
  - Business logic properly encapsulated
  - No DAO leakage to routes
  - Consistent validation patterns

- [ ] Remove dead code
  - Unused imports
  - Commented-out code
  - Deprecated functions

- [ ] Code style consistency
  - Run linter on entire codebase
  - Fix any style violations
  - Ensure async/await consistency

**Acceptance Criteria**:
- No linter errors
- All DAOs follow BaseDAO pattern
- No dead code in main branch
- Consistent patterns across domains

---

## Phase 3: Rate Limiting & Cost Control
**Timeline**: Week 3
**Status**: NOT STARTED

### Goals
Prevent API cost overruns and enable usage tracking.

### Deliverables

#### 1. Rate Limiting Infrastructure

**Database Schema**:
```sql
CREATE TABLE rate_limits (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID REFERENCES users(id),
    api_name VARCHAR(50),  -- "apollo", "openai", "sendgrid"

    -- Limits
    daily_limit INTEGER,

    -- Usage tracking
    used_today INTEGER DEFAULT 0,
    last_reset TIMESTAMP DEFAULT NOW(),

    -- Timestamps
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW(),

    UNIQUE(user_id, api_name)
);

CREATE TABLE api_usage (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID REFERENCES users(id),
    api_name VARCHAR(50),

    -- Usage details
    endpoint VARCHAR(255),
    credits_used INTEGER,
    cost_usd DECIMAL(10, 4),

    -- Context
    request_data JSONB,
    response_summary TEXT,

    -- Timestamps
    created_at TIMESTAMP DEFAULT NOW()
);

CREATE INDEX idx_rate_limits_user_api ON rate_limits(user_id, api_name);
CREATE INDEX idx_api_usage_user_created ON api_usage(user_id, created_at);
```

**Tasks**:
- [ ] Create migration file
- [ ] Update create_database.sql
- [ ] Create RateLimitDAO
- [ ] Create APIUsageDAO
- [ ] Create RateLimitManager
  - `check_limit(user_id, api_name)` → bool
  - `record_usage(user_id, api_name, cost)` → void
  - `get_usage_stats(user_id, api_name)` → dict
  - Daily reset logic

- [ ] Create rate limiting middleware
  - Decorator for routes: `@rate_limit("apollo")`
  - Check before API calls
  - Return 429 if limit exceeded

- [ ] Module tests for rate limiting
- [ ] E2E tests for rate limiting

**Default Limits (MVP)**:
- Apollo.io: 10 searches/day per user (~$10/day max)
- OpenAI: 100 messages/day per user (~$5/day max)
- SendGrid: 50 emails/day per user (~$1/day max)

**Acceptance Criteria**:
- Rate limits enforced on Apollo calls
- Usage tracked in database
- Clear error messages when limit exceeded
- Daily reset works correctly
- Tests pass

---

## Phase 4: User Context Features
**Timeline**: Week 4
**Status**: NOT STARTED

### Goals
Enable users to upload and store personal context (resume, profiles).

### Deliverables

#### 1. Resume Upload & Storage

**Database Schema**:
```sql
ALTER TABLE users ADD COLUMN resume_url TEXT;
ALTER TABLE users ADD COLUMN resume_text TEXT;
ALTER TABLE users ADD COLUMN resume_uploaded_at TIMESTAMP;
ALTER TABLE users ADD COLUMN linkedin_url TEXT;
ALTER TABLE users ADD COLUMN github_url TEXT;
ALTER TABLE users ADD COLUMN portfolio_url TEXT;
ALTER TABLE users ADD COLUMN bio TEXT;
ALTER TABLE users ADD COLUMN preferences JSONB;
```

**Tasks**:
- [ ] Create migration file
- [ ] Update create_database.sql
- [ ] Set up S3/GCS bucket for file storage
  - Configure AWS credentials
  - Create bucket with proper permissions
  - Set up CORS for uploads

- [ ] Create FileStorageManager
  - `upload_resume(user_id, file)` → url
  - `delete_resume(user_id)` → void
  - `get_resume_url(user_id)` → url

- [ ] Create ResumeParser utility
  - Extract text from PDF/DOCX
  - Parse structured data (skills, experience)
  - Store in database

- [ ] Update UsersDAO
  - `update_resume(user_id, url, text)`
  - `update_profile_urls(user_id, linkedin, github, portfolio)`
  - `update_preferences(user_id, preferences)`

- [ ] Update UserManager
  - Business logic for resume upload
  - Validation (file size, type)
  - Text extraction orchestration

- [ ] API routes for user context
  - POST `/api/users/resume` - Upload resume
  - DELETE `/api/users/resume` - Delete resume
  - PUT `/api/users/profile` - Update profile URLs
  - PUT `/api/users/preferences` - Update preferences

- [ ] Module + E2E tests

**Acceptance Criteria**:
- Users can upload PDF/DOCX resumes
- Resume stored in S3/GCS
- Resume text extracted to database
- Profile URLs stored correctly
- Preferences stored as JSONB
- Tests pass

---

#### 2. User Preferences System

**Preferences Schema** (JSONB):
```json
{
  "job_preferences": {
    "titles": ["Backend Engineer", "Full Stack Engineer"],
    "locations": ["San Francisco", "Remote"],
    "salary_min": 150000,
    "company_stages": ["Series A", "Series B"],
    "remote_only": true
  },
  "email_preferences": {
    "tone": "professional",
    "length": "short",
    "template": "cold_outreach"
  },
  "notification_preferences": {
    "email_digest": "daily",
    "new_jobs": true,
    "new_responses": true
  }
}
```

**Tasks**:
- [ ] Define preferences schema
- [ ] Validation logic for preferences
- [ ] API routes for updating preferences
- [ ] Tests

**Acceptance Criteria**:
- Preferences stored and retrievable
- Validation prevents invalid data
- Tests pass

---

## Phase 5: Messaging Feature ⭐
**Timeline**: Weeks 5-6
**Status**: NOT STARTED

### Goals
Enable AI-powered email drafting and sending.

### Deliverables

#### 1. Email Domain Infrastructure

**Database Schema**:
```sql
CREATE TABLE emails (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID REFERENCES users(id),
    contact_id UUID REFERENCES contacts(id),
    job_id UUID REFERENCES jobs(id),

    -- Email content
    subject VARCHAR(500),
    body TEXT,
    tone VARCHAR(50),  -- "professional", "casual", "enthusiastic"
    template VARCHAR(50),  -- "cold_outreach", "referral_request", "follow_up"

    -- Status
    status VARCHAR(50) DEFAULT 'draft',  -- "draft", "sent", "bounced", "replied"

    -- Tracking
    drafted_at TIMESTAMP DEFAULT NOW(),
    sent_at TIMESTAMP,
    opened_at TIMESTAMP,
    replied_at TIMESTAMP,

    -- Timestamps
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE email_templates (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name VARCHAR(100),
    category VARCHAR(50),  -- "cold_outreach", "follow_up", etc.
    subject_template TEXT,
    body_template TEXT,
    tone VARCHAR(50),

    -- Metadata
    created_by UUID REFERENCES users(id),
    is_public BOOLEAN DEFAULT FALSE,
    times_used INTEGER DEFAULT 0,
    avg_response_rate DECIMAL,

    -- Timestamps
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);

CREATE INDEX idx_emails_user_id ON emails(user_id);
CREATE INDEX idx_emails_contact_id ON emails(contact_id);
CREATE INDEX idx_emails_status ON emails(status);
CREATE INDEX idx_email_templates_category ON email_templates(category);
```

**Tasks**:
- [ ] Create migration file
- [ ] Update create_database.sql
- [ ] Create EmailsDAO
  - Basic CRUD operations
  - Search by user, contact, status
  - Update status transitions

- [ ] Create EmailTemplatesDAO
  - CRUD for templates
  - Search by category
  - Update usage stats

- [ ] Create MessageManager
  - `draft_email(user_id, contact_id, job_id, tone)` → Email
  - `regenerate_email(email_id, tone)` → Email
  - `send_email(email_id)` → void
  - `update_status(email_id, status)` → void

**Acceptance Criteria**:
- Database schema created
- DAOs implemented with tests
- Manager implements business logic
- Tests pass

---

#### 2. OpenAI Integration for Email Drafting

**Tasks**:
- [ ] Create/verify OpenAIClient
  - `generate_email(context)` → {subject, body}
  - `improve_resume(resume, job)` → suggestions
  - Error handling and retries

- [ ] Email drafting logic in MessageManager
  - Gather context (user, contact, job, company)
  - Build prompt for GPT-4
  - Generate personalized email
  - Save draft to database

- [ ] Resume advice generation
  - Compare resume vs job requirements
  - Provide specific suggestions
  - Highlight gaps and strengths

- [ ] Rate limiting integration
  - Check OpenAI rate limit before call
  - Record usage in api_usage table
  - Handle limit exceeded gracefully

- [ ] Module + E2E tests

**Email Generation Prompt Pattern**:
```python
prompt = f"""
Draft a personalized cold outreach email.

From: {user.name}
To: {contact.name}, {contact.title} at {company.name}
About: {job.title if job else "Exploring opportunities"}
Tone: {tone}

Context:
- User resume: {user.resume_text[:500]}
- Job description: {job.description if job else "N/A"}
- Company info: {company.description}

Requirements:
- Keep under 150 words
- Mention specific company/job details
- Show genuine interest
- Include clear call-to-action (15min call)
- Professional but personable

Return JSON: {{"subject": "...", "body": "..."}}
"""
```

**Acceptance Criteria**:
- OpenAI client works with GPT-4
- Emails generated with proper context
- Rate limiting enforced
- Resume advice generated
- Tests pass

---

#### 3. Email Sending Integration

**Choose ONE approach** (recommend Gmail API for MVP):

**Option A: Gmail API** (RECOMMENDED)
- Pros: No cost, uses user's own Gmail, good deliverability
- Cons: OAuth setup required, rate limited

**Option B: SendGrid**
- Pros: Simple API, good deliverability, analytics
- Cons: Costs money, requires domain setup

**Option C: Gmail + Application Password**
- Pros: Simple, no OAuth, uses user's Gmail
- Cons: Less secure, Google might block

**Tasks (assuming Gmail API)**:
- [ ] Set up Google Cloud project
  - Enable Gmail API
  - Create OAuth credentials
  - Configure consent screen

- [ ] Create GmailClient
  - OAuth flow for user authorization
  - `send_email(to, subject, body)` → message_id
  - `get_thread(message_id)` → thread info (for tracking replies)
  - Error handling

- [ ] Update MessageManager
  - `send_email(email_id)` uses GmailClient
  - Update email status to "sent"
  - Record sent_at timestamp

- [ ] OAuth routes
  - GET `/api/auth/gmail/authorize` - Start OAuth flow
  - GET `/api/auth/gmail/callback` - Handle callback
  - POST `/api/auth/gmail/revoke` - Revoke access

- [ ] Store OAuth tokens securely
  - Encrypted in database
  - Refresh token logic

- [ ] Rate limiting for sending
  - Enforce daily send limit
  - Record usage

- [ ] Module + E2E tests

**Acceptance Criteria**:
- Users can authorize Gmail access
- Emails sent successfully via Gmail API
- Tokens stored securely
- Rate limiting works
- Tests pass

---

#### 4. Email Templates System

**Tasks**:
- [ ] Create default templates
  - Cold outreach template
  - Follow-up template
  - Referral request template
  - Thank you template

- [ ] Template rendering logic
  - Variable substitution ({{user.name}}, {{company.name}}, etc.)
  - Conditional sections
  - Tone adjustments

- [ ] API routes for templates
  - GET `/api/messages/templates` - List templates
  - GET `/api/messages/templates/:id` - Get template
  - POST `/api/messages/templates` - Create template
  - PUT `/api/messages/templates/:id` - Update template
  - DELETE `/api/messages/templates/:id` - Delete template

- [ ] Template usage tracking
  - Increment times_used when template used
  - Update avg_response_rate based on results

- [ ] Module + E2E tests

**Default Template Example**:
```json
{
  "name": "Cold Outreach - Professional",
  "category": "cold_outreach",
  "tone": "professional",
  "subject_template": "{{user.title}} interested in {{job.title}} at {{company.name}}",
  "body_template": "Hi {{contact.first_name}},\n\nI noticed the {{job.title}} opening at {{company.name}}. With {{user.years_experience}} years of experience in {{user.primary_skill}}, I'm excited about the opportunity to contribute to {{company.value_prop}}.\n\n{{personalized_paragraph}}\n\nWould you have 15 minutes next week to discuss the role?\n\nBest,\n{{user.name}}"
}
```

**Acceptance Criteria**:
- Default templates created
- Template rendering works
- Variables substituted correctly
- API routes functional
- Tests pass

---

#### 5. Messaging API Routes

**Tasks**:
- [ ] POST `/api/messages/draft` - Draft new email
  - Input: contact_id, job_id (optional), tone, template
  - Output: Email draft

- [ ] PUT `/api/messages/:id/regenerate` - Regenerate email
  - Input: tone (optional)
  - Output: Updated email draft

- [ ] POST `/api/messages/:id/send` - Send email
  - Input: email_id
  - Output: Sent confirmation

- [ ] GET `/api/messages` - List user's emails
  - Query params: status, contact_id, limit, offset
  - Output: Paginated emails

- [ ] GET `/api/messages/:id` - Get email details
  - Output: Email with all metadata

- [ ] DELETE `/api/messages/:id` - Delete draft
  - Only works for drafts, not sent emails

- [ ] POST `/api/messages/resume-advice` - Get resume advice
  - Input: job_id
  - Output: Personalized resume suggestions

- [ ] Exception handling with @handle_exceptions()
- [ ] Module + E2E tests for all routes

**Acceptance Criteria**:
- All routes functional
- Proper error handling
- Rate limiting enforced
- Tests pass

---

## Phase 6: Tracking Domain
**Timeline**: Week 7
**Status**: NOT STARTED

### Goals
Enable users to track applications through pipeline stages.

### Deliverables

#### 1. Applications & Tracking Infrastructure

**Database Schema**:
```sql
CREATE TABLE applications (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID REFERENCES users(id),
    job_id UUID REFERENCES jobs(id),
    company_id UUID REFERENCES companies(id),
    contact_id UUID REFERENCES contacts(id),

    -- Pipeline stage
    stage VARCHAR(50) DEFAULT 'researching',
    -- "researching", "contacted", "responded", "interviewing", "offered", "rejected", "accepted"

    -- Timeline
    researched_at TIMESTAMP,
    contacted_at TIMESTAMP,
    responded_at TIMESTAMP,
    interviewing_at TIMESTAMP,
    offered_at TIMESTAMP,
    rejected_at TIMESTAMP,
    accepted_at TIMESTAMP,

    -- Notes
    notes TEXT,

    -- Timestamps
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE application_notes (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    application_id UUID REFERENCES applications(id),
    user_id UUID REFERENCES users(id),

    -- Note content
    note_type VARCHAR(50),  -- "interview", "follow_up", "general"
    content TEXT,

    -- Timestamps
    created_at TIMESTAMP DEFAULT NOW()
);

CREATE INDEX idx_applications_user_id ON applications(user_id);
CREATE INDEX idx_applications_stage ON applications(stage);
CREATE INDEX idx_applications_company_id ON applications(company_id);
CREATE INDEX idx_application_notes_application_id ON application_notes(application_id);
```

**Tasks**:
- [ ] Create migration file
- [ ] Update create_database.sql
- [ ] Create ApplicationsDAO
  - CRUD operations
  - Search by user, stage, company
  - Update stage transitions
  - Get pipeline stats

- [ ] Create ApplicationNotesDAO
  - CRUD operations
  - Get notes for application

- [ ] Create TrackingManager
  - `create_application(user_id, job_id, company_id, contact_id)` → Application
  - `update_stage(application_id, new_stage)` → Application
  - `add_note(application_id, note_type, content)` → Note
  - `get_pipeline_stats(user_id)` → Stats
  - `get_applications_by_stage(user_id, stage)` → List[Application]

- [ ] API routes for tracking
  - POST `/api/tracking/applications` - Create application
  - GET `/api/tracking/applications` - List user's applications
  - GET `/api/tracking/applications/:id` - Get application details
  - PUT `/api/tracking/applications/:id/stage` - Update stage
  - POST `/api/tracking/applications/:id/notes` - Add note
  - GET `/api/tracking/stats` - Get pipeline statistics

- [ ] Module + E2E tests

**Acceptance Criteria**:
- Database schema created
- DAOs implemented
- Manager handles business logic
- API routes functional
- Tests pass

---

#### 2. Analytics & Insights

**Tasks**:
- [ ] Pipeline statistics calculation
  - Total applications by stage
  - Conversion rates (contacted → responded, etc.)
  - Average time between stages
  - Response rate percentage

- [ ] Performance metrics
  - Best performing companies
  - Best performing email templates
  - Best contact days/times

- [ ] Cost metrics
  - Total API costs
  - Cost per response
  - Cost per interview

- [ ] API routes for analytics
  - GET `/api/tracking/analytics` - Full analytics
  - GET `/api/tracking/analytics/funnel` - Funnel stats
  - GET `/api/tracking/analytics/performance` - Performance metrics

- [ ] Module + E2E tests

**Acceptance Criteria**:
- Statistics calculated correctly
- Performance insights generated
- Cost metrics tracked
- API routes functional
- Tests pass

---

## Phase 7: Background Jobs (Celery + Redis)
**Timeline**: Week 8
**Status**: NOT STARTED

### Goals
Enable async processing for scrapers, email sending, and scheduled tasks.

### Deliverables

#### 1. Celery + Redis Setup

**Tasks**:
- [ ] Set up Redis
  - Docker container for local dev
  - Configuration for production

- [ ] Install and configure Celery
  - Create celery app
  - Configure brokers and backends
  - Set up task queues

- [ ] Create task modules
  - `tasks/scraping.py` - Scraping tasks
  - `tasks/emails.py` - Email sending tasks
  - `tasks/analytics.py` - Analytics calculation tasks

- [ ] Background scraping tasks
  - `scrape_company_jobs(company_id)` - Scrape one company
  - `scrape_all_companies()` - Scrape all companies
  - Scheduled daily scraping

- [ ] Background email tasks
  - `send_email_async(email_id)` - Send email
  - `send_follow_ups()` - Scheduled follow-ups

- [ ] Session management with Redis
  - Store user sessions
  - Store form state
  - 7-day TTL

- [ ] Rate limiting with Redis
  - Track API usage counters
  - Reset daily limits

- [ ] Monitoring and logging
  - Celery task monitoring
  - Failed task handling
  - Retry logic

- [ ] Documentation
  - How to run Celery workers
  - How to schedule tasks
  - How to monitor tasks

**Acceptance Criteria**:
- Redis running and configured
- Celery workers running
- Background tasks working
- Sessions stored in Redis
- Rate limiting uses Redis
- Documentation complete

---

## Phase 8: Agent Preparation (LangGraph)
**Timeline**: Weeks 9-10
**Status**: NOT STARTED

### Goals
Prepare agent infrastructure for chat-based interactions.

### Deliverables

#### 1. Agent Tools Layer

**File Structure**:
```
src/melting/agents/
├── tools/
│   ├── __init__.py
│   ├── job_tools.py           # Job search tools
│   ├── contact_tools.py       # Contact search tools
│   ├── company_tools.py       # Company research tools
│   ├── message_tools.py       # Email drafting tools
│   └── tracking_tools.py      # Pipeline tracking tools
└── prompts/
    ├── job_finder_prompt.txt
    ├── contact_search_prompt.txt
    ├── message_drafter_prompt.txt
    └── tracking_agent_prompt.txt
```

**Tasks**:
- [ ] Create tool definitions
  - `@tool` decorators for LangChain
  - Type annotations
  - Clear docstrings

- [ ] Job tools
  - `search_jobs_tool(criteria)` → formatted results
  - `get_job_details_tool(job_id)` → job info
  - `add_job_to_tracking_tool(job_id)` → confirmation

- [ ] Contact tools
  - `search_contacts_tool(company, positions)` → contacts
  - `check_rate_limit_tool(api_name)` → usage info

- [ ] Message tools
  - `draft_email_tool(contact_id, job_id, tone)` → draft
  - `send_email_tool(email_id)` → confirmation
  - `get_resume_advice_tool(job_id)` → advice

- [ ] Tracking tools
  - `create_application_tool(job_id, contact_id)` → application
  - `update_stage_tool(application_id, stage)` → updated
  - `get_pipeline_stats_tool()` → stats

- [ ] Company tools
  - `get_company_info_tool(company_id)` → company data
  - `find_company_tool(name)` → company_id

- [ ] Tests for all tools

**Acceptance Criteria**:
- All tools defined with proper signatures
- Tools call managers (not DAOs directly!)
- Clear docstrings for agent understanding
- Tests pass

---

#### 2. LangGraph Agent Implementation

**Tasks**:
- [ ] Set up LangGraph
  - Install dependencies
  - Configure graph structure
  - State management

- [ ] Create agent prompts
  - System prompts for each domain
  - Few-shot examples
  - Tool usage instructions

- [ ] Implement router agent
  - Route to specialized agents based on context
  - Maintain conversation state
  - Handle multi-turn conversations

- [ ] Specialized agents
  - Job Finder Agent (searches jobs)
  - Contact Search Agent (finds contacts)
  - Message Drafter Agent (drafts emails)
  - Tracking Agent (manages pipeline)

- [ ] Agent API routes
  - POST `/api/agent/chat` - Send message to agent
  - GET `/api/agent/conversation/:id` - Get conversation history
  - DELETE `/api/agent/conversation/:id` - Clear conversation

- [ ] Tests for agent flows

**Acceptance Criteria**:
- LangGraph agents working
- Router correctly delegates to specialized agents
- Conversation state maintained
- API routes functional
- Tests pass

---

## Phase 9: Frontend Development
**Timeline**: Weeks 11-14
**Status**: NOT STARTED

### Goals
Build tab-based UI with chat interface.

### Deliverables

#### 1. Frontend Setup

**Tech Stack**:
- Next.js 14 (App Router)
- TypeScript
- Tailwind CSS
- Shadcn/ui components
- React Query for data fetching
- Zustand for state management

**Tasks**:
- [ ] Initialize Next.js project
  - Set up TypeScript
  - Configure Tailwind
  - Install dependencies

- [ ] Project structure
  ```
  frontend/
  ├── app/
  │   ├── (auth)/
  │   │   ├── login/
  │   │   └── signup/
  │   ├── (dashboard)/
  │   │   ├── jobs/
  │   │   ├── contacts/
  │   │   ├── messages/
  │   │   └── tracking/
  │   └── layout.tsx
  ├── components/
  │   ├── tabs/
  │   ├── chat/
  │   └── shared/
  └── lib/
      ├── api.ts
      └── store.ts
  ```

- [ ] Set up API client
  - Axios/Fetch wrapper
  - Authentication handling
  - Error handling

- [ ] Set up state management
  - Zustand stores
  - React Query configuration

**Acceptance Criteria**:
- Project runs locally
- API client connects to backend
- Basic routing works

---

#### 2. Authentication UI

**Tasks**:
- [ ] Login page
- [ ] Signup page
- [ ] Password reset flow
- [ ] Protected route wrapper
- [ ] Auth state management

**Acceptance Criteria**:
- Users can sign up
- Users can log in
- Session persisted
- Protected routes work

---

#### 3. Tab Components

**Tasks**:
- [ ] Jobs Tab
  - Search form
  - Results display
  - Job cards
  - Add to tracking button

- [ ] Contacts Tab
  - Search form
  - Results display
  - Contact cards
  - Rate limit indicator
  - Cache hit/miss indicator

- [ ] Messages Tab
  - Email draft form
  - Template selector
  - Tone selector
  - Draft preview
  - Send button
  - Resume advice display

- [ ] Tracking Tab
  - Kanban board
  - Application cards
  - Drag-and-drop stage transitions
  - Notes panel
  - Analytics dashboard

**Acceptance Criteria**:
- All tabs functional
- Data fetches from API
- Updates persist to backend
- Loading states shown
- Errors handled gracefully

---

#### 4. Chat Interface

**Tasks**:
- [ ] Chat UI component
  - Message display
  - Input field
  - Send button
  - Typing indicator

- [ ] Chat state management
  - Conversation history
  - Current tab context
  - Websocket/SSE for real-time updates

- [ ] Agent integration
  - Send messages to agent API
  - Display agent responses
  - Show tool usage (e.g., "Searching jobs...")

- [ ] Chat features
  - Clear conversation
  - Copy messages
  - Markdown rendering

**Acceptance Criteria**:
- Chat UI works on all tabs
- Agent responds correctly
- Tool usage visible
- Conversation persisted

---

#### 5. Responsive Design & Polish

**Tasks**:
- [ ] Mobile responsive layouts
- [ ] Loading skeletons
- [ ] Error boundaries
- [ ] Toast notifications
- [ ] Keyboard shortcuts
- [ ] Accessibility (ARIA labels, keyboard navigation)

**Acceptance Criteria**:
- Works on mobile and desktop
- Good loading states
- Accessible UI
- Pleasant UX

---

## Phase 10: MVP Polish & Launch Prep
**Timeline**: Weeks 15-16
**Status**: NOT STARTED

### Goals
Final polish and preparation for beta launch.

### Deliverables

#### 1. Onboarding Flow

**Tasks**:
- [ ] Welcome screen
- [ ] Resume upload step
- [ ] Profile setup step
- [ ] Preferences setup step
- [ ] Tutorial/walkthrough
- [ ] Sample data for demo

**Acceptance Criteria**:
- New users onboarded smoothly
- Tutorial explains key features
- Sample data helps users understand value

---

#### 2. Documentation & Help

**Tasks**:
- [ ] User documentation
  - How to use each tab
  - How to draft emails
  - How to track applications

- [ ] Help center
  - FAQ
  - Troubleshooting guide
  - Video tutorials (optional)

- [ ] In-app help
  - Tooltips
  - Help icons
  - Context-sensitive help

**Acceptance Criteria**:
- Users can self-serve for common questions
- Clear documentation available
- In-app help accessible

---

#### 3. Performance & Security

**Tasks**:
- [ ] Performance optimization
  - Database query optimization
  - Frontend bundle size optimization
  - Image optimization
  - Caching strategy

- [ ] Security audit
  - OWASP top 10 review
  - SQL injection prevention
  - XSS prevention
  - CSRF protection
  - Rate limiting on auth endpoints
  - Secrets management review

- [ ] Error monitoring setup
  - Sentry or similar
  - Error tracking
  - Performance monitoring

**Acceptance Criteria**:
- Pages load quickly
- No critical security issues
- Error monitoring active

---

#### 4. Beta Launch

**Tasks**:
- [ ] Deploy to production environment
  - Set up AWS/GCP infrastructure
  - Database migration
  - Environment configuration

- [ ] Invite beta users (10-20 people)
  - Friends, colleagues
  - Tech job seekers

- [ ] Gather feedback
  - User interviews
  - Usage analytics
  - Bug reports

- [ ] Iterate based on feedback
  - Fix critical bugs
  - Improve UX based on feedback
  - Add missing features

**Acceptance Criteria**:
- Production deployment successful
- Beta users actively using product
- Feedback collected and prioritized

---

## Phase 11+: Future Roadmap (Post-MVP)

### Short Term (Months 4-6)

**1. Advanced Features**
- Email sequences and follow-ups
- Company research agent (web scraping + AI)
- Advanced analytics dashboard
- Export features (CSV, Excel)
- Email tracking (opens, clicks)

**2. Integrations**
- LinkedIn integration
- Indeed integration
- More ATS scrapers (Workday, etc.)
- Calendar integration for scheduling

**3. Growth Features**
- Referral program
- Template marketplace
- Public templates library
- Team collaboration (optional)

### Medium Term (Months 7-12)

**1. Workflow Automation**
- Visual workflow builder
- Pre-built workflow templates
- Scheduled workflows
- Conditional logic

**2. AI Enhancements**
- Resume optimization AI
- Interview prep AI
- Salary negotiation coach
- Skills gap analysis

**3. Platform Expansion**
- Chrome extension
- Mobile app (optional)
- Public API
- Zapier integration

### Long Term (Year 2+)

**1. Enterprise Features**
- Team accounts
- Admin dashboard
- Custom branding
- SSO integration

**2. Marketplace**
- Template marketplace
- Workflow marketplace
- Community features

**3. Advanced Intelligence**
- Predictive analytics
- Response likelihood scoring
- Job match scoring
- Career path planning

---

## Success Metrics

### Product Metrics
- **User Activation**: % who complete onboarding
- **Engagement**: Daily/weekly active users
- **Retention**: 7-day, 30-day retention
- **Feature Adoption**: % using each feature
- **NPS**: Net Promoter Score

### Business Metrics (Future)
- **MRR**: Monthly Recurring Revenue
- **Conversion**: Free → Paid
- **Churn**: Monthly churn rate
- **CAC**: Customer Acquisition Cost
- **LTV**: Lifetime Value

### Usage Metrics
- Jobs searched per user
- Contacts found per user
- Emails drafted per user
- Response rate (how well emails perform)
- Time to first offer

---

## Technical Debt & Maintenance

### Ongoing
- [ ] Regular security updates
- [ ] Dependency updates
- [ ] Performance monitoring
- [ ] Database backups
- [ ] Log rotation and archival

### Quarterly
- [ ] Code quality review
- [ ] Architecture review
- [ ] Test coverage improvement
- [ ] Documentation updates

---

## Risk Mitigation

### Technical Risks
- **API rate limits**: Aggressive caching, multiple sources
- **API cost overruns**: Rate limiting, usage monitoring
- **Data quality**: Validation, error handling
- **Scale**: Database optimization, caching strategy

### Product Risks
- **User adoption**: Clear value prop, good UX
- **Competition**: Focus on niche, move fast
- **Privacy concerns**: Clear privacy policy, data security

### Business Risks
- **Market timing**: Launch quickly, iterate
- **Funding**: Bootstrap-friendly approach
- **Team**: Clear documentation, good architecture

---

## Current Focus (Next 2 Weeks)

**Week 1-2: Foundation Solidification**
1. Speed up test suite
2. Add clear test documentation
3. Validate error handling edge cases
4. Update docs (CLAUDE.md, new docs)
5. Code cleanup and refactoring

**Goal**: Rock-solid foundation before building on top.

---

## Questions to Answer

- [ ] S3 vs GCS for file storage?
- [ ] Gmail API vs SendGrid for email sending?
- [ ] Deployment platform (AWS vs GCP vs Vercel)?
- [ ] Monitoring solution (Sentry vs Datadog)?
- [ ] Analytics tool (Mixpanel vs Amplitude)?

---

**Last Updated**: November 2025
**Next Review**: After Phase 2 completion
