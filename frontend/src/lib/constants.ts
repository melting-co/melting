export const API_ENDPOINTS = {
  APPLICATIONS: {
    SUBMIT: '/api/applications/submit',
    LIST: '/api/applications',
    GET: (id: string) => `/api/applications/${id}`,
    UPDATE: (id: string) => `/api/applications/${id}`,
    APPROVE: (id: string) => `/api/applications/${id}/approve`,
    WAITLIST: (id: string) => `/api/applications/${id}/waitlist`,
    RESEND_INVITE: (id: string) => `/api/applications/${id}/resend-invite`,
  },
  AUTH: {
    LOGIN: '/api/auth/login',
    LOGOUT: '/api/auth/logout',
    ME: '/api/auth/me',
    CHANGE_PASSWORD: '/api/auth/change-password',
    FORGOT_PASSWORD: '/api/auth/forgot-password',
    RESET_PASSWORD: '/api/auth/reset-password',
  },
  COMPANIES: {
    SEARCH: '/api/companies/search',
    APOLLO_SELECT: '/api/companies/apollo/select',
    TRACKED: '/api/companies/tracked',
    TRACK: (id: string) => `/api/companies/${id}/track`,
    GET: (id: string) => `/api/companies/${id}`,
    // Jobs and contacts nested under company
    JOBS: (id: string) => `/api/companies/${id}/jobs`,
    DISCOVER_JOBS: (id: string) => `/api/companies/${id}/jobs/discover`,
    JOB_EVENTS: (id: string) => `/api/companies/${id}/jobs/events`,
    CONTACTS: (id: string) => `/api/companies/${id}/contacts`,
    DISCOVER_CONTACTS: (id: string) => `/api/companies/${id}/contacts/discover`,
    // Research reports
    RESEARCH: (id: string) => `/api/companies/${id}/research`,
    GENERATE_RESEARCH: (id: string) => `/api/companies/${id}/research`,
    RESEARCH_EVENTS: (id: string) => `/api/companies/${id}/research/events`,
    // News discovery
    NEWS: (id: string) => `/api/companies/${id}/news`,
    DISCOVER_NEWS: (id: string) => `/api/companies/${id}/news/discover`,
    NEWS_EVENTS: (id: string) => `/api/companies/${id}/news/events`,
    // Engaged contacts
    ENGAGED_CONTACTS: (id: string) => `/api/companies/${id}/engaged`,
  },
  REPORTS: {
    DISCOVERY: (limit: number) => `/api/reports/discovery?limit=${limit}`,
  },
  JOBS: {
    TRACKED: '/api/pipeline/jobs/tracked',
    TRACK: (id: string) => `/api/pipeline/jobs/${id}/track`,
    ENRICH: (id: string) => `/api/jobs/${id}/enrich`,
    ENRICH_EVENTS: (id: string) => `/api/jobs/${id}/enrich/events`,
  },
  AGENTS: {
    PROMPT: '/api/agents/company/prompt',
    CONVERSATIONS: '/api/agents/company/conversations',
    CONVERSATION: (id: string) => `/api/agents/company/conversations/${id}`,
    CREATE_CONVERSATION: '/api/agents/company/conversations/create',
    UPDATE_CONVERSATION: (id: string) => `/api/agents/company/conversations/${id}`,
    DELETE_CONVERSATION: (id: string) => `/api/agents/company/conversations/${id}`,
  },
  PROFILE_AGENT: {
    PROMPT: '/api/agents/profile/prompt',
    CONVERSATIONS: '/api/agents/profile/conversations',
    CONVERSATION: (id: string) => `/api/agents/profile/conversations/${id}`,
    CREATE_CONVERSATION: '/api/agents/profile/conversations/create',
    UPDATE_CONVERSATION: (id: string) => `/api/agents/profile/conversations/${id}`,
    DELETE_CONVERSATION: (id: string) => `/api/agents/profile/conversations/${id}`,
    CANCEL: (id: string) => `/api/agents/profile/conversations/${id}/cancel`,
  },
  CONTACTS: {
    ENRICH: (id: string) => `/api/contacts/${id}/enrich`,
    RELATIONSHIP: (id: string) => `/api/contacts/${id}/relationship`,
    TOGGLE_STARRED: (id: string) => `/api/contacts/${id}/relationship/toggle-starred`,
    TOGGLE_ENGAGED: (id: string) => `/api/contacts/${id}/relationship/toggle-engaged`,
  },
  USERS: {
    SETTINGS: '/api/users/settings',
    RESUME: '/api/users/resume',
    RESUME_DOWNLOAD: '/api/users/resume/download',
    INFO: '/api/users/info',
    PREFERENCES: '/api/users/preferences',
    CONTEXT: '/api/users/context',
    PROFILE: '/api/users/profile',
    GENERATE_PROFILE: '/api/users/profile/generate',
  },
  PIPELINE: {
    STATS: '/api/pipeline/stats',
    // Company-scoped job pipeline
    GET_JOBS: (companyId: string) => `/api/pipeline/companies/${companyId}/jobs`,
    ADD_JOBS: (companyId: string) => `/api/pipeline/companies/${companyId}/jobs`,
    UPDATE_JOB: (companyId: string, jobId: string) =>
      `/api/pipeline/companies/${companyId}/jobs/${jobId}`,
    REMOVE_JOB: (companyId: string, jobId: string) =>
      `/api/pipeline/companies/${companyId}/jobs/${jobId}`,
    ADD_ACTIVITY: (companyId: string, jobId: string) =>
      `/api/pipeline/companies/${companyId}/jobs/${jobId}/activities`,
    GET_TIMELINE: (companyId: string, jobId: string) =>
      `/api/pipeline/companies/${companyId}/jobs/${jobId}/timeline`,
    SCHEDULE_INTERVIEW: (companyId: string, jobId: string) =>
      `/api/pipeline/companies/${companyId}/jobs/${jobId}/interview`,
  },
  SEQUENCE: {
    // Sequence CRUD
    GET: (companyId: string) => `/api/outreach/companies/${companyId}/sequence`,
    CREATE: (companyId: string) => `/api/outreach/companies/${companyId}/sequence`,
    UPDATE: (companyId: string) => `/api/outreach/companies/${companyId}/sequence`,
    DELETE: (companyId: string) => `/api/outreach/companies/${companyId}/sequence`,
    ACTIVATE: (companyId: string) => `/api/outreach/companies/${companyId}/sequence/activate`,
    PAUSE: (companyId: string) => `/api/outreach/companies/${companyId}/sequence/pause`,
    // Enrollments
    ENROLL: (companyId: string) => `/api/outreach/companies/${companyId}/sequence/enroll`,
    GET_ENROLLMENT: (companyId: string, enrollmentId: string) =>
      `/api/outreach/companies/${companyId}/sequence/enrollments/${enrollmentId}`,
    UNENROLL: (companyId: string, enrollmentId: string) =>
      `/api/outreach/companies/${companyId}/sequence/enrollments/${enrollmentId}`,
    PAUSE_ENROLLMENT: (companyId: string, enrollmentId: string) =>
      `/api/outreach/companies/${companyId}/sequence/enrollments/${enrollmentId}/pause`,
    RESUME_ENROLLMENT: (companyId: string, enrollmentId: string) =>
      `/api/outreach/companies/${companyId}/sequence/enrollments/${enrollmentId}/resume`,
    // Draft management
    GET_DRAFT: (companyId: string, enrollmentId: string) =>
      `/api/outreach/companies/${companyId}/sequence/enrollments/${enrollmentId}/draft`,
    UPDATE_DRAFT: (companyId: string, enrollmentId: string) =>
      `/api/outreach/companies/${companyId}/sequence/enrollments/${enrollmentId}/draft`,
    SKIP_STEP: (companyId: string, enrollmentId: string) =>
      `/api/outreach/companies/${companyId}/sequence/enrollments/${enrollmentId}/skip`,
    REGENERATE_DRAFT: (companyId: string, enrollmentId: string) =>
      `/api/outreach/companies/${companyId}/sequence/enrollments/${enrollmentId}/regenerate`,
    ADVANCE_FROM_ACTIVE: (companyId: string, enrollmentId: string) =>
      `/api/outreach/companies/${companyId}/sequence/enrollments/${enrollmentId}/advance-from-active`,
    // Templates
    TEMPLATES: '/api/outreach/sequence-templates',
    // Notifications
    NOTIFICATIONS_BY_COMPANY: '/api/outreach/notifications/by-company',
  },
  GMAIL: {
    AUTHORIZE: '/api/gmail/authorize',
    DISCONNECT: '/api/gmail/disconnect',
  },
  MESSAGES: {
    LIST_FOR_COMPANY: (companyId: string) => `/api/messages/company/${companyId}`,
    CONVERSATION: (contactId: string) => `/api/messages/contact/${contactId}/conversation`,
    GET: (messageId: string) => `/api/messages/${messageId}`,
    UPDATE: (messageId: string) => `/api/messages/${messageId}`,
    DELETE: (messageId: string) => `/api/messages/${messageId}`,
    SEND_DRAFT: (messageId: string) => `/api/messages/${messageId}/send`,
    SEND: '/api/messages/send',
    BATCH_SEND: '/api/messages/batch-send',
  },
  ADMIN: {
    USERS: '/api/admin/users',
    USER: (id: string) => `/api/admin/users/${id}`,
    RESET_PASSWORD: (id: string) => `/api/admin/users/${id}/reset-password`,
    USAGE: '/api/admin/usage',
    USAGE_BY_USER: (service: string) => `/api/admin/usage/${service}/by-user`,
    SCRAPING_PROBLEMS: '/api/admin/scraping/problems',
    NEWS_FAILURES: '/api/admin/news-failures',
    NEWS_FAILURE_RESOLVE: (companyId: string) => `/api/admin/news-failures/${companyId}/resolve`,
    NEWS_FAILURE_RETRY: (companyId: string) => `/api/admin/news-failures/${companyId}/retry`,
  },
  USAGE: {
    ME: '/api/users/me/usage',
  },
  TEMPLATES: {
    LIST: '/api/templates',
    GET: (id: string) => `/api/templates/${id}`,
    CREATE: '/api/templates',
    UPDATE: (id: string) => `/api/templates/${id}`,
    DELETE: (id: string) => `/api/templates/${id}`,
    DUPLICATE: (id: string) => `/api/templates/${id}/duplicate`,
    FAVORITE: (id: string) => `/api/templates/${id}/favorite`,
    PREVIEW: (id: string) => `/api/templates/${id}/preview`,
    PREVIEW_CONTENT: '/api/templates/preview',
    VALIDATE: '/api/templates/validate',
  },
  HUNT: {
    START: (companyId: string) => `/api/hunt/${companyId}`,
    EVENTS: (companyId: string) => `/api/hunt/${companyId}/events`,
    RESULTS: (companyId: string) => `/api/hunt/${companyId}/results`,
    CHAT: (companyId: string) => `/api/hunt/${companyId}/chat`,
    CHAT_EVENTS: (companyId: string) => `/api/hunt/${companyId}/chat/events`,
  },
  STUDIO: {
    CREATE_SESSION: '/api/studio/sessions',
    GET_SESSION: (sessionId: string) => `/api/studio/sessions/${sessionId}`,
    DELETE_SESSION: (sessionId: string) => `/api/studio/sessions/${sessionId}`,
    GENERATE_DRAFT: (sessionId: string) => `/api/studio/sessions/${sessionId}/generate`,
    CHAT: (sessionId: string) => `/api/studio/sessions/${sessionId}/chat`,
    SAVE_DRAFT: (sessionId: string) => `/api/studio/sessions/${sessionId}/draft`,
  },
} as const;
