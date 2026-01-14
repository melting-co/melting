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

  // Relationship state
  temperature?: 'cold' | 'warm' | 'hot';
  is_starred?: boolean;
  notes?: string | null;
  tags?: string[];
  how_we_met?: string | null;
  can_refer_me?: boolean;

  // Communication history
  times_contacted?: number;
  last_contacted_at?: string | null;
  last_response_at?: string | null;

  // Sequence enrollment
  sequence_id?: string | null;
  enrollment_status?: string | null;
  current_step?: number;
  next_step_at?: string | null;
  draft_message_id?: string | null;
  gmail_thread_ids?: string[];
  error_message?: string | null;
  error_count?: number;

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
  | 'paused'            // Sequence paused by user
  | 'responded'         // Contact replied
  | 'converted'         // Successful outcome (meeting scheduled, etc.)
  | 'unsubscribed'      // Contact asked to stop
  | 'bounced';          // Email bounced

export type ContactWarmth = 'cold' | 'warm' | 'hot';

/** Contact with tracking info */
export interface TrackedContact extends Contact {
  tracking: {
    id: string;
    status: ContactTrackingStatus;
    warmth: ContactWarmth;
    sequence_id?: string;
    sequence_step?: number;
    notes?: string;
    is_enrolled: boolean;
    last_contact_at?: string;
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

/** Contact activity types for timeline */
export type ContactActivityType =
  | 'contact_added'
  | 'email_sent'
  | 'email_received'
  | 'email_opened'
  | 'call_logged'
  | 'meeting_scheduled'
  | 'meeting_completed'
  | 'sequence_enrolled'
  | 'sequence_step'
  | 'sequence_completed'
  | 'warmth_changed'
  | 'note_added'
  | 'custom';

/** Contact activity for timeline */
export interface ContactActivity {
  id: string;
  contact_id: string;
  activity_type: ContactActivityType;
  title: string;
  notes?: string;
  occurred_at: string;
  metadata?: Record<string, unknown>;
}

/** Message (email) associated with a contact */
export interface ContactMessage {
  id: string;
  contact_id: string;
  direction: 'sent' | 'received';
  subject: string;
  body: string;
  body_preview: string;
  source: 'manual' | 'sequence' | 'gmail';
  status: 'draft' | 'sent' | 'replied' | 'received' | 'bounced';
  sent_at: string;
  opened_at?: string;
  replied_at?: string;
  sequence_step?: number;
  gmail_thread_id?: string;
}

/** Sequence enrollment for a contact */
export interface ContactSequenceEnrollment {
  id: string;
  contact_id: string;
  sequence_id: string;
  sequence_name: string;
  status: 'active' | 'paused' | 'completed' | 'removed';
  current_step: number;
  total_steps: number;
  enrolled_at: string;
  completed_at?: string;
  next_step_at?: string;
  steps: {
    step_number: number;
    name: string;
    completed_at?: string;
    scheduled_at?: string;
  }[];
}

/** Contact note */
export interface ContactNote {
  id: string;
  contact_id: string;
  content: string;
  created_at: string;
  updated_at: string;
}

/** Request to send an email to a contact */
export interface SendEmailRequest {
  subject: string;
  body: string;
  attach_resume?: boolean;
  gmail_thread_id?: string; // For continuing existing conversation thread
}

/** Request to save a draft for a contact */
export interface SaveDraftRequest {
  subject: string;
  body: string;
  template_id?: string;
}

/** Gmail thread for thread picker UI */
export interface ContactThread {
  gmail_thread_id: string;
  subject: string;
  last_message_at: string;
}
