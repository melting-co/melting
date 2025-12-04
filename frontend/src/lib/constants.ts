export const API_ENDPOINTS = {
  AUTH: {
    LOGIN: '/api/auth/login',
    LOGOUT: '/api/auth/logout',
    ME: '/api/auth/me',
  },
  COMPANIES: {
    SEARCH: '/api/companies/search',
    APOLLO_SELECT: '/api/companies/apollo/select',
    TRACKED: '/api/companies/tracked/list',
    TRACK: (id: string) => `/api/companies/${id}/track`,
    GET: (id: string) => `/api/companies/${id}`,
    FIND_JOBS: (id: string) => `/api/companies/${id}/find-jobs`,
    FIND_CONTACTS: (id: string) => `/api/companies/${id}/find-contacts`,
  },
  JOBS: {
    TRACKED: '/api/jobs/tracked/list',
    TRACK: (id: string) => `/api/jobs/${id}/track`,
  },
  AGENTS: {
    PROMPT: '/api/agents/company/prompt',
    CONVERSATIONS: '/api/agents/company/conversations',
    CONVERSATION: (id: string) => `/api/agents/company/conversations/${id}`,
    CREATE_CONVERSATION: '/api/agents/company/conversations/create',
    UPDATE_CONVERSATION: (id: string) => `/api/agents/company/conversations/${id}`,
    DELETE_CONVERSATION: (id: string) => `/api/agents/company/conversations/${id}`,
    APPROVAL: '/api/agents/company/approval-response',
  },
  CONTACTS: {
    ENRICH: (id: string) => `/api/contacts/${id}/enrich-apollo`,
    TRACKED: '/api/contacts/tracked/list',
    TRACK: (id: string) => `/api/contacts/${id}/track`,
  },
  USERS: {
    RESUME: '/api/users/resume',
    RESUME_DOWNLOAD: '/api/users/resume/download',
    DETAILS: '/api/users/details',
    CONTEXT: '/api/users/context',
  },
  GMAIL: {
    AUTHORIZE: '/api/gmail/authorize',
    STATUS: '/api/gmail/status',
    DISCONNECT: '/api/gmail/disconnect',
  },
  MESSAGES: {
    LIST_FOR_COMPANY: (companyId: string) => `/api/messages/company/${companyId}`,
    GET: (messageId: string) => `/api/messages/${messageId}`,
    UPDATE: (messageId: string) => `/api/messages/${messageId}`,
    DELETE: (messageId: string) => `/api/messages/${messageId}`,
    SEND: (messageId: string) => `/api/messages/${messageId}/send`,
    BATCH_SEND: '/api/messages/batch-send',
  },
  DASHBOARD: {
    STATS: '/api/dashboard/stats',
  },
  ADMIN: {
    USERS: '/api/admin/users',
    USER: (id: string) => `/api/admin/users/${id}`,
    RESET_PASSWORD: (id: string) => `/api/admin/users/${id}/reset-password`,
    USAGE: '/api/admin/usage',
    USAGE_BY_USER: (service: string) => `/api/admin/usage/${service}/by-user`,
  },
  USAGE: {
    ME: '/api/users/me/usage',
  },
} as const;
