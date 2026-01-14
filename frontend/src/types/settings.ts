export interface ResumeInfo {
  fileName: string;
  uploadedAt: string;
  sizeBytes: number;
}

export interface GmailStatus {
  connected: boolean;
  email?: string;
  connectedAt?: string;
}

// User basic info (top-level columns)
export interface UserInfo {
  first_name?: string;
  last_name?: string;
  linkedin_url?: string;
  github_username?: string;
  phone_number?: string;
}

export interface JobPreferences {
  titles?: string[];
  salaryMin?: number;
  locations?: string[];
}

export interface EmailPreferences {
  tone?: 'professional' | 'friendly' | 'casual';
  signature?: string;
}

// Preferences stored in JSONB (job + email preferences)
export interface Preferences {
  job?: JobPreferences;
  email?: EmailPreferences;
}
