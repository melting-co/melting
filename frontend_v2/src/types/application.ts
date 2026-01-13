export type ApplicationStatus = 'pending' | 'approved' | 'rejected';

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
