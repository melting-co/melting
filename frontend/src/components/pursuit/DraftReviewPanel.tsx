import { useState, useEffect } from 'react';
import { Send, Loader2, AlertCircle, Sparkles, LinkedinIcon, MessageCircle } from 'lucide-react';
import { SlideOutPanel } from '@/components/common/SlideOutPanel';
import { Button } from '@/components/ui/button';
import { cn } from '@/lib/utils';
import type { SequenceEnrollment, DraftResponse } from '@/types/pursuit';
import type { TrackedCompany } from '@/types/company';

interface ResponseData {
  from_email: string;
  subject: string;
  body: string;
  received_at: string;
}

interface StudioContext {
  contact?: {
    first_name: string;
    last_name: string;
    email: string;
    title?: string;
  };
  company?: {
    name: string;
    domain?: string;
  };
}

interface DraftReviewPanelProps {
  open: boolean;
  enrollment: SequenceEnrollment | null;
  onClose: () => void;
  // API actions
  getDraft: (enrollmentId: string) => Promise<DraftResponse>;
  updateDraft: (enrollmentId: string, subject: string, body: string) => Promise<void>;
  sendDraft: (enrollmentId: string) => Promise<void>;
  regenerateDraft: (enrollmentId: string) => Promise<void>;
  // Enrich contact to get email
  onEnrich?: (contactId: string) => Promise<void>;
  isEnriching?: boolean;
  // Studio integration
  onOpenStudio?: (params: {
    contactId: string;
    companyId: string;
    jobId?: string;
    context?: StudioContext;
  }) => void;
  companyId?: string;
  company?: TrackedCompany;
}

export function DraftReviewPanel({
  open,
  enrollment,
  onClose,
  getDraft,
  updateDraft,
  sendDraft,
  regenerateDraft,
  onEnrich,
  isEnriching,
  onOpenStudio,
  companyId,
  company,
}: DraftReviewPanelProps) {
  const [subject, setSubject] = useState('');
  const [body, setBody] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const [isSending, setIsSending] = useState(false);
  const [isRegenerating, setIsRegenerating] = useState(false);
  const [isDirty, setIsDirty] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [draftData, setDraftData] = useState<DraftResponse | null>(null);
  const [responseData, setResponseData] = useState<ResponseData | null>(null);

  // Load draft when enrollment changes
  useEffect(() => {
    if (enrollment && open) {
      loadDraft();
    }
  }, [enrollment?.id, open]);

  const loadDraft = async () => {
    if (!enrollment) return;

    setIsLoading(true);
    setError(null);
    setResponseData(null);

    try {
      const data = await getDraft(enrollment.id);

      // Check if this is a response (enrollment has responded)
      if ('response' in data && data.response) {
        setResponseData(data.response as ResponseData);
        setDraftData(null);
      } else {
        setDraftData(data);
        setSubject(data.draft.subject);
        setBody(data.draft.body);
        setResponseData(null);
      }
      setIsDirty(false);
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Failed to load draft';
      setError(message);
    } finally {
      setIsLoading(false);
    }
  };

  const handleSubjectChange = (value: string) => {
    setSubject(value);
    setIsDirty(true);
  };

  const handleBodyChange = (value: string) => {
    setBody(value);
    setIsDirty(true);
  };

  const handleSave = async () => {
    if (!enrollment || !isDirty) return;

    try {
      await updateDraft(enrollment.id, subject, body);
      setIsDirty(false);
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Failed to save draft';
      setError(message);
    }
  };

  const handleSend = async () => {
    if (!enrollment) return;

    setIsSending(true);
    setError(null);

    try {
      // Save any pending changes first
      if (isDirty) {
        await updateDraft(enrollment.id, subject, body);
      }
      await sendDraft(enrollment.id);
      onClose();
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Failed to send email';
      setError(message);
    } finally {
      setIsSending(false);
    }
  };

  const handleRegenerate = async () => {
    if (!enrollment) return;

    setIsRegenerating(true);
    setError(null);

    try {
      await regenerateDraft(enrollment.id);
      // Reload the draft
      await loadDraft();
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Failed to regenerate draft';
      setError(message);
    } finally {
      setIsRegenerating(false);
    }
  };

  const contact = enrollment?.contact;
  const stepInfo = draftData?.step_info;
  const wordCount = body.split(/\s+/).filter(Boolean).length;
  const hasEmail = !!contact?.email;
  const isEnriched = !!contact?.enriched_at;

  const handleOpenStudio = () => {
    if (!enrollment || !contact || !companyId || !onOpenStudio) return;

    onOpenStudio({
      contactId: contact.id,
      companyId,
      context: {
        contact: {
          first_name: contact.first_name,
          last_name: contact.last_name,
          email: contact.email || '',
          title: contact.title,
        },
        company: company ? {
          name: company.name,
          domain: company.domain,
        } : undefined,
      },
    });
  };

  return (
    <SlideOutPanel open={open} onClose={onClose} title={responseData ? "View Response" : "Review Draft"} width="lg">
      <div className="flex flex-col h-full">
        {/* Header info */}
        {contact && (
          <div className="px-4 py-3 border-b border-border bg-muted/30">
            <p className="text-sm font-medium text-foreground">
              To: {contact.first_name} {contact.last_name}
            </p>
            {contact.email ? (
              <p className="text-xs text-muted-foreground">{contact.email}</p>
            ) : !isEnriched ? (
              <div className="flex items-center gap-2 mt-1">
                <div className="flex items-center gap-1 text-xs text-amber-600 dark:text-amber-500">
                  <AlertCircle className="h-3.5 w-3.5" />
                  <span>Contact not enriched</span>
                </div>
                {onEnrich && (
                  <Button
                    variant="outline"
                    size="sm"
                    onClick={() => onEnrich(contact.id)}
                    disabled={isEnriching}
                    className="h-6 text-xs px-2"
                  >
                    {isEnriching ? (
                      <Loader2 className="h-3 w-3 mr-1 animate-spin" />
                    ) : (
                      <Sparkles className="h-3 w-3 mr-1" />
                    )}
                    Enrich
                  </Button>
                )}
              </div>
            ) : (
              <div className="flex items-center gap-2 mt-1">
                <div className="flex items-center gap-1 text-xs text-amber-600 dark:text-amber-500">
                  <AlertCircle className="h-3.5 w-3.5" />
                  <span>No email found - reach out on LinkedIn</span>
                </div>
                {contact.linkedin_url && (
                  <a
                    href={contact.linkedin_url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="inline-flex items-center gap-1 text-xs text-primary hover:underline"
                  >
                    <LinkedinIcon className="h-3 w-3" />
                    View Profile
                  </a>
                )}
              </div>
            )}
            {stepInfo && (
              <p className="text-xs text-muted-foreground mt-1">
                Step {stepInfo.step_number} of {stepInfo.total_steps} ({stepInfo.email_type})
              </p>
            )}
          </div>
        )}

        {/* Content */}
        <div className="flex-1 overflow-y-auto p-4">
          {isLoading ? (
            <div className="flex items-center justify-center py-12">
              <Loader2 className="h-6 w-6 animate-spin text-muted-foreground" />
            </div>
          ) : error ? (
            <div className="text-center py-8">
              <p className="text-sm text-error mb-2">{error}</p>
              <Button
                variant="secondary"
                size="sm"
                onClick={handleRegenerate}
                disabled={isRegenerating}
              >
                {isRegenerating ? (
                  <>
                    <Loader2 className="h-4 w-4 mr-1 animate-spin" />
                    Generating...
                  </>
                ) : (
                  'Generate Draft'
                )}
              </Button>
            </div>
          ) : responseData ? (
            /* Response view - read only */
            <div className="space-y-4">
              {/* Success banner */}
              <div className="flex items-center gap-2 p-3 bg-green-50 dark:bg-green-950/30 rounded-lg border border-green-200 dark:border-green-900">
                <MessageCircle className="h-5 w-5 text-green-600 dark:text-green-500" />
                <div>
                  <p className="text-sm font-medium text-green-800 dark:text-green-400">
                    Response received!
                  </p>
                  <p className="text-xs text-green-600 dark:text-green-500">
                    {responseData.received_at && new Date(responseData.received_at).toLocaleString()}
                  </p>
                </div>
              </div>

              {/* From */}
              <div>
                <label className="block text-sm font-medium text-foreground mb-1.5">
                  From
                </label>
                <p className="text-sm text-muted-foreground">{responseData.from_email}</p>
              </div>

              {/* Subject */}
              <div>
                <label className="block text-sm font-medium text-foreground mb-1.5">
                  Subject
                </label>
                <p className="text-sm text-foreground">{responseData.subject}</p>
              </div>

              {/* Body */}
              <div>
                <label className="block text-sm font-medium text-foreground mb-1.5">
                  Message
                </label>
                <div className={cn(
                  'w-full px-3 py-2 text-sm rounded-md',
                  'bg-muted/50 border border-border',
                  'whitespace-pre-wrap font-mono'
                )}>
                  {responseData.body}
                </div>
              </div>
            </div>
          ) : (
            <div className="space-y-4">
              {/* Subject */}
              <div>
                <label className="block text-sm font-medium text-foreground mb-1.5">
                  Subject
                </label>
                <input
                  type="text"
                  value={subject}
                  onChange={(e) => handleSubjectChange(e.target.value)}
                  className={cn(
                    'w-full px-3 py-2 text-sm rounded-md',
                    'bg-background border border-border',
                    'focus:outline-none focus:ring-2 focus:ring-primary/20 focus:border-primary'
                  )}
                />
              </div>

              {/* Body */}
              <div>
                <label className="block text-sm font-medium text-foreground mb-1.5">
                  Body
                </label>
                <textarea
                  value={body}
                  onChange={(e) => handleBodyChange(e.target.value)}
                  rows={12}
                  className={cn(
                    'w-full px-3 py-2 text-sm rounded-md resize-none',
                    'bg-background border border-border',
                    'focus:outline-none focus:ring-2 focus:ring-primary/20 focus:border-primary',
                    'font-mono'
                  )}
                />
                <div className="flex items-center justify-between mt-1.5">
                  <span className="text-xs text-muted-foreground">{wordCount} words</span>
                  {isDirty && (
                    <button
                      onClick={handleSave}
                      className="text-xs text-primary hover:underline"
                    >
                      Save changes
                    </button>
                  )}
                </div>
              </div>

              {/* Action buttons */}
              {onOpenStudio && (
                <div className="flex flex-col items-end gap-1.5">
                  {!isEnriched && (
                    <span className="text-xs text-muted-foreground">
                      Enrich contact to enable personalization
                    </span>
                  )}
                  <Button
                    variant="secondary"
                    size="sm"
                    onClick={handleOpenStudio}
                    disabled={!enrollment || !contact || !companyId || !isEnriched}
                    className="text-xs"
                  >
                    <Sparkles className="h-3.5 w-3.5 mr-1.5" />
                    Personalize + Customize
                  </Button>
                </div>
              )}
            </div>
          )}
        </div>

        {/* Actions */}
        <div className="px-4 py-3 border-t border-border bg-muted/30 flex items-center justify-between">
          {responseData ? (
            /* Response view actions */
            <>
              <div />
              <Button
                variant="outline"
                size="sm"
                onClick={onClose}
              >
                Close
              </Button>
            </>
          ) : (
            /* Draft view actions */
            <>
              {/* LinkedIn fallback when no email but enriched */}
              {isEnriched && !hasEmail && contact?.linkedin_url && (
                <button
                  onClick={() => {
                    navigator.clipboard.writeText(body);
                    window.open(contact.linkedin_url, '_blank');
                  }}
                  className="inline-flex items-center gap-1.5 text-xs text-primary hover:underline cursor-pointer"
                >
                  <LinkedinIcon className="h-4 w-4" />
                  Copy message and send on LinkedIn
                </button>
              )}
              {(!isEnriched || hasEmail || !contact?.linkedin_url) && <div />}
              <div className="flex items-center gap-2">
                {!hasEmail && !isEnriched && (
                  <span className="text-xs text-amber-600 dark:text-amber-500">
                    Enrich to get email
                  </span>
                )}
                {!hasEmail && isEnriched && (
                  <span className="text-xs text-amber-600 dark:text-amber-500">
                    No email - use LinkedIn
                  </span>
                )}
                <Button
                  variant="default"
                  size="sm"
                  onClick={handleSend}
                  disabled={isSending || isLoading || !subject || !body || !hasEmail}
                >
                  {isSending ? (
                    <Loader2 className="h-4 w-4 mr-1.5 animate-spin" />
                  ) : (
                    <Send className="h-4 w-4 mr-1.5" />
                  )}
                  Send Email
                </Button>
              </div>
            </>
          )}
        </div>
      </div>
    </SlideOutPanel>
  );
}
