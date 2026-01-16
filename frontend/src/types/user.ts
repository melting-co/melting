/** User profile */
export interface User {
  id: string;
  email: string;
  first_name: string;
  last_name: string;
  is_admin: boolean;
  created_at: string;
  // Profile data
  profile?: UserProfile;
}

export interface UserProfile {
  summary?: string;
  function?: string;
  seniority?: string;
  years_experience?: number;
  years_in_function?: number;
  skills: string[];
  goals: string[];
  // Job preferences
  target_roles: string[];
  salary_min?: number;
  remote_preference?: 'remote' | 'hybrid' | 'onsite' | 'flexible';
  preferred_locations: string[];
  preferred_stages: string[];
  preferred_sizes: string[];
  // Connected accounts
  gmail_connected: boolean;
  resume_uploaded: boolean;
}

/** Auth state */
export interface AuthState {
  user: User | null;
  isAuthenticated: boolean;
  isLoading: boolean;
}
