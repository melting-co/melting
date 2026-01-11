import { useState } from 'react';
import {
  ArrowLeft,
  Sparkles,
  Linkedin,
  FileText,
  SkipForward,
  Pause,
  Send,
  RefreshCw,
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
import { cn } from '@/lib/utils';
import type { TrackedContact, PendingDraft } from '@/types';

interface DraftReviewPanelProps {
  open: boolean;
  onClose: () => void;
  draft: PendingDraft | null;
  contact?: TrackedContact | null;
  companyName?: string;
  onSend?: () => void;
  onSkip?: () => void;
  onPause?: () => void;
  onRegenerate?: () => void;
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
  onRegenerate,
}: DraftReviewPanelProps) {
  const [subject, setSubject] = useState(draft?.subject || '');
  const [body, setBody] = useState(draft?.body || '');
  const [attachResume, setAttachResume] = useState(true);
  const [isEditing, setIsEditing] = useState(false);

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

  // Mock personalization hooks - in real app this would come from the draft
  const personalizationHooks = [
    'Referenced their recent blog post on payments infrastructure',
    'Mentioned shared Stanford connection via mutual contact',
  ];

  const handleSend = () => {
    onSend?.();
    onClose();
  };

  return (
    <Dialog open={open} onClose={onClose} className="max-w-2xl">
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

          {/* Personalization hooks */}
          <div className="bg-accent/10 rounded-lg border border-accent/20 p-3">
            <div className="flex items-center gap-2 mb-2">
              <Sparkles className="h-4 w-4 text-accent" />
              <span className="text-sm font-medium text-accent">
                Personalization hooks used
              </span>
            </div>
            <ul className="space-y-1.5">
              {personalizationHooks.map((hook, i) => (
                <li
                  key={i}
                  className="text-sm text-secondary flex items-start gap-2"
                >
                  <span className="text-accent mt-1">•</span>
                  {hook}
                </li>
              ))}
            </ul>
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
              {!isEditing && (
                <button
                  onClick={() => setIsEditing(true)}
                  className="text-xs text-accent hover:text-accent-hover"
                >
                  Edit
                </button>
              )}
            </div>
            {isEditing ? (
              <Textarea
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

          {/* AI generation note */}
          <div className="flex items-center gap-2 text-xs text-muted">
            <Sparkles className="h-3 w-3" />
            <span>
              This draft was generated based on your profile and the contact's
              context
            </span>
          </div>
        </div>
      </DialogContent>

      {/* Footer actions */}
      <div className="flex items-center justify-between p-6 border-t border-border">
        <div className="flex items-center gap-2">
          <Button variant="ghost" size="sm" onClick={onSkip}>
            <SkipForward className="h-4 w-4 mr-1" />
            Skip Contact
          </Button>
          <Button variant="ghost" size="sm" onClick={onPause}>
            <Pause className="h-4 w-4 mr-1" />
            Pause Sequence
          </Button>
        </div>
        <div className="flex items-center gap-2">
          <Button variant="secondary" onClick={onRegenerate}>
            <RefreshCw className="h-4 w-4 mr-1" />
            Regenerate
          </Button>
          <Button onClick={handleSend}>
            <Send className="h-4 w-4 mr-1" />
            Send Now
          </Button>
        </div>
      </div>
    </Dialog>
  );
}
