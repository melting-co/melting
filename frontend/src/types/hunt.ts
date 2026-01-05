// =============================================================================
// Hunt Feature Types
// =============================================================================

export type HuntStatus = 'idle' | 'hunting' | 'complete' | 'error';

export type HuntStep =
  | 'enriching_company'
  | 'company_enriched'
  | 'enrichment_skipped'
  | 'tracking_company'
  | 'company_tracked'
  | 'discovering_jobs'
  | 'jobs_discovered'
  | 'discovering_contacts'
  | 'contacts_discovered'
  | 'matching';

export interface HuntStepEvent {
  step: HuntStep;
  message: string;
  count?: number;
  discovery_status?: 'cached' | 'pending' | 'triggered';
}

export interface JobMatch {
  job_id: string;
  reason: string;
}

export interface ContactMatch {
  contact_id: string;
  reason: string;
}

export interface HuntCompleteEvent {
  company_id: string;
  job_count: number;
  contact_count: number;
}

export interface HuntStartedEvent {
  company_id: string;
}

export interface HuntErrorEvent {
  error: string;
}

// SSE event types
export type HuntSSEEvent =
  | { type: 'hunt_started'; data: HuntStartedEvent }
  | { type: 'step'; data: HuntStepEvent }
  | { type: 'job_match'; data: JobMatch }
  | { type: 'contact_match'; data: ContactMatch }
  | { type: 'hunt_complete'; data: HuntCompleteEvent }
  | { type: 'error'; data: HuntErrorEvent };

// Hunt results for a company (stored/displayed)
export interface HuntResults {
  jobMatches: JobMatch[];
  contactMatches: ContactMatch[];
  completedAt?: string;
}
