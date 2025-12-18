// Service types for API usage tracking
export type ServiceType = 'apollo' | 'gmail' | 'openai';

// Quota information (null for services without quotas like Gmail)
export interface QuotaInfo {
  // User-specific quota (from /api/users/me/usage)
  user_remaining?: number;
  user_limit?: number;
  // Global/platform quota (from /api/admin/usage)
  global_remaining?: number;
  global_limit?: number;
  // Simple quota format (backend returns this for admin)
  limit?: number;
  remaining?: number;
}

// Operation data can be a simple count or an object with units/requests
export type OperationValue = number | { units: number; requests: number };

// Usage data for a single service
export interface ServiceUsage {
  units_used: number;
  quota: QuotaInfo | null;
  period: 'day' | 'week' | 'month';
  operations: Record<string, OperationValue>;
}

// Period type for usage queries
export type UsagePeriod = 'day' | 'week' | 'month';

// User's own usage response from /api/users/me/usage
export interface UserUsageData {
  apollo: ServiceUsage;
  gmail: ServiceUsage;
  openai: ServiceUsage;
}

// Platform-wide usage (admin) - includes user count
export interface PlatformServiceUsage extends ServiceUsage {
  user_count: number;
}

export interface PlatformUsageData {
  apollo: PlatformServiceUsage;
  gmail: PlatformServiceUsage;
  openai: PlatformServiceUsage;
}

// Individual user's usage in admin breakdown
export interface UserUsageBreakdown {
  user_id: string;
  username: string;
  units_used: number;
  operations: Record<string, OperationValue>;
}

// Response from /api/admin/usage/{service}/by-user
export interface ServiceUserBreakdown {
  users: UserUsageBreakdown[];
  period: UsagePeriod;
  service: ServiceType;
}
