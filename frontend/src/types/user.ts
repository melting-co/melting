/**
 * User types — authentication user, profile, and user context.
 *
 * AuthUser: camelCase shape used by AuthContext (transformed from API snake_case).
 * User: snake_case shape matching the backend API response.
 * UserProfile: full profile JSONB shape from the backend.
 * UserContext: user + profile + resume context returned by GET /users/me.
 */

// =============================================================================
// Auth User (camelCase, used by AuthContext)
// =============================================================================

export interface AuthUser {
  id: string;
  email: string;
  isAdmin: boolean;
  mustChangePassword: boolean;
  createdAt: string;
}

// =============================================================================
// API User (snake_case, matches backend response)
// =============================================================================

export interface User {
  id: string;
  email: string;
  first_name: string;
  last_name: string;
  is_admin: boolean;
  created_at: string;
  profile?: UserProfile;
}

// =============================================================================
// User Profile (JSONB shape from backend)
// =============================================================================

export interface UserProfile {
  // WHO (identity)
  background?: string;
  work_history?: Array<{
    company: string;
    title: string;
    start_date: string;
    end_date?: string | null;
    highlights?: string[];
  }>;
  top_skills?: string[];
  experience_years?: number;
  seniority?: string;
  function?: string;

  // WHAT (targets)
  target_roles?: string[];
  min_salary?: number;
  remote_preference?: string;
  locations?: string[];
  company_stages?: string[];
  company_sizes?: string[];
  industries?: string[];

  // HOW (outreach)
  pitch?: string;
  differentiators?: string[];
  tone?: string;

  // WHY (motivation)
  goals?: string[];
  values?: string[];

  // APPLICATION DEFAULTS (demographic/compliance)
  current_location?: string;
  gender?: string;
  race_ethnicity?: string;
  veteran_status?: string;
  disability_status?: string;
  work_authorization?: string;
  requires_sponsorship?: boolean;
  over_18?: boolean;

  // Metadata
  last_edited_at?: string;

  // Legacy field names (for backwards compatibility during migration)
  skills?: string[];
  summary?: string;
  salary_min?: number;
  years_experience?: number;
  years_in_function?: number;
  location_preferences?: string[];
  preferred_locations?: string[];
  target_industries?: string[];
  target_company_sizes?: string[];
  preferred_stages?: string[];
  preferred_sizes?: string[];
  gmail_connected?: boolean;
  resume_uploaded?: boolean;
}

// =============================================================================
// User Context (returned by GET /users/me)
// =============================================================================

export interface UserContext {
  user_id: string;
  email: string;
  first_name?: string;
  last_name?: string;
  linkedin_url?: string;
  github_username?: string;
  phone_number?: string;
  profile?: UserProfile;
  resume_text?: string;
  gmail_email?: string;
}

// =============================================================================
// Update Profile Request (PATCH /users/me)
// =============================================================================

export interface UpdateProfileRequest {
  // User info (not profile JSONB)
  first_name?: string;
  last_name?: string;
  linkedin_url?: string;
  github_username?: string;
  phone_number?: string;

  // WHO (identity)
  background?: string;
  top_skills?: string[];
  experience_years?: number;
  seniority?: string;
  function?: string;

  // WHAT (targets)
  target_roles?: string[];
  min_salary?: number;
  remote_preference?: string;
  locations?: string[];
  company_stages?: string[];
  company_sizes?: string[];
  industries?: string[];

  // HOW (outreach)
  pitch?: string;
  differentiators?: string[];
  tone?: string;

  // WHY (motivation)
  goals?: string[];
  values?: string[];

  // APPLICATION DEFAULTS (demographic/compliance)
  current_location?: string;
  gender?: string;
  race_ethnicity?: string;
  veteran_status?: string;
  disability_status?: string;
  work_authorization?: string;
  requires_sponsorship?: boolean;
  over_18?: boolean;

  // Legacy field names (for backwards compatibility)
  skills?: string[];
  salary_min?: number;
  location_preferences?: string[];
  target_industries?: string[];
  target_company_sizes?: string[];
}
