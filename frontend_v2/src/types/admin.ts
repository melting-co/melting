/**
 * Admin Types
 *
 * Types for admin page: users and platform stats.
 * Note: Application types are in application.ts
 */

// =============================================================================
// User Types
// =============================================================================

export interface AdminUser {
  id: string;
  email: string;
  first_name: string | null;
  last_name: string | null;
  is_active: boolean;
  is_admin: boolean;
  created_at: string | null;
  last_login: string | null;
}

export interface AdminUserDetails extends AdminUser {
  must_change_password: boolean;
  failed_login_attempts: number;
  locked_until: string | null;
  updated_at: string | null;
}

// =============================================================================
// Stats Types
// =============================================================================

export interface PlatformStats {
  total_users: number;
  total_companies: number;
  total_active_jobs: number;
  total_contacts: number;
  pending_applications: number;
  enriched_companies: number;
  jobs_last_7_days: number;
  companies_last_7_days: number;
}

export interface UsageStats {
  companies_discovered: number;
  companies_enriched: number;
  jobs_discovered: number;
  contacts_discovered: number;
  scrape_failures: number;
  contact_search_failures: number;
}
