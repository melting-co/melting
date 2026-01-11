/** Contact entity (from contacts table) */
export interface Contact {
  id: string;
  company_id: string;
  first_name: string;
  last_name: string;
  email?: string;
  linkedin_url?: string;
  title?: string;
  department?: string;
  seniority?: string;
  phone?: string;
  location?: string;
  created_at: string;
  updated_at: string;
  // Joined data
  company?: {
    id: string;
    name: string;
    domain: string;
  };
}

/** Contact tracking record (from contact_tracking table) */
export interface ContactTracking {
  id: string;
  user_id: string;
  contact_id: string;
  company_id: string;
  status: ContactTrackingStatus;
  sequence_id?: string;
  sequence_step?: number;
  notes?: string;
  created_at: string;
  updated_at: string;
  // Computed
  is_enrolled: boolean;
  // Joined data
  contact?: Contact;
}

export type ContactTrackingStatus =
  | 'identified'        // Contact found, not yet enrolled
  | 'enrolled'          // In a sequence, no draft yet
  | 'draft_pending'     // Draft ready for review
  | 'awaiting_response' // Email sent, waiting for reply
  | 'responded'         // Contact replied
  | 'converted'         // Successful outcome (meeting scheduled, etc.)
  | 'unsubscribed'      // Contact asked to stop
  | 'bounced';          // Email bounced

/** Contact with tracking info */
export interface TrackedContact extends Contact {
  tracking: {
    id: string;
    status: ContactTrackingStatus;
    sequence_id?: string;
    sequence_step?: number;
    notes?: string;
    is_enrolled: boolean;
  };
  sequence_progress?: {
    current_step: number;
    total_steps: number;
    sequence_name: string;
    last_action?: string;
    next_action_date?: string;
  };
}

/** Draft email pending review */
export interface PendingDraft {
  id: string;
  contact_id: string;
  contact: {
    first_name: string;
    last_name: string;
    email: string;
    title?: string;
    company_name: string;
  };
  sequence: {
    name: string;
    step: number;
    total_steps: number;
  };
  subject: string;
  body: string;
  created_at: string;
}
