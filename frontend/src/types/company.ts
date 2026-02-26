/** Company entity (from companies table) */
export interface Company {
  id: string;
  name: string;
  domain: string;
  description?: string;
  industry?: string;
  location?: string;
  employee_count?: number;
  founded_year?: number;
  funding_stage?: string;
  total_funding?: number;
  linkedin_url?: string;
  careers_page_url?: string;
  logo_url?: string;
  /** When contacts were last searched via Apollo */
  last_contacts_search_at?: string;
  /** When jobs were last scraped */
  last_jobs_scrape_at?: string;
  /** Job scraping status */
  jobs_scrape_status?: 'queued' | 'processing' | 'complete' | 'failed';
  /** News discovery status */
  news_status?: 'processing' | 'completed' | 'failed' | null;
  /** News discovery error message */
  news_error?: string;
  /** Discovered blog URL */
  blog_url?: string;
  /** When news was last updated */
  news_updated_at?: string;
  created_at: string;
  updated_at: string;
}

/** News article (from company_news table) */
export interface NewsArticle {
  id: string;
  company_id: string;
  article_url: string;
  headline?: string;
  published_date?: string;
  /** Content preview (~500 chars) */
  tldr?: string;
  discovered_at: string;
}

/** Company tracking record (from company_tracking table) */
export interface CompanyTracking {
  id: string;
  user_id: string;
  company_id: string;
  status: CompanyTrackingStatus;
  priority: CompanyPriority;
  notes?: string;
  created_at: string;
  updated_at: string;
  // Joined data
  company?: Company;
}

export type CompanyTrackingStatus =
  | 'interested'
  | 'researching'
  | 'pursuing'
  | 'archived';

export type CompanyPriority = 'low' | 'medium' | 'high';

/** Company with tracking info for dashboard display */
export interface TrackedCompany extends Company {
  tracking: {
    status: CompanyTrackingStatus;
    priority: CompanyPriority;
    notes?: string;
  };
  stats: {
    jobs_saved: number;
    contacts_enrolled: number;
    drafts_pending: number;
  };
  /** Activity score 1-5 for sorting (higher = more recent activity) */
  activityScore: number;
  /** Most recent signal for this company */
  latestSignal?: Signal;
}

/** Source-specific signal data */
export interface SignalData {
  /** Funding fields */
  amount?: string;
  round?: string;
  lead_investor?: string;
  /** Hiring fields */
  job_count?: number;
  job_titles?: string[];
  /** YC fields */
  yc_batch?: string;
  headcount?: string;
}

/** Signal - funding/hiring news */
export interface Signal {
  id: string;
  type: 'funding' | 'hiring' | 'news';
  company_id: string | null;
  company_name: string;
  company_domain: string;
  logo_url?: string;
  title: string;
  description?: string;
  date: string;
  url?: string;
  /** Number of roles matching user's profile (for hiring signals) */
  matchingRoles?: number;
  /** Actionable insight for the user */
  insight?: string;
  /** Whether this company is already tracked by the user */
  isTracked?: boolean;
  /** Signal source (techcrunch, yc, builtin_nyc, etc.) */
  source?: string;
  /** Source-specific data fields */
  data?: SignalData;
}
