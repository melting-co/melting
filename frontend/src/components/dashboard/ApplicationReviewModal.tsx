/**
 * Modal for reviewing auto-filled job applications.
 *
 * Shows a summary of the filled application and CTA to open in browser.
 * Actual submission happens through the Chrome extension, not this modal.
 */

import { useState, useEffect } from 'react';
import { ExternalLink, Loader2, AlertCircle, FileText, CheckCircle2 } from 'lucide-react';
import { Dialog, DialogHeader, DialogTitle, DialogDescription, DialogContent, DialogFooter } from '@/components/ui/dialog';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { useAuthenticatedFetch } from '@/hooks';
import { API_ENDPOINTS } from '@/lib/constants';
import type { ChecklistItem } from '@/hooks/useChecklist';
import type { ApplicationDraft } from '@/hooks/useTrackedJobs';

// =============================================================================
// Types
// =============================================================================

interface DraftSummary {
  fieldCount: number;
  hasResume: boolean;
  successCount: number;
}

interface ApiResponse<T> {
  status: 'success' | 'failed';
  data?: T;
  message?: string;
}

interface JobTrackingDetails {
  form_url?: string | null;
  application_draft?: ApplicationDraft | null;
}

interface JobTrackingRecord {
  id: string;
  title?: string;
  tracking: JobTrackingDetails;
}

// =============================================================================
// Props
// =============================================================================

interface ApplicationReviewModalProps {
  open: boolean;
  onClose: () => void;
  item: ChecklistItem | null;
}

// =============================================================================
// Component
// =============================================================================

export function ApplicationReviewModal({
  open,
  onClose,
  item,
}: ApplicationReviewModalProps) {
  const authenticatedFetch = useAuthenticatedFetch();
  const [summary, setSummary] = useState<DraftSummary | null>(null);
  const [formUrl, setFormUrl] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const jobId = item?.metadata?.job_id as string | undefined;
  const metadataFormUrl = item?.metadata?.form_url as string | undefined;

  // Fetch application draft details
  useEffect(() => {
    if (!open || !jobId) {
      setSummary(null);
      setFormUrl(null);
      setError(null);
      return;
    }

    const fetchDraft = async () => {
      setIsLoading(true);
      setError(null);

      try {
        const response = await authenticatedFetch<ApiResponse<JobTrackingRecord>>(
          API_ENDPOINTS.TRACKING_JOBS.GET(jobId)
        );

        if (response.status === 'success' && response.data) {
          const tracking = response.data.tracking;
          const draft = tracking?.application_draft;
          setFormUrl(tracking?.form_url ?? null);

          if (draft?.fields && Array.isArray(draft.fields)) {
            // Compute summary from extension format
            const hasResume = draft.fields.some((f) => f.file_key === 'resume');
            const fieldCount = draft.fields.filter((f) => f.value || f.file_key).length;
            const successCount = draft.results?.filter((r) => r.success).length ?? fieldCount;

            setSummary({ fieldCount, hasResume, successCount });
          } else if (draft?.fill_values) {
            // Legacy format
            const fieldCount = Object.keys(draft.fill_values).length;
            setSummary({ fieldCount, hasResume: false, successCount: fieldCount });
          } else {
            setSummary(null);
          }
        } else {
          setError(response.message ?? 'Failed to load application draft');
        }
      } catch (err) {
        setError(err instanceof Error ? err.message : 'Failed to load application draft');
      } finally {
        setIsLoading(false);
      }
    };

    fetchDraft();
  }, [open, jobId, authenticatedFetch]);

  const effectiveFormUrl = formUrl || metadataFormUrl;

  const handleOpenInBrowser = () => {
    if (effectiveFormUrl) {
      window.open(effectiveFormUrl, '_blank', 'noopener,noreferrer');
    }
  };

  if (!item) return null;

  return (
    <Dialog open={open} onClose={onClose}>
      <DialogHeader onClose={onClose}>
        <div className="flex items-center gap-2 mb-1">
          <Badge variant="outline">{item.tag}</Badge>
          <span className="text-xs text-muted-foreground">{item.company}</span>
        </div>
        <DialogTitle>Review Application</DialogTitle>
        <DialogDescription>{item.detail}</DialogDescription>
      </DialogHeader>

      <DialogContent>
        {isLoading ? (
          <div className="flex items-center justify-center py-8">
            <Loader2 className="w-6 h-6 animate-spin text-muted-foreground" />
          </div>
        ) : error ? (
          <div className="flex flex-col items-center justify-center py-8 text-center">
            <AlertCircle className="w-8 h-8 text-error mb-2" />
            <p className="text-sm text-error">{error}</p>
          </div>
        ) : !summary || summary.fieldCount === 0 ? (
          <div className="text-center py-8">
            <p className="text-sm text-muted-foreground">
              No draft fields found. The application may need to be filled first.
            </p>
          </div>
        ) : (
          <div className="py-4 space-y-4">
            {/* Summary card */}
            <div className="rounded-lg border border-border bg-elevated/30 p-4">
              <div className="flex items-center gap-3 mb-3">
                <div className="w-10 h-10 rounded-full bg-success/10 flex items-center justify-center">
                  <CheckCircle2 className="w-5 h-5 text-success" />
                </div>
                <div>
                  <p className="font-medium text-foreground">Application Ready</p>
                  <p className="text-sm text-muted-foreground">
                    {summary.successCount} of {summary.fieldCount} fields filled
                  </p>
                </div>
              </div>

              {summary.hasResume && (
                <div className="flex items-center gap-2 text-sm text-muted-foreground mt-3 pt-3 border-t border-border">
                  <FileText className="w-4 h-4" />
                  <span>Resume attached</span>
                </div>
              )}
            </div>

            {/* Link to form */}
            {effectiveFormUrl && (
              <a
                href={effectiveFormUrl}
                target="_blank"
                rel="noopener noreferrer"
                className="flex items-center gap-2 text-sm text-primary hover:underline justify-center"
              >
                <ExternalLink className="w-4 h-4" />
                Open application form
              </a>
            )}
          </div>
        )}
      </DialogContent>

      <DialogFooter>
        <Button variant="ghost" onClick={onClose}>
          Close
        </Button>
        {effectiveFormUrl && (
          <Button onClick={handleOpenInBrowser}>
            <ExternalLink className="w-4 h-4 mr-2" />
            Open in Browser
          </Button>
        )}
      </DialogFooter>
    </Dialog>
  );
}
