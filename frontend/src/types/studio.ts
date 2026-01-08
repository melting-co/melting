// =============================================================================
// Studio Session Types
// =============================================================================

export interface StudioSession {
  id: string;
  user_id: string;
  contact_id: string;
  company_id: string;
  job_id?: string;
  sequence_enrollment_id?: string;
  draft?: StudioDraft;
  draft_id?: string;  // ID of persisted draft in email_messages table
  hooks_used: string[];
  message_count: number;
  created_at: string;
  updated_at: string;
}

export interface StudioDraftLink {
  url: string;
  label: string;
}

export interface StudioDraft {
  subject: string;
  body: string;
  include_resume: boolean;
  links: StudioDraftLink[] | null;
}

export interface StudioDraftResponse {
  draft: StudioDraft;
  hooks_used: string[];
  explanation: string;
}

export interface StudioSendResponse {
  status: 'sent';
  to: string;
}

// =============================================================================
// Studio Context (Contact/Company info for display)
// =============================================================================

export interface StudioContactInfo {
  id: string;
  first_name: string;
  last_name: string;
  email: string;
  title?: string;
}

export interface StudioCompanyInfo {
  id: string;
  name: string;
  domain?: string;
}

// =============================================================================
// Chat History
// =============================================================================

export interface StudioChatMessage {
  role: 'user' | 'assistant';
  content: string;
  timestamp: string;
}
