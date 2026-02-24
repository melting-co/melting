/**
 * Modal for reviewing auto-filled job applications.
 *
 * Shows a summary of the filled application and CTA to open in browser.
 * Actual submission happens through the Chrome extension, not this modal.
 */

import { useState, useEffect, useCallback } from 'react';
import { ExternalLink, Loader2, AlertCircle, FileText, CheckCircle2, Play, Check } from 'lucide-react';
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

interface OpenAndFillResult {
  success: boolean;
  tab_id?: number;
  job_id?: string;
  fields_matched?: number;
  fields_total?: number;
  error?: string;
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
  const [isFilling, setIsFilling] = useState(false);
  const [fillResult, setFillResult] = useState<OpenAndFillResult | null>(null);
  const [isMarking, setIsMarking] = useState(false);
  const [marked, setMarked] = useState(false);

  const jobId = item?.metadata?.job_id as string | undefined;
  const metadataFormUrl = item?.metadata?.form_url as string | undefined;

  // Fetch application draft details
  useEffect(() => {
    if (!open || !jobId) {
      setSummary(null);
      setFormUrl(null);
      setError(null);
      setFillResult(null);
      setMarked(false);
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

  const handleOpenAndFill = useCallback(async () => {
    if (!jobId) return;

    setIsFilling(true);
    setFillResult(null);

    try {
      const response = await authenticatedFetch<ApiResponse<OpenAndFillResult>>(
        API_ENDPOINTS.TRACKING_JOBS.OPEN_AND_FILL(jobId),
        { method: 'POST' }
      );

      if (response.status === 'success' && response.data) {
        setFillResult(response.data);
      } else {
        setFillResult({ success: false, error: response.message ?? 'Failed to open and fill form' });
      }
    } catch (err) {
      setFillResult({
        success: false,
        error: err instanceof Error ? err.message : 'Failed to open and fill form',
      });
    } finally {
      setIsFilling(false);
    }
  }, [jobId, authenticatedFetch]);

  const handleOpenInBrowser = () => {
    if (effectiveFormUrl) {
      window.open(effectiveFormUrl, '_blank', 'noopener,noreferrer');
    }
  };

  const handleMarkAsApplied = useCallback(async () => {
    if (!jobId) return;

    setIsMarking(true);
    try {
      const response = await authenticatedFetch<ApiResponse<unknown>>(
        API_ENDPOINTS.TRACKING_JOBS.UPDATE_STATUS(jobId),
        {
          method: 'PATCH',
          body: JSON.stringify({ status: 'applied' }),
        }
      );
      if (response.status === 'success') {
        setMarked(true);
      }
    } catch {
      // Silently fail — user can retry
    } finally {
      setIsMarking(false);
    }
  }, [jobId, authenticatedFetch]);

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

            {fillResult && (
              <div className={`rounded-lg border p-3 text-sm ${
                fillResult.success
                  ? 'border-success/30 bg-success/5 text-success'
                  : 'border-error/30 bg-error/5 text-error'
              }`}>
                {fillResult.success ? (
                  <p>
                    Form filled! {fillResult.fields_matched} of {fillResult.fields_total} fields matched.
                    Review in your browser tab.
                  </p>
                ) : (
                  <p>{fillResult.error}</p>
                )}
              </div>
            )}

            {!fillResult && effectiveFormUrl && (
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
        {fillResult?.success ? (
          <>
            <Button variant="ghost" onClick={handleOpenInBrowser} disabled={!effectiveFormUrl}>
              <ExternalLink className="w-4 h-4 mr-2" />
              Open in Browser
            </Button>
            {marked ? (
              <Button disabled>
                <Check className="w-4 h-4 mr-2" />
                Marked as Applied
              </Button>
            ) : (
              <Button onClick={handleMarkAsApplied} disabled={isMarking}>
                {isMarking ? (
                  <>
                    <Loader2 className="w-4 h-4 mr-2 animate-spin" />
                    Marking...
                  </>
                ) : (
                  'Mark as Applied'
                )}
              </Button>
            )}
          </>
        ) : (
          <>
            {effectiveFormUrl && !summary?.fieldCount && (
              <Button variant="ghost" onClick={handleOpenInBrowser}>
                <ExternalLink className="w-4 h-4 mr-2" />
                Open in Browser
              </Button>
            )}
            {summary && summary.fieldCount > 0 && (
              <Button onClick={handleOpenAndFill} disabled={isFilling}>
                {isFilling ? (
                  <>
                    <Loader2 className="w-4 h-4 mr-2 animate-spin" />
                    Opening and filling...
                  </>
                ) : (
                  <>
                    <Play className="w-4 h-4 mr-2" />
                    Open & Auto-Fill
                  </>
                )}
              </Button>
            )}
          </>
        )}
      </DialogFooter>
    </Dialog>
  );
}
