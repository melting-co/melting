/** Job entity (from jobs table) */
export interface Job {
  id: string;
  company_id: string;
  title: string;
  location?: string;
  department?: string;
  seniority?: string;
  employment_type?: EmploymentType;
  remote_policy?: RemotePolicy;
  salary_min?: number;
  salary_max?: number;
  salary_currency?: string;
  application_url: string;
  source?: string;
  external_id?: string;
  is_active?: boolean;
  posted_at?: string;
  discovered_at?: string;
  enrichment?: JobEnrichment;
  enrichment_status?: 'processing' | 'complete' | 'failed';
  enriched_at?: string;
  created_at: string;
  updated_at: string;
  // Joined data
  company?: {
    id: string;
    name: string;
    domain: string;
  };
}

/** Salary info from enrichment */
export interface EnrichmentSalary {
  min?: number | null;
  max?: number | null;
  currency?: string;
}

/** Experience years from enrichment */
export interface EnrichmentExperience {
  min?: number | null;
  max?: number | null;
}

/** Additional data extracted by LLM */
export interface EnrichmentAdditionalData {
  employment_type?: string;
  department?: string;
  equity?: boolean | string;
  benefits?: string[];
  visa_sponsorship?: boolean;
  remote_policy?: string;
  reports_to?: string;
  team_size?: string;
  company_funding?: string;
  skills?: string[];
  education?: string;
  travel?: string;
  start_date?: string;
  [key: string]: unknown; // Allow other fields the LLM may extract
}

/** Job enrichment data extracted from job page */
export interface JobEnrichment {
  description?: string;
  requirements?: string[];
  salary?: EnrichmentSalary | null;
  experience_years?: EnrichmentExperience | null;
  additional_data?: EnrichmentAdditionalData;
}

export type RemotePolicy = 'remote' | 'hybrid' | 'onsite';
export type EmploymentType = 'full_time' | 'part_time' | 'contract' | 'internship';

/** Job tracking record (from job_tracking table) */
export interface JobTracking {
  id: string;
  user_id: string;
  job_id: string;
  company_id: string;
  status: JobTrackingStatus;
  applied_at?: string;
  notes?: string;
  created_at: string;
  updated_at: string;
  // Joined data
  job?: Job;
}

export type JobTrackingStatus =
  | 'saved'
  | 'applied'
  | 'interviewing'
  | 'offer'
  | 'rejected'
  | 'withdrawn';

/** Application automation state */
export type ApplicationState = 'draft' | 'submitted' | 'failed' | null;

/** Saved application form data for auto-fill */
export interface ApplicationDraft {
  fill_values: Record<string, unknown>;
  form_structure: Record<string, unknown>;
  created_at?: string;
  updated_at?: string;
}

export interface ApplicationSnapshotField {
  label: string | null;
  value: string | null;
  type: string | null;
  file_key: string | null;
}

export interface ApplicationSnapshotDocument {
  file_name: string;
  download_url: string;
}

export interface ApplicationSnapshotCoverLetter {
  text: string;
  generated_at: string | null;
}

export interface ApplicationSnapshot {
  job_id: string;
  job_title: string | null;
  company_name: string | null;
  status: string;
  applied_at: string | null;
  submitted_at: string | null;
  form_url: string | null;
  fields: ApplicationSnapshotField[];
  documents: {
    resume: ApplicationSnapshotDocument | null;
    cover_letter: ApplicationSnapshotCoverLetter | null;
  };
}

export interface CoverLetterSummary {
  job_id: string;
  job_title: string | null;
  company_name: string | null;
  company_logo_url: string | null;
  generated_at: string | null;
  text: string;
  text_preview: string;
  status: string | null;
  application_state: string | null;
}

export interface TailoredResumeSummary {
  job_id: string;
  job_title: string | null;
  company_name: string | null;
  company_logo_url: string | null;
  generated_at: string | null;
  text: string;
  text_preview: string;
  status: string | null;
  application_state: string | null;
}

/** Job with tracking info for pipeline display */
export interface TrackedJob extends Job {
  tracking: {
    status: JobTrackingStatus;
    applied_at?: string | null;
    interview_date?: string | null;
    notes?: string | null;
    offer?: Record<string, unknown> | null;
    created_at?: string;
    // Application automation fields
    form_url?: string | null;
    application_state?: ApplicationState;
    application_draft?: ApplicationDraft | null;
    application_submitted_at?: string | null;
    application_error?: string | null;
  };
  // Next interview if any
  next_interview?: {
    date: string;
    type: string;
    with?: string;
  };
}

/** Pipeline summary for dashboard */
export interface PipelineSummary {
  saved: number;
  applied: number;
  interviewing: number;
  offer: number;
  rejected: number;
  next_event?: {
    type: 'interview' | 'follow_up';
    date: string;
    company_name: string;
    description: string;
  };
}

// =============================================================================
// Interview Types
// =============================================================================

export type InterviewType =
  | 'phone_screen'
  | 'technical'
  | 'onsite'
  | 'behavioral'
  | 'final'
  | 'informational'
  | 'other';

export type InterviewOutcome = 'passed' | 'failed' | 'pending' | 'moved_forward';

export type InterviewStatus = 'scheduled' | 'completed' | 'cancelled' | 'rescheduled';

export interface Interview {
  id: string;
  user_id: string;
  job_id?: string;
  company_id: string;
  contact_id?: string;
  scheduled_at: string;
  duration_minutes: number;
  location?: string;
  interview_type: InterviewType;
  round_number: number;
  status: InterviewStatus;
  outcome?: InterviewOutcome;
  outcome_notes?: string;
  prep_notes?: string;
  notes?: string;
  created_at: string;
  updated_at: string;
}

// =============================================================================
// Offer Types
// =============================================================================

export interface JobOffer {
  salary?: number;
  equity?: string;
  bonus?: number;
  deadline?: string;
  start_date?: string;
  status: 'pending' | 'accepted' | 'declined';
  accepted_at?: string;
  declined_at?: string;
  decline_reason?: string;
  recorded_at: string;
}

// =============================================================================
// Activity/Timeline Types
// =============================================================================

export type ActivityType =
  | 'tracked'
  | 'status_change'
  | 'interview_scheduled'
  | 'interview_completed'
  | 'offer_received'
  | 'offer_accepted'
  | 'offer_declined'
  | 'note_added'
  | 'custom';

export interface JobActivity {
  id: string;
  job_id: string;
  activity_type: ActivityType;
  title: string;
  notes?: string;
  metadata?: Record<string, unknown>;
  occurred_at: string;
  created_at: string;
}

// =============================================================================
// Extended Tracked Job (with full tracking details)
// =============================================================================

export interface FullTrackedJob extends Job {
  tracking: {
    id: string;
    status: JobTrackingStatus;
    applied_at?: string | null;
    interview_date?: string | null;
    notes?: string | null;
    offer_details?: JobOffer | null;
    created_at: string;
    updated_at: string;
    // Application automation fields
    form_url?: string | null;
    application_state?: ApplicationState;
    application_draft?: ApplicationDraft | null;
    application_submitted_at?: string | null;
    application_error?: string | null;
  };
  interviews: Interview[];
  activities: JobActivity[];
  company: {
    id: string;
    name: string;
    domain: string;
    logo_url?: string;
  };
}
