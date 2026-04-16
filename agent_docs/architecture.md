# Architecture

## Layer Diagram

```
┌─────────────────────────────────────────────────────┐
│                     API LAYER                        │
│  FastAPI Routes (api/routes/)                       │
│  - Request/response handling                        │
│  - Authentication via get_current_user_id           │
│  - Input validation                                 │
│  - NO business logic - only delegation              │
│  ↓ Calls core managers ↓                            │
├─────────────────────────────────────────────────────┤
│                     CORE LAYER                       │
│  Business Logic Managers (core/)                    │
│  - CompanyManager (company CRUD, enrichment)        │
│  - CompanyTrackingManager (tracked companies)       │
│  - JobTrackingManager (tracked jobs, workflow)      │
│  - ContactTrackingManager (tracked contacts)        │
│  - InterviewManager (scheduling, outcomes)          │
│  - SignalsManager (funding, hiring, news)           │
│  - TaskManager (user tasks)                         │
│  - OutreachManager (email drafts, sending)          │
│  - SequenceManager (multi-step campaigns)           │
│  - TemplateManager (email templates)                │
│  - UserManager (user settings, resume)              │
│  - ResumeGeneratorManager (tailored resumes)        │
│  - CoverLetterManager (cover letters)               │
│  - ApplicationManager (application snapshots)       │
│  - AgentManager (agent chat sessions, runs)         │
│  - CaptureManager (data capture)                    │
│  - LinkedinManager (LinkedIn integration)           │
│  - Domain models and exceptions                     │
│  ↓ Uses DAOs for data access ↓                      │
├─────────────────────────────────────────────────────┤
│                      DAO LAYER                       │
│  Data Access Objects (core/dao/)                    │
│  - All inherit from BaseDAO                         │
│  - Database queries and connections                 │
│  - Transaction management                           │
│  - NO business logic - only CRUD                    │
│  ↓ Accesses storage systems ↓                       │
├─────────────────────────────────────────────────────┤
│                   STORAGE LAYER                      │
│  PostgreSQL, GCS, External APIs (Apollo, Gmail)     │
└─────────────────────────────────────────────────────┘
```

## File Structure

```
src/melting/
├── core/                          # Business logic layer
│   ├── auth/                      # Authentication & sessions
│   │   ├── auth_manager.py        # Login, registration, password reset
│   │   ├── auth_middleware.py     # JWT validation, route protection
│   │   ├── auth_utils.py          # Auth helper functions
│   │   ├── auth_config.py         # Auth configuration
│   │   ├── session_utils.py       # Session token management
│   │   ├── user_context.py        # Current user injection
│   │   ├── request_context.py     # Request-scoped context
│   │   └── request_context_cache.py # Request context caching
│   │
│   ├── dao/                       # Data access layer
│   │   ├── base_dao.py            # BaseDAO with connection management
│   │   ├── companies_dao.py
│   │   ├── company_tracking_dao.py
│   │   ├── job_tracking_dao.py
│   │   ├── contact_tracking_dao.py
│   │   ├── interview_dao.py
│   │   ├── signals_dao.py
│   │   ├── pending_signals_dao.py
│   │   ├── tasks_dao.py
│   │   ├── outreach_messages_dao.py
│   │   ├── outreach_templates_dao.py
│   │   ├── users_dao.py
│   │   ├── admin_dao.py
│   │   ├── api_usage_dao.py
│   │   ├── agent_runs_dao.py
│   │   ├── chat_sessions_dao.py
│   │   ├── chat_messages_dao.py
│   │   ├── platform_credits_dao.py
│   │   └── mcp_oauth_dao.py
│   │
│   ├── outreach/                  # Outreach subsystem
│   │   ├── outreach_manager.py    # Email drafts, sending, inbox
│   │   ├── sequence_manager.py    # Multi-step campaigns
│   │   ├── template_manager.py    # Email templates CRUD
│   │   └── template_renderer.py   # Variable substitution
│   │
│   ├── llm/                       # LLM abstraction
│   │   ├── llm_manager.py         # Unified interface
│   │   └── providers/             # OpenAI, Anthropic
│   │
│   ├── agent/                     # Agent chat subsystem
│   │   ├── agent_manager.py       # Session CRUD, run lifecycle, credit checks
│   │   ├── agent_stream.py        # Streaming turn execution, event dispatch
│   │   ├── agent_config.py        # Agent definitions, skill sync
│   │   ├── claude_managed_agent_client.py  # Anthropic Managed Agent SDK wrapper
│   │   ├── tool_handlers.py       # MCP tool routing for agent
│   │   └── models.py              # AgentRun, AgentRunStatus, state machine
│   │
│   ├── usage_tracking/            # API quota tracking
│   │   ├── base_usage_tracker.py
│   │   ├── apollo_usage_tracker.py
│   │   ├── gmail_usage_tracker.py
│   │   └── llm_usage_tracker.py
│   │
│   ├── utils/                     # Pure utilities
│   │   ├── datetime_utils.py
│   │   ├── encryption.py
│   │   ├── jsonb_utils.py
│   │   └── resume_parser.py
│   │
│   ├── events.py                    # Domain event types + EventBus
│   ├── event_subscriptions.py       # Wires events → handlers at startup
│   ├── company_manager.py
│   ├── company_tracking_manager.py
│   ├── job_tracking_manager.py
│   ├── contact_tracking_manager.py
│   ├── interview_manager.py
│   ├── signals_manager.py
│   ├── task_manager.py
│   ├── application_manager.py
│   ├── resume_generator_manager.py
│   ├── cover_letter_manager.py
│   ├── user_manager.py
│   ├── admin_manager.py
│   ├── mcp_oauth_manager.py
│   ├── exceptions.py
│   └── config.py
│
├── api/
│   ├── routes/                    # FastAPI endpoints
│   │   ├── auth.py
│   │   ├── admin.py
│   │   ├── agents.py               # Agent runs, SSE stream
│   │   ├── chat.py                  # Chat sessions, messages
│   │   ├── users.py
│   │   ├── companies.py
│   │   ├── outreach.py
│   │   ├── sequences.py
│   │   ├── signals.py
│   │   ├── tasks.py
│   │   ├── gmail.py
│   │   ├── mcp_oauth.py
│   │   ├── prompts.py
│   │   ├── skills.py
│   │   ├── internal.py
│   │   └── frontend.py
│   └── servers/
│       └── main.py                # FastAPI app + router mounts
│
├── connectors/                    # External API clients
│   ├── apollo_client.py
│   ├── gmail_client.py
│   ├── gcs_client.py
│   └── scraper_client.py
│
├── infra/                         # Infrastructure
│   ├── database.py
│   ├── pool_manager.py
│   ├── logging.py
│   ├── rate_limiter.py
│   ├── client_rate_limiter.py
│   ├── sse.py
│   ├── agent_sse.py              # Multiplexed SSE for agent events
│   ├── sentry.py
│   └── extension_websocket.py
│
├── mcp_server/                    # MCP server for Claude
│   ├── app.py
│   ├── auth.py
│   ├── helpers.py
│   ├── tools/
│   ├── resources/
│   └── prompts/
│
└── tasks/                         # Background jobs
    ├── scheduler.py
    ├── sequence_processing.py
    └── mcp_oauth_cleanup.py

extension/                         # Chrome Extension
├── manifest.json
├── content.js
├── content-main.js
├── esbuild.config.mjs
└── popup/

services/scraper-v2/               # Scraper microservice
├── src/app.py
├── src/api/
├── src/ats/                       # Greenhouse, Lever, Ashby, Dover, YC, Workday, WTTJ
├── src/browser/
├── src/discovery/
├── src/jobs/                      # Job detail extraction
├── src/llm/
└── src/queue/
```

## Domain Concepts

| Entity | Description | Key Fields |
|--------|-------------|------------|
| Company | Target company | domain, name, enrichment data |
| Job | Job listing at company | title, url, location, salary |
| Contact | Person at company | name, email, title, linkedin |
| Sequence | Outreach campaign | steps, templates, timing |
| Template | Email template | subject, body, variables |
| Signal | Company event | type (funding, hiring, news), data |
| Interview | Scheduled interview | date, type, notes, outcome |
| Task | User task | title, due_date, priority, status |
| ChatSession | Agent chat session | model, title, status, ma_session_id |
| AgentRun | Single agent execution | status, model, tokens, cost, session_id |
| ChatMessage | Message in a session | role, content, tool_calls, cost |

## Tracking vs Global

- **Global entities** (companies, jobs, contacts): Shared across users
- **Tracking entities** (user_tracked_*): Per-user tracking with status, notes

## Key Patterns

- **Singletons**: DAOs and managers are module-level singletons
- **Async everywhere**: All I/O is async
- **BaseDAO**: All DAOs inherit from BaseDAO for connection management
- **Fail fast**: No fallbacks, no silent defaults

