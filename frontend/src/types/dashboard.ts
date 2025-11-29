export interface StatsByStatus {
  total: number;
  by_status: Record<string, number>;
}

export type ActivityType =
  | 'company_tracked'
  | 'job_tracked'
  | 'contact_tracked'
  | 'message_sent'
  | 'message_received';

export interface Activity {
  activity_type: ActivityType;
  timestamp: string | null;
  entity_id: string;
  entity_name: string;
  status: string;
}

export interface DashboardStats {
  companies: StatsByStatus;
  jobs: StatsByStatus;
  contacts: StatsByStatus;
  messages: StatsByStatus;
  recent_activity: Activity[];
}
