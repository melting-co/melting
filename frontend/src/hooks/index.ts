/**
 * Hooks Index
 *
 * Re-exports all custom hooks for convenient imports.
 */

// Fetch hooks (read operations)
export { useAuthenticatedFetch } from './useAuthenticatedFetch';
export { useTrackedCompanies } from './useTrackedCompanies';
export { useSignals, type SignalTypeFilter } from './useSignals';
export { useTrackedContacts } from './useTrackedContacts';
export { useTrackedContactDetails } from './useTrackedContactDetails';
export { useTrackedJobIds, type TrackedJobRecord } from './useTrackedJobs';
export { useCompany, useCompanyJobs, useCompanyContacts, useCompanyNews } from './useCompany';

// Mutation hooks (write operations)
export { useTrackCompany } from './useTrackCompany';
export { useTrackJob } from './useTrackJob';
export { useTrackContact } from './useTrackContact';
export { useEnrichContact } from './useEnrichContact';
export { useEnrichJob } from './useEnrichJob';
export { useUpdateContactTracking } from './useUpdateContactTracking';

// Job tracking hooks (for Job Page)
export {
  useJobTrackingData,
  useJobTimeline,
  useJobInterviews,
  useJobOffer,
  useJobActivity,
  useJobStatus,
  useJobNotes,
} from './useJobTracking';

// Contact tracking hooks (for Contact Page)
export {
  useContactTrackingData,
  useContactWarmth,
  useContactNotes,
  useContactTimeline,
  useContactActivity,
  useContactMessages,
  useContactEnrollment,
} from './useContactTracking';

// Discovery hooks (data population)
export { useDiscoverJobs, useSearchContacts } from './useDiscovery';

// Search hooks
export { useSearchCompanies, useCreateCompany } from './useSearchCompanies';

// Pipeline hooks (for Pipeline Page)
export { useColumnJobs, usePipelineStats } from './usePipeline';

// Outreach hooks (for OutreachTab, ContactPage messaging)
export { useContactOutreach } from './useContactOutreach';
export { useCompanyOutreach, type UseCompanyOutreachResult } from './useCompanyOutreach';
export { usePendingDrafts, type PendingDraft } from './usePendingDrafts';
export {
  useTemplates,
  useTemplateMutations,
  useTemplatePlaceholders,
  usePreviewContent,
  useValidatePlaceholders,
} from './useTemplates';

// Gmail hooks
export { useGmailStatus, useGmailConnect, useGmailDisconnect } from './useGmail';

// Sequence hooks
export { useSequences, type Sequence, type SequenceStep } from './useSequences';
export { useSequenceManagement } from './useSequenceManagement';
export {
  useSequenceTemplates,
  useSequenceTemplateMutations,
  type SequenceStepTemplate,
} from './useSequenceTemplates';

// User hooks
export { useResume, type ResumeInfo } from './useResume';
export {
  useProfile,
  type UserContext,
  type UserProfile,
  type UpdateProfileRequest,
} from './useProfile';

// Admin hooks
export { useAdminUsers, useAdminApplications, useAdminStats } from './useAdmin';

// MCP OAuth hooks
export { useMcpOAuthConsents, type McpOAuthConsent } from './useMcpOAuth';
