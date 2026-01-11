/** Job entity (from jobs table) */
export interface Job {
  id: string;
  company_id: string;
  title: string;
  description?: string;
  location?: string;
  remote_policy?: RemotePolicy;
  salary_min?: number;
  salary_max?: number;
  salary_currency?: string;
  employment_type?: EmploymentType;
  experience_level?: string;
  department?: string;
  url?: string;
  posted_at?: string;
  created_at: string;
  updated_at: string;
  // Joined data
  company?: {
    id: string;
    name: string;
    domain: string;
  };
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

/** Job with tracking info for pipeline display */
export interface TrackedJob extends Job {
  tracking: {
    id: string;
    status: JobTrackingStatus;
    applied_at?: string;
    notes?: string;
    created_at: string;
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
