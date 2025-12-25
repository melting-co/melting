export type CompanySource = 'local' | 'apollo';

export interface Company {
  id?: string;           // Local DB ID (present if source='local')
  apollo_id?: string;    // Apollo org ID (present if source='apollo')
  name: string;
  domain?: string;
  industry?: string;
  employee_count?: number;
  company_size?: string; // Backend field
  description?: string;
  logo_url?: string;
  city?: string;
  state?: string;
  country?: string;
  location?: string;     // Backend field (combined location)
  source: CompanySource;
}

export type JobScrapeStatus = 'queued' | 'processing' | 'completed' | 'complete' | 'complete_no_jobs' | 'failed';
export type ContactsSearchStatus = 'queued' | 'complete' | 'failed';

export interface TrackedCompany extends Omit<Company, 'source'> {
  id: string;            // Always present for tracked companies
  tracked_at?: string;   // May not be present from basic company endpoint
  status?: CompanyStatus; // May not be present from basic company endpoint
  notes?: string;
  source: 'local';       // Always local for tracked companies
  messages_count?: number; // Count of messages for tab badge
  job_scrape_status?: JobScrapeStatus; // Career scrape status (queued, processing, completed, etc.)
  last_job_scrape_at?: string; // When jobs were last fetched
  last_contacts_search_at?: string; // When contacts were last searched
  contacts_search_status?: ContactsSearchStatus; // Contacts search status
}

export type CompanyStatus = 'researching' | 'outreach_started' | 'in_conversation' | 'interviewing' | 'offer' | 'rejected' | 'paused';
