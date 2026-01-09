// =============================================================================
// Enums / Status Types
// =============================================================================

export type SequenceStatus = 'draft' | 'active' | 'paused' | 'completed';
export type EnrollmentStatus =
  | 'active'  // Ready for draft generation
  | 'draft_pending'  // Draft ready for review
  | 'awaiting_response'  // Sent, waiting for reply
  | 'paused'  // User paused
  | 'engaged'  // Contact replied
  | 'exhausted'  // No response, sequence completed
  | 'bounced'  // Email bounced
  | 'error';  // Generation error
export type JobStatus =
  | 'interested'
  | 'applied'
  | 'interviewing'
  | 'offer'
  | 'rejected'
  | 'withdrawn';
export type JobPriority = 'low' | 'medium' | 'high';

// =============================================================================
// Job Pipeline Types
// =============================================================================

export type EnrichmentStatus = 'in_progress' | 'completed' | 'failed' | null;

export interface JobSalary {
  min?: number;
  max?: number;
  currency?: string;
}

export interface JobAdditionalData {
  skills?: string[];
  benefits?: string[];
  education?: string;
  equity?: boolean;
  remote_policy?: string;
  employment_type?: string;
  visa_sponsorship?: boolean;
  team_size?: string;
  reports_to?: string;
}

export interface JobDetails {
  description?: string;
  requirements?: string[];
  salary?: JobSalary;
  additional_data?: JobAdditionalData;
}

export interface TrackedJob {
  id: string;
  job_id: string;
  title: string;
  company_name: string;
  company_id: string;
  status: JobStatus;
  priority: JobPriority;
  match_score?: number;
  match_reasons?: string[];
  interview_date?: string;
  applied_at?: string;
  notes?: string;
  application_url: string;
  recent_activities: JobActivity[];
  created_at: string;
  updated_at: string;
  // Basic job fields from jobs table
  location?: string;
  remote_policy?: string;
  employment_type?: string;
  department?: string;
  // Enrichment fields
  enrichment_status?: EnrichmentStatus;
  job_details?: JobDetails;
}

export interface JobActivity {
  id: string;
  activity_type: string;
  details: Record<string, unknown>;
  created_at: string;
}

// =============================================================================
// Sequence Types
// =============================================================================

export interface Sequence {
  id: string;
  company_id: string;
  name: string;
  template_type: string;
  status: SequenceStatus;
  personalization_level: 'full' | 'light' | 'templates_only';
  steps: SequenceStep[];
  enrolled_count: number;
  completed_count: number;
  responded_count: number;
  pending_draft_count: number;
  created_at: string;
  updated_at: string;
}

export interface SequenceStep {
  step_number: number;
  delay_days: number;
  email_type: string;
  template_id?: string;
  use_personalization: boolean;
}

export interface SequenceEnrollment {
  id: string;
  sequence_id: string;
  contact_id: string;
  current_step: number;
  status: EnrollmentStatus;
  draft_message_id?: string;
  draft?: {
    id: string;
    subject: string;
    body_text: string;
    status: string;
    created_at: string;
    updated_at: string;
  };
  next_step_at?: string;
  last_sent_at?: string;  // When last message was sent (for "Sent X days ago" display)
  completed_at?: string;  // When enrollment was completed/exited
  contact: EnrollmentContact;
  relationship?: ContactRelationship;
  step_info?: {
    step_number: number;
    total_steps: number;
    email_type: string;
  };
}

export interface EnrollmentContact {
  id: string;
  first_name: string;
  last_name: string;
  email?: string;
  title?: string;
  linkedin_url?: string;
  enriched_at?: string;
}

export interface ContactRelationship {
  id: string;
  user_id: string;
  contact_id: string;
  notes: string | null;
  tags: string[];
  how_we_met: string | null;
  can_refer_me: boolean;
  is_starred: boolean;
  is_engaged: boolean;
  engaged_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface EngagedContact {
  id: string; // contact_relationship id
  contact_id: string;
  first_name: string;
  last_name: string;
  email: string | null;
  title: string | null;
  linkedin_url: string | null;
  enriched_at: string | null;
  is_engaged: boolean;
  engaged_at: string;
  notes: string | null;
  tags: string[];
  is_starred: boolean;
  can_refer_me: boolean;
  how_we_met: string | null;
  company_id?: string;
  company_name?: string;
  /** Direction of the most recent message: 'sent' means user sent last (awaiting response), 'received' means contact replied last */
  last_message_direction?: 'sent' | 'received' | null;
}

// =============================================================================
// API Response Types
// =============================================================================

export interface SequenceWithEnrollments {
  sequence: Sequence;
  enrollments: SequenceEnrollment[];
  stats: {
    total_enrolled: number;
    active: number;
    draft_pending: number;
    exited: number;  // Renamed from 'completed'
    engaged: number;  // Contacts who replied (is_engaged = true)
  };
}

export interface DraftResponse {
  draft: {
    subject: string;
    body: string;
    generated_at?: string;
  };
  contact: EnrollmentContact;
  step_info: {
    step_number: number;
    total_steps: number;
    email_type: string;
  };
}

// =============================================================================
// Notification Types
// =============================================================================

export interface NotificationCounts {
  pending_drafts: number;
  needs_reply: number;
  total: number;
}
