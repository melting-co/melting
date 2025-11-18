# Melting.io - Deployment Roadmap

**Status**: Pre-deployment planning
**Created**: 2025-11-14
**Goal**: Get to production deployment

---

## Overview

This document outlines the work needed to get Melting.io from its current "pretty good state" to production deployment. Tasks are organized by domain and priority.

---

## 1. SCRAPING INFRASTRUCTURE

### Core Requirements (Blocking Deployment)

- [ ] **Scraper for in-house company career pages**
  - Need generic scraper that works across different company website structures
  - Should handle common patterns (job listings, pagination, filters)
  - Extract: job title, location, description, posting date, job ID

- [ ] **Job page finder filtering**
  - Add method to filter out inactive job pages (404s, empty pages)
  - Detect pages with zero jobs vs temporarily down
  - Mark companies with no active job pages

- [ ] **Specific job listing scraper**
  - Scrape individual job detail pages: `company_x/jobs/job_id`
  - Extract full job description, requirements, benefits
  - Handle different URL patterns per company

### Stretch Goals

- [ ] **Builtin.com scraper**
  - Scrape tech company jobs from Builtin
  - Categories: software, data, product, etc.

- [ ] **Y Combinator scraper**
  - Scrape YC company job boards
  - Work With Us pages
  - YC Jobs platform integration

- [ ] **Daily reporting scrapers**
  - Startups.gallery daily jobs
  - Builtin daily updates
  - LinkedIn company pages
  - Aggregate new job postings daily

---

## 2. APOLLO.IO INTEGRATION

### Core Methods (Needed for Contact Discovery)

- [ ] **Get company endpoint**
  - `apollo_client.get_company(domain)` or `get_company(name)`
  - Return company metadata: size, industry, location, description
  - Cache company data in `companies` table

- [ ] **Get contacts endpoint**
  - `apollo_client.search_contacts(company, positions, seniority)`
  - Already have basic implementation, verify completeness
  - Ensure proper caching (DB-first strategy)

- [ ] **Enrich contact endpoint**
  - `apollo_client.enrich_contact(email)` or `enrich_contact(contact_id)`
  - Get additional contact details (phone, socials, bio)
  - Update cached contact data

### Stretch Goals

- [ ] **Explore other Apollo endpoints**
  - Company search by criteria
  - Contact sequences
  - Email verification
  - Job postings API (if available)

---

## 3. DATABASE

### Core Requirements

- [ ] **Create database backup strategy**
  - Automated daily backups
  - Point-in-time recovery capability
  - Backup storage location (S3?)
  - Restore testing procedure

- [ ] **Database integrity scan**
  - Verify schema matches `create_database.sql`
  - Check for orphaned records (foreign key violations)
  - Validate data types and constraints
  - Report on data quality issues

---

## 4. TESTING

### Test Infrastructure Improvements

- [ ] **Add more test modes**
  - What modes are missing? (Document needed test scenarios)
  - Mocked vs real API tests
  - Performance tests

- [ ] **Multi-threaded testing**
  - Test concurrent requests
  - Race condition detection
  - Load testing for API endpoints

- [ ] **Improve E2E test coverage**
  - Full user workflows (job search → contacts → messaging)
  - Error handling scenarios
  - Edge cases (empty results, rate limits, API failures)

### Scraping Test Suite (Separate)

- [ ] **Test scraping 100s of companies**
  - Create dedicated scraping test suite
  - Test across different company sizes and structures
  - Measure success rates and failure patterns
  - Performance benchmarks (time per company)

---

## 5. USER INFORMATION & TRACKING

### Core User Features

- [ ] **Resume upload and storage**
  - Upload endpoint: POST `/api/users/resume`
  - Store file in S3: `s3://melting-resumes/users/{user_id}/resume.pdf`
  - Extract text for search: save to `users.resume_text`
  - Validation: max 5MB, PDF/DOCX only

- [ ] **Basic "add-ons" section**
  - What are add-ons? (Clarify: preferences, skills, certifications?)
  - UI section for additional user profile data
  - Storage strategy

- [ ] **MY JOBS integration**
  - User-specific job tracking per user
  - Save/bookmark jobs
  - Application status tracking
  - Notes on each job

- [ ] **MY CONTACTS integration**
  - User-specific contact tracking
  - Link contacts to companies and jobs
  - Interaction history
  - Notes per contact

- [ ] **MY COMPANIES integration**
  - User-specific company tracking
  - Target companies list
  - Company research notes
  - Application history per company

### Data Model Considerations

- Need `user_jobs` junction table (user_id, job_id, status, notes, created_at)
- Need `user_contacts` junction table (user_id, contact_id, status, notes, created_at)
- Need `user_companies` junction table (user_id, company_id, interest_level, notes, created_at)

---

## 6. MESSAGING

### Core Email Features

- [ ] **SendGrid or Gmail API integration**
  - Choose provider (SendGrid for bulk, Gmail for personal?)
  - API key setup
  - Sending infrastructure

- [ ] **Email templates**
  - Basic outreach template
  - Follow-up template
  - Thank you / post-interview template
  - Template variables (name, company, job title, etc.)

- [ ] **Email drafts**
  - Save draft emails before sending
  - Edit/preview functionality
  - Link drafts to jobs/contacts

- [ ] **Email sending**
  - Send email via API
  - Track sent emails in database
  - Delivery status tracking
  - Bounce/failure handling

### Advanced Features

- [ ] **Personalization messaging (LLM or Agent)**
  - Rough brainstorming needed
  - Options:
    - **LLM integration**: GPT-4 drafts personalized emails based on job/company/contact
    - **Agent-based**: Message Drafter Agent with tools
  - Input: job description, company info, contact info, user resume
  - Output: personalized email draft

---

## 7. CODE AUDIT

### Areas to Audit

- [ ] **Architecture compliance**
  - Verify all routes follow API → Manager → DAO pattern
  - No direct DAO access from routes or tools
  - Proper async/await usage throughout

- [ ] **Security review**
  - Exception handling (no leaked secrets in error messages)
  - Input validation on all endpoints
  - SQL injection prevention (using parameterized queries)
  - XSS prevention in frontend (when integrated)

- [ ] **Performance optimization**
  - Database query optimization (indexes, N+1 queries)
  - Caching strategy review
  - Rate limiting effectiveness

- [ ] **Code quality**
  - Remove dead code
  - Consistent error handling
  - Proper logging throughout
  - Type hints complete

- [ ] **Cost monitoring**
  - Verify Apollo API caching is working (80-90% cache hit rate)
  - OpenAI usage tracking
  - S3 storage costs

---

## 8. AGENT INFRASTRUCTURE + TOOLS

### Agent Framework

- [ ] **Build agent execution infrastructure**
  - Agent registry and loading
  - Tool registration pattern
  - Conversation state management
  - Multi-turn agent conversations

- [ ] **Build agent tools library**
  - Job search tools
  - Contact discovery tools
  - Company research tools
  - Email drafting tools
  - Tracking/analytics tools

### Agent Implementation

- [ ] **Job Finder Agent**
  - Parse user input for job criteria
  - Execute job searches
  - Return formatted results

- [ ] **Lead Generator Agent**
  - Find hiring managers via Apollo
  - Respect rate limits and caching
  - Return contact lists

- [ ] **Company Research Agent**
  - Scrape company info
  - LLM-powered company analysis
  - Generate company profiles

- [ ] **Message Drafter Agent**
  - Draft personalized emails
  - Resume optimization advice
  - Email improvement suggestions

- [ ] **Tracking Agent**
  - Application pipeline management
  - Analytics and insights
  - Status updates

### Agent Integration

- [ ] **Connect agents to frontend**
  - Chat interface for agent interactions
  - Streaming responses (SSE)
  - Agent result visualization

---

## 9. FRONTEND INTEGRATION

### API Integration

- [ ] **Connect React frontend to backend APIs**
  - API client setup (axios/fetch)
  - Authentication flow (JWT)
  - Error handling

- [ ] **Implement all tabs**
  - Jobs Tab (search, browse, MY JOBS)
  - Companies Tab (search, research, MY COMPANIES)
  - Contacts Tab (search, discover, MY CONTACTS)
  - Messages Tab (drafts, sent, templates)
  - Tracking Tab (pipeline, analytics)

- [ ] **Agent chat interface**
  - Chat UI component
  - Streaming message display
  - Agent selection
  - Conversation history

### State Management

- [ ] **Setup state management**
  - Redux/Zustand/Context for global state
  - User session management
  - Cached data strategy

---

## 10. DOCUMENTATION + CI/CD

### Documentation

- [ ] **API documentation**
  - OpenAPI/Swagger spec for all endpoints
  - Request/response examples
  - Authentication guide

- [ ] **Setup guide**
  - Local development setup
  - Environment variables
  - Database setup
  - Test running

- [ ] **Architecture documentation**
  - Update CLAUDE.md with latest patterns
  - Domain diagrams
  - Data flow diagrams

- [ ] **Deployment documentation**
  - Deployment process
  - Environment configuration
  - Monitoring and logging
  - Incident response

### CI/CD Pipeline

- [ ] **Setup CI/CD**
  - GitHub Actions or similar
  - Automated testing on PR
  - Automated deployment to staging
  - Production deployment workflow

- [ ] **Testing automation**
  - Run module tests on every commit
  - Run E2E tests on staging deploy
  - Code coverage reporting

- [ ] **Monitoring setup**
  - Error tracking (Sentry?)
  - Performance monitoring (APM)
  - Log aggregation
  - Alerting for critical errors

---

## 11. DEPLOYMENT

### Infrastructure Setup

- [ ] **Choose hosting provider**
  - AWS, GCP, Azure, Heroku, Railway?
  - Database hosting (RDS, managed PostgreSQL)
  - S3 setup for file storage

- [ ] **Environment configuration**
  - Production environment variables
  - Secrets management (AWS Secrets Manager, etc.)
  - Database connection pooling

- [ ] **Domain and SSL**
  - Domain registration (melting.io)
  - SSL certificate setup
  - DNS configuration

### Deployment Execution

- [ ] **Deploy backend**
  - Build and deploy API server
  - Database migration to production
  - Environment variables configured

- [ ] **Deploy frontend**
  - Build React app
  - Deploy to CDN or hosting
  - Configure API endpoints

- [ ] **Post-deployment verification**
  - Smoke tests on production
  - Monitor error rates
  - Verify all features working

---

## Priority Levels

### P0 (Blocking Deployment)
- Scraping infrastructure (core)
- Apollo integration (get company, get contacts)
- User tracking (MY JOBS, MY CONTACTS, MY COMPANIES)
- Email sending (basic)
- Code audit (security)
- CI/CD pipeline
- Deployment infrastructure

### P1 (Critical for MVP)
- Resume upload
- Email templates
- Database backups
- E2E test coverage
- API documentation
- Agent infrastructure

### P2 (Can Ship Without)
- Advanced scraping (YC, Builtin, daily reports)
- Apollo enrich contact
- Multi-threaded testing
- Message personalization (LLM)
- Full agent suite

---

## Estimated Timeline

**Week 1-2**: Scraping + Apollo + User Tracking
**Week 3**: Messaging + Code Audit
**Week 4**: Agent Infrastructure + Frontend Integration
**Week 5**: Testing + Documentation
**Week 6**: CI/CD + Deployment

**Target Deployment**: 6 weeks from now

---

## Notes

- Current state: "Pretty good" - core infrastructure is solid
- Key focus: Don't over-engineer, ship MVP first
- Remember: DB-first caching for Apollo (cost savings)
- All I/O must be async
- Follow strict API → Manager → DAO pattern
- Test incrementally as you build
