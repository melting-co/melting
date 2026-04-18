/**
 * API Endpoints for Melting V2 Backend
 *
 * Matches routes defined in src/melting/api/routes/
 */

export const API_ENDPOINTS = {
  // ==========================================================================
  // APPLICATIONS (/api/admin/applications) - Public access request form
  // ==========================================================================
  APPLICATIONS: {
    SUBMIT: '/api/admin/applications',
  },

  // ==========================================================================
  // AUTH (/api/auth)
  // ==========================================================================
  AUTH: {
    LOGIN: '/api/auth/login',
    LOGOUT: '/api/auth/logout',
    REGISTER: '/api/auth/register',
    ME: '/api/auth/me',
    CHANGE_PASSWORD: '/api/auth/change-password',
    FORGOT_PASSWORD: '/api/auth/forgot-password',
    RESET_PASSWORD: '/api/auth/reset-password',
  },

  // ==========================================================================
  // USERS (/api/users) - Current user profile, resume, stats
  // ==========================================================================
  USERS: {
    ME: '/api/users/me',
    RESUME: '/api/users/me/resume',
    STATS: '/api/users/me/stats',
    USAGE: '/api/users/me/usage',
    CREDITS: '/api/users/me/credits',
    PREFERENCES: '/api/users/me/preferences',
  },

  // ==========================================================================
  // SIGNALS (/api/signals) - Funding and hiring news
  // ==========================================================================
  SIGNALS: {
    RECENT: '/api/signals',
    DAILY_ACTIVITY: '/api/signals/daily-activity',
  },

  // ==========================================================================
  // MCP OAUTH (/api/mcp) - OAuth 2.1 for AI MCP integration
  // ==========================================================================
  MCP: {
    // OAuth consents (authorized clients)
    CONSENTS: '/api/mcp/consents',
    REVOKE_CONSENT: (clientId: string) => `/api/mcp/consents/${encodeURIComponent(clientId)}`,
    // Consent request details (for consent page)
    CONSENT_REQUEST: (requestId: string) => `/api/mcp/consent-request/${requestId}`,
    // Consent approval (POST)
    AUTHORIZE: '/api/mcp/authorize',
  },

  // ==========================================================================
  // COMPANIES (/api/companies) - Global company entities
  // ==========================================================================
  COMPANIES: {
    // Search & CRUD
    SEARCH: '/api/companies', // GET with ?q=
    CREATE: '/api/companies', // POST with {domain}
    GET: (id: string) => `/api/companies/${id}`,
    UPDATE_CAREER_PAGE: (id: string) => `/api/companies/${id}/career-page`,

    // Jobs (nested under company)
    JOBS: (companyId: string) => `/api/companies/${companyId}/jobs`,
    DISCOVER_JOBS: (companyId: string) => `/api/companies/${companyId}/jobs/discover`,
    JOBS_EVENTS: (companyId: string) => `/api/companies/${companyId}/jobs/events`,
    GET_JOB: (jobId: string) => `/api/companies/jobs/${jobId}`,
    ENRICH_JOB: (jobId: string) => `/api/companies/jobs/${jobId}/enrich`,
    ENRICH_JOB_EVENTS: (jobId: string) => `/api/companies/jobs/${jobId}/enrich/events`,

    // Contacts (nested under company)
    CONTACTS: (companyId: string) => `/api/companies/${companyId}/contacts`,
    SEARCH_CONTACTS: (companyId: string) => `/api/companies/${companyId}/contacts/search`,
    GET_CONTACT: (contactId: string) => `/api/companies/contacts/${contactId}`,
    ENRICH_CONTACT: (contactId: string) => `/api/companies/contacts/${contactId}/enrich`,

    // News
    NEWS: (companyId: string) => `/api/companies/${companyId}/news`,

    // Research
    RESEARCH: (companyId: string) => `/api/companies/${companyId}/research`,
  },

  // ==========================================================================
  // TRACKING - COMPANIES (/api/tracking/companies) - User's company tracking
  // ==========================================================================
  TRACKING_COMPANIES: {
    LIST: '/api/tracking/companies',
    LIST_WITH_STATS: '/api/tracking/companies/with-stats',
    COUNTS: '/api/tracking/companies/counts',
    TRACK: '/api/tracking/companies', // POST with {company_id}
    GET: (companyId: string) => `/api/tracking/companies/${companyId}`,
    UNTRACK: (companyId: string) => `/api/tracking/companies/${companyId}`,
    UPDATE_INTEREST: (companyId: string) => `/api/tracking/companies/${companyId}/interest`,
    UPDATE_NOTES: (companyId: string) => `/api/tracking/companies/${companyId}/notes`,
    PURSUIT_STATUS: (companyId: string) => `/api/tracking/companies/${companyId}/pursuit`,
    TIMELINE: (companyId: string) => `/api/tracking/companies/${companyId}/timeline`,
  },

  // ==========================================================================
  // TRACKING - JOBS (/api/tracking/jobs) - User's job pipeline
  // ==========================================================================
  TRACKING_JOBS: {
    LIST: '/api/tracking/jobs',
    STATS: '/api/tracking/jobs/stats',
    UPCOMING_INTERVIEWS: '/api/tracking/jobs/upcoming-interviews',
    PENDING_APPLICATIONS: '/api/tracking/jobs/pending-applications',
    ACTIVITIES: '/api/tracking/jobs/activities',
    COVER_LETTERS: '/api/tracking/jobs/cover-letters',
    TAILORED_RESUMES: '/api/tracking/jobs/tailored-resumes',
    TRACK: '/api/tracking/jobs', // POST with {job_id}
    GET: (jobId: string) => `/api/tracking/jobs/${jobId}`,
    UNTRACK: (jobId: string) => `/api/tracking/jobs/${jobId}`,
    UPDATE_STATUS: (jobId: string) => `/api/tracking/jobs/${jobId}/status`,
    UPDATE_NOTES: (jobId: string) => `/api/tracking/jobs/${jobId}/notes`,
    // Offers
    RECORD_OFFER: (jobId: string) => `/api/tracking/jobs/${jobId}/offer`,
    ACCEPT_OFFER: (jobId: string) => `/api/tracking/jobs/${jobId}/offer/accept`,
    DECLINE_OFFER: (jobId: string) => `/api/tracking/jobs/${jobId}/offer/decline`,
    // Timeline
    TIMELINE: (jobId: string) => `/api/tracking/jobs/${jobId}/timeline`,
    ADD_ACTIVITY: (jobId: string) => `/api/tracking/jobs/${jobId}/activity`,
    OPEN_AND_FILL: (jobId: string) => `/api/tracking/jobs/${jobId}/open-and-fill`,
    SNAPSHOT: (jobId: string) => `/api/tracking/jobs/${jobId}/snapshot`,
    DOCUMENT_RESUME: (jobId: string) => `/api/tracking/jobs/${jobId}/documents/resume`,
    DOCUMENT_COVER_LETTER: (jobId: string) => `/api/tracking/jobs/${jobId}/documents/cover-letter`,
    CLEAR_INTERVIEW: (jobId: string) => `/api/tracking/jobs/${jobId}/interview`,
  },

  // ==========================================================================
  // INTERVIEWS (/api/tracking/interviews) - Dedicated interview tracking
  // ==========================================================================
  INTERVIEWS: {
    LIST: '/api/tracking/interviews',
    UPCOMING: '/api/tracking/interviews/upcoming',
    SCHEDULE: '/api/tracking/interviews',
    GET: (id: string) => `/api/tracking/interviews/${id}`,
    UPDATE: (id: string) => `/api/tracking/interviews/${id}`,
    COMPLETE: (id: string) => `/api/tracking/interviews/${id}/complete`,
    CANCEL: (id: string) => `/api/tracking/interviews/${id}/cancel`,
    UPDATE_NOTES: (id: string) => `/api/tracking/interviews/${id}/notes`,
  },

  // ==========================================================================
  // TRACKING - CONTACTS (/api/tracking/contacts) - User's contact relationships
  // ==========================================================================
  TRACKING_CONTACTS: {
    LIST: '/api/tracking/contacts',
    DRAFTS: '/api/tracking/contacts/drafts',
    ACTIVITIES: '/api/tracking/contacts/activities',
    SCAN_INBOX: '/api/tracking/contacts/scan-inbox',
    TRACK: '/api/tracking/contacts', // POST with {contact_id}
    GET: (contactId: string) => `/api/tracking/contacts/${contactId}`,
    UNTRACK: (contactId: string) => `/api/tracking/contacts/${contactId}`,
    UPDATE: (contactId: string) => `/api/tracking/contacts/${contactId}`,
    UPDATE_NOTES: (contactId: string) => `/api/tracking/contacts/${contactId}/notes`,
    // Temperature
    SET_TEMPERATURE: (contactId: string) => `/api/tracking/contacts/${contactId}/temperature`,
    // Enrollment
    ENROLL: (contactId: string) => `/api/tracking/contacts/${contactId}/enroll`,
    UNENROLL: (contactId: string) => `/api/tracking/contacts/${contactId}/unenroll`,
    PAUSE: (contactId: string) => `/api/tracking/contacts/${contactId}/pause`,
    RESUME: (contactId: string) => `/api/tracking/contacts/${contactId}/resume`,
    ADVANCE_STEP: (contactId: string) => `/api/tracking/contacts/${contactId}/advance`,
    // Messaging
    THREADS: (contactId: string) => `/api/tracking/contacts/${contactId}/threads`,
    CREATE_DRAFT: (contactId: string) => `/api/tracking/contacts/${contactId}/draft`,
    SEND_EMAIL: (contactId: string) => `/api/tracking/contacts/${contactId}/send`,
    // Response
    MARK_RESPONDED: (contactId: string) => `/api/tracking/contacts/${contactId}/responded`,
    // Timeline
    TIMELINE: (contactId: string) => `/api/tracking/contacts/${contactId}/timeline`,
    LOG_ACTIVITY: (contactId: string) => `/api/tracking/contacts/${contactId}/activity`,
  },

  // ==========================================================================
  // SEQUENCES (/api/sequences) - Outreach sequences
  // ==========================================================================
  SEQUENCES: {
    GET_FOR_COMPANY: (companyId: string) => `/api/sequences/company/${companyId}`,
    CREATE_FOR_COMPANY: (companyId: string) => `/api/sequences/company/${companyId}`,
    GET: (sequenceId: string) => `/api/sequences/${sequenceId}`,
    UPDATE: (sequenceId: string) => `/api/sequences/${sequenceId}`,
    DELETE: (sequenceId: string) => `/api/sequences/${sequenceId}`,
    ENROLLMENTS: (sequenceId: string) => `/api/sequences/${sequenceId}/enrollments`,
    RESET_STEP_TEMPLATE: (sequenceId: string, stepNumber: number) =>
      `/api/sequences/${sequenceId}/steps/${stepNumber}/template`,
  },

  // ==========================================================================
  // OUTREACH (/api/outreach) - Templates, drafts, conversations
  // ==========================================================================
  OUTREACH: {
    // Templates
    TEMPLATES: '/api/outreach/templates',
    PLACEHOLDERS: '/api/outreach/templates/placeholders',
    PREVIEW_CONTENT: '/api/outreach/templates/preview-content',
    VALIDATE_TEMPLATE: '/api/outreach/templates/validate',
    GET_TEMPLATE: (templateId: string) => `/api/outreach/templates/${templateId}`,
    UPDATE_TEMPLATE: (templateId: string) => `/api/outreach/templates/${templateId}`,
    DELETE_TEMPLATE: (templateId: string) => `/api/outreach/templates/${templateId}`,
    PREVIEW_TEMPLATE: (templateId: string) => `/api/outreach/templates/${templateId}/preview`,
    DUPLICATE_TEMPLATE: (templateId: string) => `/api/outreach/templates/${templateId}/duplicate`,
    // Sequence Template Preferences (global defaults for sequence steps)
    SEQUENCE_TEMPLATES: '/api/outreach/sequence-templates',
    SET_SEQUENCE_TEMPLATE: (stepNumber: number) => `/api/outreach/sequence-templates/${stepNumber}`,
    // Drafts
    DRAFTS: '/api/outreach/drafts',
    GET_DRAFT: (draftId: string) => `/api/outreach/drafts/${draftId}`,
    UPDATE_DRAFT: (draftId: string) => `/api/outreach/drafts/${draftId}`,
    DELETE_DRAFT: (draftId: string) => `/api/outreach/drafts/${draftId}`,
    // Conversations
    CONVERSATIONS: '/api/outreach/conversations', // GET with ?contact_id=
    GET_MESSAGE: (messageId: string) => `/api/outreach/messages/${messageId}`,
  },

  // ==========================================================================
  // GMAIL (/api/gmail) - OAuth & connection
  // ==========================================================================
  GMAIL: {
    AUTHORIZE: '/api/gmail/authorize',
    CALLBACK: '/api/gmail/callback',
    DISCONNECT: '/api/gmail/disconnect',
    STATUS: '/api/gmail/status',
    TEST_REQUEST_STATUS: '/api/gmail/test-request/status',
    TEST_REQUEST_SUBMIT: '/api/gmail/test-request',
  },

  // ==========================================================================
  // ADMIN (/api/admin) - Admin-only endpoints
  // ==========================================================================
  ADMIN: {
    // Applications (onboarding waitlist)
    APPLICATIONS: '/api/admin/applications',
    APPLICATION: (id: string) => `/api/admin/applications/${id}`,
    APPROVE_APPLICATION: (id: string) => `/api/admin/applications/${id}/approve`,
    REJECT_APPLICATION: (id: string) => `/api/admin/applications/${id}/reject`,
    // Users
    USERS: '/api/admin/users',
    USER: (id: string) => `/api/admin/users/${id}`,
    DEACTIVATE_USER: (id: string) => `/api/admin/users/${id}/deactivate`,
    RESET_PASSWORD: (id: string) => `/api/admin/users/${id}/reset-password`,
    // Stats
    STATS: '/api/admin/stats',
    USAGE: '/api/admin/usage',
    CREDITS_APOLLO: '/api/admin/credits/apollo',
    CREDITS_OPENAI: '/api/admin/credits/openai',
    EXTENSION_STATUS: '/api/admin/extension-status',
    GMAIL_TEST_REQUESTS: '/api/admin/gmail-test-requests',
    RESOLVE_GMAIL_TEST_REQUEST: (id: string) => `/api/admin/gmail-test-requests/${id}/resolve`,
    AGENT_SPEND: '/api/admin/agent-spend',
    AGENT_SPEND_USER: (id: string) => `/api/admin/agent-spend/${id}`,
    SET_CREDITS: (id: string) => `/api/admin/users/${id}/credits`,
    PLATFORM_CREDITS: '/api/admin/credits/platform',
  },

  // ==========================================================================
  // CHAT (/api/chat/sessions) - Agent chat sessions and messages
  // ==========================================================================
  CHAT: {
    LIST: '/api/chat/sessions',
    CREATE: '/api/chat/sessions',
    GET: (id: string) => `/api/chat/sessions/${id}`,
    UPDATE: (id: string) => `/api/chat/sessions/${id}`,
    DELETE: (id: string) => `/api/chat/sessions/${id}`,
    MESSAGES: (id: string) => `/api/chat/sessions/${id}/messages`,
    SEND: (id: string) => `/api/chat/sessions/${id}/messages`,
  },

  // ==========================================================================
  // AGENTS (/api/agents) - Agent runs and SSE streaming
  // ==========================================================================
  AGENTS: {
    RUNS: '/api/agents/runs',
    CANCEL: (id: string) => `/api/agents/runs/${id}/cancel`,
    STREAM: '/api/agents/stream',
  },
} as const;
