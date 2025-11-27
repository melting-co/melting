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

export interface JobPreferences {
  titles: string[];
  salaryMin?: number;
  locations: string[];
}

export interface EmailPreferences {
  tone: 'professional' | 'friendly' | 'casual';
  signature?: string;
}

export interface Preferences {
  job_preferences: JobPreferences;
  email_preferences: EmailPreferences;
  skills: string[];
}
