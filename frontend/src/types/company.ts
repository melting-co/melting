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

// Job enrichment types
export type EnrichmentStatus = 'in_progress' | 'completed' | 'failed';

export interface JobSalary {
  min?: number;
  max?: number;
  currency?: string;
}

export interface JobExperienceYears {
  min?: number;
  max?: number;
}

export interface JobAdditionalData {
  skills?: string[];
  benefits?: string[];
  education?: string;
  equity?: boolean;
  remote_policy?: string;
  company_funding?: string;
  employment_type?: string;
  visa_sponsorship?: boolean;
  team_size?: string;
}

export interface JobDetails {
  description?: string;
  requirements?: string[];
  salary?: JobSalary;
  experience_years?: JobExperienceYears;
  additional_data?: JobAdditionalData;
}

export interface Job {
  id: string;
  title: string;
  location?: string;
  posted_at?: string;
  application_url?: string;
  department?: string;
  employment_type?: string;
  experience_level?: string;
  salary_range?: string;
  is_active?: boolean;
  is_tracked?: boolean;
  tracking_status?: string;
  // Enrichment fields
  job_details?: JobDetails;
  enrichment_status?: EnrichmentStatus;
  enrichment_error?: string;
}

// =============================================================================
// Company Research Report Types
// =============================================================================

export interface ResearchKeyFacts {
  founded?: string;
  headquarters?: string;
  team_size?: string;
  funding_total?: string;
  funding_stage?: string;
  key_customers?: string[];
  industry?: string;
}

export interface CompanyResearchReport {
  executive_summary: string;
  key_facts: ResearchKeyFacts;
  leadership: string;
  products_technology: string;
  funding_investors: string;
  customers_use_cases: string;
  market_competition: string;
  culture: string;
  strategic_outlook: string;
  sources: string[];
}

export interface CompanyResearchResponse {
  report: CompanyResearchReport | null;
  generated_at: string | null;
  is_stale: boolean;
}

// =============================================================================
// Company News Types
// =============================================================================

export type NewsStatus = 'processing' | 'completed' | 'failed' | null;

export interface NewsArticle {
  id: string;
  title: string;
  url: string;
  summary: string;
  published_date: string | null;
}

export interface CompanyNewsResponse {
  articles: NewsArticle[];
  count: number;
  blog_url: string | null;
  news_status: NewsStatus;
  news_error: string | null;
  news_last_updated_at: string | null;
}
