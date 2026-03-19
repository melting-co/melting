/**
 * Hooks Index
 *
 * Re-exports all custom hooks for convenient imports.
 */

// Fetch hooks (read operations)
export { useAuthenticatedFetch } from './useAuthenticatedFetch';
export { useTrackedCompanies } from './useTrackedCompanies';
export { useSignals, type SignalTypeFilter } from './useSignals';
export { useTrackedContacts, type TrackedContactRecord } from './useTrackedContacts';
export { useTrackedContactDetails } from './useTrackedContactDetails';
export { useTrackedJobIds, type TrackedJobRecord, type ApplicationState, type ApplicationDraft } from './useTrackedJobs';
export { useCompany, useCompanyJobs, useCompanyContacts, useCompanyNews, useUpdateCareerPageUrl } from './useCompany';

// Mutation hooks (write operations)
export { useTrackCompany } from './useTrackCompany';
export { useTrackJob } from './useTrackJob';
export { useTrackContact } from './useTrackContact';
export { useEnrichContact } from './useEnrichContact';
export { useEnrichJob } from './useEnrichJob';
export { useUpdateContactTracking } from './useUpdateContactTracking';

// Job tracking hooks (used by company/JobsTab)
export {
  useJobTimeline,
  useInterviews,
  useJobActivity,
  useJobNotes,
} from './useJobTracking';

// Contact tracking hooks (used by company/ContactsTab)
export {
  useContactNotes,
  useContactTimeline,
  useContactActivity,
  useContactEnrollment,
} from './useContactTracking';

// Discovery hooks (data population)
export { useDiscoverJobs, useSearchContacts } from './useDiscovery';

// Search hooks
export { useSearchCompanies, useCreateCompany } from './useSearchCompanies';

// Pipeline hooks (for Pipeline Page)
export { useColumnJobs, usePipelineStats } from './usePipeline';
export { useApplicationSnapshot } from './useApplicationSnapshot';

// Outreach hooks (for OutreachTab, ContactPage messaging)
export { useContactOutreach } from './useContactOutreach';
export { useCompanyOutreach, type UseCompanyOutreachResult } from './useCompanyOutreach';
export {
  useTemplates,
  useTemplateMutations,
  useTemplatePlaceholders,
  usePreviewContent,
  useValidatePlaceholders,
} from './useTemplates';

// Gmail hooks
export { useGmailStatus, useGmailConnect, useGmailDisconnect, useGmailTestRequest } from './useGmail';

// Sequence hooks
export { useSequences, type Sequence, type SequenceStep } from './useSequences';
export { useSequenceManagement } from './useSequenceManagement';
export {
  useSequenceTemplates,
  useSequenceTemplateMutations,
  type SequenceStepTemplate,
} from './useSequenceTemplates';

// Cover letter hooks
export { useCoverLetters } from './useCoverLetters';

// Tailored resume hooks
export { useTailoredResumes } from './useTailoredResumes';

// Job document hooks
export { useJobDocuments } from './useJobDocuments';

// User hooks
export { useResume, type ResumeInfo } from './useResume';
export {
  useProfile,
  type UserContext,
  type UserProfile,
  type UpdateProfileRequest,
} from './useProfile';

// Admin hooks
export { useAdminUsers, useAdminApplications, useAdminStats, useAdminCredits, type OpenAIUsageStats } from './useAdmin';

// MCP OAuth hooks
export { useMcpOAuthConsents, type McpOAuthConsent } from './useMcpOAuth';

// UI utility hooks
export { useHorizontalScroll } from './useHorizontalScroll';

// Task hooks
export { useTasks } from './useTasks';

// Recommended jobs hooks
export { useRecommendedJobs } from './useRecommendedJobs';

// Signal hooks
export { useSourceStats, type SourceStat } from './useSourceStats';
export { useDailyActivity, type DailyActivityData, type DayActivity } from './useDailyActivity';
