export type MessageType = 'cold_outreach' | 'followup' | 'thank_you';
export type MessageStatus = 'draft' | 'sent' | 'failed';

export interface Message {
  id: string;
  user_id: string;
  company_id: string;
  contact_id?: string;
  from_email: string;
  to_email: string;
  to_name?: string;
  subject: string;
  body_text: string;
  message_type?: MessageType;
  status: MessageStatus;
  gmail_message_id?: string;
  gmail_thread_id?: string;
  sent_at?: string;
  created_at: string;
  updated_at: string;
}
