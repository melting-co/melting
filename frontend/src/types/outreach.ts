export interface ContactReportItem {
  contact_id: string;
  contact_name: string;
  company_id: string;
  company_name: string;
  previous_status: string;
  new_status: string;
  message_preview?: string;
  days_since_contact?: number;
}

export interface OutreachReportMetadata {
  scan_date: string;
  respondents: ContactReportItem[];
  need_follow_ups: ContactReportItem[];
  dead_leads: ContactReportItem[];
}

export interface DailyOutreachReport {
  id: string;
  type: string;
  title: string;
  message: string;
  metadata: OutreachReportMetadata;
  created_at: string;
  is_read: boolean;
}
