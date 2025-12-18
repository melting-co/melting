export type ApplicationStatus = 'pending' | 'approved' | 'waitlisted';

export interface Application {
  id: string;
  email: string;
  name: string;
  linkedin_url: string | null;
  why_join: string;
  current_activities: string;
  background: string;
  looking_for: string;
  job_search_process: string;
  job_priorities: string;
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
