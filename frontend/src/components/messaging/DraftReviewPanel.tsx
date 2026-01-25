import { useState, useRef } from 'react';
import { Link } from 'react-router-dom';
import {
  ArrowLeft,
  Linkedin,
  FileText,
  SkipForward,
  Pause,
  Send,
  Loader2,
  AlertCircle,
  Pencil,
  FileStack,
  Mail,
} from 'lucide-react';
import {
  Dialog,
  DialogHeader,
  DialogTitle,
  DialogContent,
  Button,
  Input,
  Textarea,
  Badge,
} from '@/components/ui';
import { TemplateSelector } from './TemplateSelector';
import { PlaceholderPicker } from './PlaceholderPicker';
import { usePreviewContent } from '@/hooks';
import { cn } from '@/lib/utils';
import type { TrackedContact, PendingDraft, Template } from '@/types';

/** Check if error is related to Gmail authentication */
function isGmailAuthError(message: string): boolean {
  const gmailKeywords = ['gmail', 'expired', 'revoked', 'reconnect', 'token'];
  const lowerMessage = message.toLowerCase();
  return gmailKeywords.some(keyword => lowerMessage.includes(keyword));
}

interface DraftReviewPanelProps {
  open: boolean;
  onClose: () => void;
  draft: PendingDraft | null;
  contact?: TrackedContact | null;
  companyName?: string;
  onSend?: (editedSubject?: string, editedBody?: string, attachResume?: boolean) => void | Promise<void>;
  onSkip?: () => void | Promise<void>;
  onPause?: () => void | Promise<void>;
  isSending?: boolean;
  isSkipping?: boolean;
  isPausing?: boolean;
  error?: string | null;
}

function SequenceProgressIndicator({
  currentStep,
  totalSteps,
}: {
  currentStep: number;
  totalSteps: number;
}) {
  return (
    <div className="flex items-center gap-1">
      {Array.from({ length: totalSteps }).map((_, i) => {
        const stepNum = i + 1;
        const isComplete = stepNum < currentStep;
        const isCurrent = stepNum === currentStep;
        const isPending = stepNum > currentStep;

        return (
          <div key={i} className="flex items-center">
            <div
              className={cn(
                'w-5 h-5 rounded-full flex items-center justify-center text-[10px] font-medium',
                isComplete && 'bg-accent text-white',
                isCurrent && 'border-2 border-accent text-accent bg-accent/10',
                isPending && 'border border-border text-muted'
              )}
            >
              {isComplete ? '✓' : stepNum}
            </div>
            {i < totalSteps - 1 && (
              <div
                className={cn(
                  'w-6 h-0.5 mx-0.5',
                  isComplete ? 'bg-accent' : 'bg-border'
                )}
              />
            )}
          </div>
        );
      })}
    </div>
  );
}

export function DraftReviewPanel({
  open,
  onClose,
  draft,
  contact,
  companyName,
  onSend,
  onSkip,
  onPause,
  isSending = false,
  isSkipping = false,
  isPausing = false,
  error,
}: DraftReviewPanelProps) {
  // Only attach resume for initial outreach (step 1), not follow-ups
  const isInitialOutreach = (draft?.sequence.step ?? 1) === 1;

  const [subject, setSubject] = useState(draft?.subject || '');
  const [body, setBody] = useState(draft?.body || '');
  const [attachResume, setAttachResume] = useState(isInitialOutreach);
  const [isEditing, setIsEditing] = useState(false);
  const [showTemplateSelector, setShowTemplateSelector] = useState(false);

  const bodyTextareaRef = useRef<HTMLTextAreaElement>(null);

  // Template preview hook - renders placeholders with real data
  const { previewContent, isPreviewing } = usePreviewContent();

  // Reset form when draft changes
  if (draft && (subject !== draft.subject || body !== draft.body) && !isEditing) {
    setSubject(draft.subject);
    setBody(draft.body);
    setAttachResume(draft.sequence.step === 1);
  }

  if (!draft) return null;

  const fullName = contact
    ? `${contact.first_name} ${contact.last_name}`
    : `${draft.contact.first_name} ${draft.contact.last_name}`;

  const title = contact?.title || draft.contact.title;
  const email = contact?.email || draft.contact.email;
  const company = companyName || draft.contact.company_name;
  const linkedinUrl = contact?.linkedin_url;

  const getStepLabel = (step: number) => {
    switch (step) {
      case 1:
        return 'Initial Outreach';
      case 2:
        return 'Follow-up';
      case 3:
        return 'Final Follow-up';
      default:
        return `Step ${step}`;
    }
  };

  const handleSend = async () => {
    // Pass edited content if user made changes OR is in editing mode (template selected)
    const editedSubject = (subject !== draft.subject || isEditing) ? subject : undefined;
    const editedBody = (body !== draft.body || isEditing) ? body : undefined;
    await onSend?.(editedSubject, editedBody, attachResume);
  };

  const handleSkip = async () => {
    await onSkip?.();
  };

  const handlePause = async () => {
    await onPause?.();
  };

  const handleTemplateSelect = async (template: Template) => {
    setShowTemplateSelector(false);

    // Render template with real contact/company data
    const rendered = await previewContent({
      subject_template: template.subject || '',
      body_template: template.body,
      contact_id: draft?.contact_id,
    });

    if (rendered) {
      setSubject(rendered.subject || template.subject || '');
      setBody(rendered.body || template.body);
    } else {
      // Fallback to raw template if preview fails
      if (template.subject) {
        setSubject(template.subject);
      }
      setBody(template.body);
    }
    setIsEditing(true);
  };

  const handleInsertPlaceholder = async (placeholder: string) => {
    // Render the placeholder with real contact data
    const rendered = await previewContent({
      subject_template: '',
      body_template: placeholder,
      contact_id: draft?.contact_id,
    });

    const valueToInsert = rendered?.body || placeholder;

    const textarea = bodyTextareaRef.current;
    if (!textarea) {
      // Fallback: append to end
      setBody(body + valueToInsert);
      return;
    }

    const start = textarea.selectionStart;
    const end = textarea.selectionEnd;
    const newBody = body.slice(0, start) + valueToInsert + body.slice(end);
    setBody(newBody);

    // Restore cursor position after the inserted value
    setTimeout(() => {
      textarea.focus();
      textarea.selectionStart = textarea.selectionEnd = start + valueToInsert.length;
    }, 0);
  };

  const isLoading = isSending || isSkipping || isPausing || isPreviewing;

  return (
    <>
    <Dialog open={open && !showTemplateSelector} onClose={onClose} className="max-w-2xl">
      <DialogHeader onClose={onClose}>
        <div className="flex items-center gap-2">
          <button
            onClick={onClose}
            className="p-1 hover:bg-elevated rounded transition-colors"
          >
            <ArrowLeft className="h-4 w-4 text-secondary" />
          </button>
          <DialogTitle>Review Draft</DialogTitle>
        </div>
      </DialogHeader>

      <DialogContent>
        <div className="space-y-5">
          {/* Sequence context banner */}
          <div className="bg-surface rounded-lg border border-border p-4">
            <div className="flex items-center justify-between mb-3">
              <div className="flex items-center gap-2">
                <Badge variant="default">
                  {getStepLabel(draft.sequence.step)}
                </Badge>
                <span className="text-sm text-secondary">
                  {draft.sequence.name}
                </span>
              </div>
              <SequenceProgressIndicator
                currentStep={draft.sequence.step}
                totalSteps={draft.sequence.total_steps}
              />
            </div>
            {draft.sequence.step > 1 && (
              <p className="text-xs text-muted">
                Previous step sent · No response received
              </p>
            )}
          </div>

          {/* Recipient info */}
          <div className="flex items-start justify-between">
            <div>
              <div className="flex items-center gap-2">
                <span className="text-sm font-medium text-primary">To:</span>
                <span className="text-sm text-primary">{fullName}</span>
              </div>
              <p className="text-xs text-secondary mt-0.5">
                {title}
                {company && ` · ${company}`}
              </p>
              <p className="text-xs text-muted mt-0.5">{email}</p>
            </div>
            {linkedinUrl && (
              <a
                href={linkedinUrl}
                target="_blank"
                rel="noopener noreferrer"
                className="flex items-center gap-1.5 text-xs text-accent hover:text-accent-hover"
              >
                <Linkedin className="h-3.5 w-3.5" />
                View Profile
              </a>
            )}
          </div>

          {/* Subject */}
          <div>
            <label className="text-sm font-medium text-secondary mb-1.5 block">
              Subject
            </label>
            {isEditing ? (
              <Input
                value={subject}
                onChange={(e) => setSubject(e.target.value)}
              />
            ) : (
              <div className="p-3 rounded-lg border border-border bg-surface">
                <p className="text-sm text-primary">{subject}</p>
              </div>
            )}
          </div>

          {/* Body */}
          <div>
            <div className="flex items-center justify-between mb-1.5">
              <label className="text-sm font-medium text-secondary">
                Message
              </label>
              <div className="flex items-center gap-2">
                {isEditing && (
                  <PlaceholderPicker
                    onSelect={handleInsertPlaceholder}
                    disabled={isLoading}
                  />
                )}
                <Button
                  size="sm"
                  variant="secondary"
                  onClick={() => setShowTemplateSelector(true)}
                  disabled={isPreviewing}
                >
                  {isPreviewing ? (
                    <Loader2 className="h-3.5 w-3.5 mr-1.5 animate-spin" />
                  ) : (
                    <FileStack className="h-3.5 w-3.5 mr-1.5" />
                  )}
                  {isPreviewing ? 'Loading...' : 'Use Template'}
                </Button>
                {!isEditing && (
                  <Button
                    size="sm"
                    variant="ghost"
                    onClick={() => setIsEditing(true)}
                  >
                    <Pencil className="h-3.5 w-3.5 mr-1.5" />
                    Edit
                  </Button>
                )}
              </div>
            </div>
            {isEditing ? (
              <Textarea
                ref={bodyTextareaRef}
                value={body}
                onChange={(e) => setBody(e.target.value)}
                rows={10}
                className="font-mono text-sm"
              />
            ) : (
              <div className="p-4 rounded-lg border border-border bg-surface">
                <pre className="text-sm text-primary whitespace-pre-wrap font-sans leading-relaxed">
                  {body}
                </pre>
              </div>
            )}
            {isEditing && (
              <div className="flex justify-end mt-2">
                <Button
                  size="sm"
                  variant="ghost"
                  onClick={() => {
                    setSubject(draft.subject);
                    setBody(draft.body);
                    setIsEditing(false);
                  }}
                >
                  Revert
                </Button>
              </div>
            )}
          </div>

          {/* Resume attachment toggle */}
          <label className="flex items-center gap-3 p-3 rounded-lg border border-border bg-surface cursor-pointer hover:bg-elevated transition-colors">
            <input
              type="checkbox"
              checked={attachResume}
              onChange={(e) => setAttachResume(e.target.checked)}
              className="rounded border-border"
            />
            <FileText className="h-4 w-4 text-muted" />
            <div className="flex-1">
              <p className="text-sm text-primary">Include Resume</p>
              <p className="text-xs text-muted">resume_2024.pdf</p>
            </div>
          </label>

        </div>
      </DialogContent>

      {/* Error message */}
      {error && (
        <div className="mx-6 mb-4 p-3 rounded-lg bg-error/10 border border-error/20">
          {isGmailAuthError(error) ? (
            <div className="flex items-start gap-3">
              <Mail className="h-5 w-5 text-error shrink-0 mt-0.5" />
              <div>
                <p className="text-sm font-medium text-error">Gmail connection expired</p>
                <p className="text-sm text-error/80 mt-1">
                  Your Gmail connection has expired. Please reconnect to send emails.
                </p>
                <Link
                  to="/settings"
                  className="inline-flex items-center gap-1.5 mt-2 text-sm font-medium text-accent hover:text-accent-hover transition-colors"
                >
                  Go to Settings to reconnect
                </Link>
              </div>
            </div>
          ) : (
            <div className="flex items-center gap-2">
              <AlertCircle className="h-4 w-4 text-error flex-shrink-0" />
              <p className="text-sm text-error">{error}</p>
            </div>
          )}
        </div>
      )}

      {/* Footer actions */}
      <div className="flex items-center justify-between p-6 border-t border-border">
        <div className="flex items-center gap-2">
          <Button variant="ghost" size="sm" onClick={handleSkip} disabled={isLoading}>
            {isSkipping ? (
              <Loader2 className="h-4 w-4 mr-1 animate-spin" />
            ) : (
              <SkipForward className="h-4 w-4 mr-1" />
            )}
            Skip Contact
          </Button>
          <Button variant="ghost" size="sm" onClick={handlePause} disabled={isLoading}>
            {isPausing ? (
              <Loader2 className="h-4 w-4 mr-1 animate-spin" />
            ) : (
              <Pause className="h-4 w-4 mr-1" />
            )}
            Pause Sequence
          </Button>
        </div>
        <Button onClick={handleSend} disabled={isLoading}>
          {isSending ? (
            <Loader2 className="h-4 w-4 mr-1 animate-spin" />
          ) : (
            <Send className="h-4 w-4 mr-1" />
          )}
          Send Now
        </Button>
      </div>

    </Dialog>

    {/* Template Selector Modal - outside Dialog to avoid z-index issues */}
    <TemplateSelector
      open={showTemplateSelector}
      onClose={() => setShowTemplateSelector(false)}
      onSelect={handleTemplateSelect}
      channel="email"
    />
    </>
  );
}
