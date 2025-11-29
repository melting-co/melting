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

export interface Profile {
  full_name?: string;
  linkedin_url?: string;
  github_username?: string;
}

export interface JobPreferences {
  titles: string[];
  salaryMin?: number;
  locations: string[];
}

export interface EmailPreferences {
  tone: 'professional' | 'friendly' | 'casual';
  signature?: string;
}

export interface Details {
  profile?: Profile;
  job_preferences: JobPreferences;
  email_preferences: EmailPreferences;
  skills: string[];
}

// Backward compatibility alias
export type Preferences = Details;
