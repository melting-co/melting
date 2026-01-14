export type ApplicationStatus = 'pending' | 'approved' | 'waitlisted';

// Multiple choice field types
export type JobSearchStage = 'actively_interviewing' | 'casually_looking' | 'starting_soon' | 'just_exploring';
export type Urgency = 'asap' | 'within_3_months' | 'just_exploring';
export type CurrentStatus = 'employed' | 'unemployed' | 'freelancing' | 'student';

export interface Application {
  id: string;
  email: string;
  name: string;
  linkedin_url: string | null;
  // Multiple choice fields
  job_search_stage: JobSearchStage;
  urgency: Urgency;
  current_status: CurrentStatus;
  // Optional text fields
  referral_source: string | null;
  additional_info: string | null;
  // Application status
  status: ApplicationStatus;
  reviewed_at: string | null;
  reviewed_by: string | null;
  admin_notes: string | null;
  created_at: string;
}

export interface ApplicationsResponse {
  applications: Application[];
  total: number;
  limit: number;
  offset: number;
}

export interface ApproveResponse {
  user_id: string;
  temp_password: string;
}

// Display labels for MC fields
export const JOB_SEARCH_STAGE_LABELS: Record<JobSearchStage, string> = {
  actively_interviewing: 'Actively interviewing',
  casually_looking: 'Casually looking',
  starting_soon: 'Starting soon',
  just_exploring: 'Just exploring',
};

export const URGENCY_LABELS: Record<Urgency, string> = {
  asap: 'Need a job ASAP',
  within_3_months: 'Within 3 months',
  just_exploring: 'Just exploring options',
};

export const CURRENT_STATUS_LABELS: Record<CurrentStatus, string> = {
  employed: 'Employed',
  unemployed: 'Unemployed',
  freelancing: 'Freelancing',
  student: 'Student',
};
