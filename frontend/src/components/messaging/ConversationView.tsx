import { useState, useRef, useEffect } from 'react';
import {
  X,
  Mail,
  Send,
  Pencil,
  Loader2,
  Clock,
  SkipForward,
  Pause,
  Play,
  FileText,
  RotateCcw,
  CheckSquare,
  Square,
  AlertCircle,
  Save,
  Check,
  Sparkles,
  Trash2,
} from 'lucide-react';
import { motion } from 'framer-motion';
import { Dialog, DialogContent, Button, Badge, Input, Textarea } from '@/components/ui';
import { PlaceholderPicker } from './PlaceholderPicker';
import { TemplateSelector } from './TemplateSelector';
import { cn } from '@/lib/utils';
import { usePreviewContent } from '@/hooks';
import type { TrackedContact, PendingDraft, Template } from '@/types';

interface Message {
  id: string;
  direction: 'sent' | 'received';
  subject: string;
  body: string;
  timestamp: string;
  sequenceStep?: number;
  isDraft?: boolean;
  status?: string;
  channel?: string;
}

interface ConversationViewProps {
  open: boolean;
  onClose: () => void;
  contact: TrackedContact | null;
  messages?: Message[];
  pendingDraft?: PendingDraft | null;
  onSendDraft?: (editedSubject?: string, editedBody?: string, attachResume?: boolean) => void | Promise<void>;
  onSaveDraft?: (subject: string, body: string) => void | Promise<void>;
  onDeleteDraft?: (draftId: string) => void | Promise<void>;
  onSkip?: () => void | Promise<void>;
  onPause?: () => void | Promise<void>;
  onResume?: () => void | Promise<void>;
  isSending?: boolean;
  isSaving?: boolean;
  isSkipping?: boolean;
  isPausing?: boolean;
  isResuming?: boolean;
  deletingDraftId?: string | null;
  error?: string | null;
  readOnly?: boolean;
}

// Step progress indicator
function StepProgress({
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

        return (
          <div key={i} className="flex items-center">
            <div
              className={cn(
                'w-5 h-5 rounded-full flex items-center justify-center text-[10px] font-medium',
                isComplete && 'bg-primary text-primary-foreground',
                isCurrent && 'border-2 border-primary text-primary bg-primary/20',
                !isComplete && !isCurrent && 'border border-border text-muted-foreground'
              )}
            >
              {stepNum}
            </div>
            {i < totalSteps - 1 && (
              <div
                className={cn('w-4 h-px mx-0.5', isComplete ? 'bg-primary' : 'bg-border')}
              />
            )}
          </div>
        );
      })}
    </div>
  );
}

export function ConversationView({
  open,
  onClose,
  contact,
  messages = [],
  pendingDraft,
  onSendDraft,
  onSaveDraft,
  onDeleteDraft,
  onSkip,
  onPause,
  onResume,
  isSending = false,
  isSaving = false,
  isSkipping = false,
  isPausing = false,
  isResuming = false,
  deletingDraftId = null,
  error,
  readOnly = false,
}: ConversationViewProps) {
  // Modal state
  const [isEditing, setIsEditing] = useState(false);
  const [isComposing, setIsComposing] = useState(false);
  const [showTemplateSelector, setShowTemplateSelector] = useState(false);
  const [showSentSuccess, setShowSentSuccess] = useState(false);

  // Form state
  const [editedSubject, setEditedSubject] = useState('');
  const [editedBody, setEditedBody] = useState('');
  const [includeResume, setIncludeResume] = useState(true);

  // Compose state
  const [composeSubject, setComposeSubject] = useState('');
  const [composeBody, setComposeBody] = useState('');

  // Track last saved values to know when Save button should show
  const [lastSavedSubject, setLastSavedSubject] = useState('');
  const [lastSavedBody, setLastSavedBody] = useState('');

  // Track last saved values for draft editing mode
  const [lastSavedDraftSubject, setLastSavedDraftSubject] = useState<string | null>(null);
  const [lastSavedDraftBody, setLastSavedDraftBody] = useState<string | null>(null);

  const bodyTextareaRef = useRef<HTMLTextAreaElement>(null);

  // Template preview hook
  const { previewContent, isPreviewing } = usePreviewContent();

  // Reset state when modal opens/closes or draft changes
  useEffect(() => {
    if (open && pendingDraft) {
      setEditedSubject(pendingDraft.subject);
      setEditedBody(pendingDraft.body);
      setIncludeResume(pendingDraft.sequence?.step === 1);
    }
    if (!open) {
      setIsEditing(false);
      setIsComposing(false);
      setComposeSubject('');
      setComposeBody('');
      setLastSavedSubject('');
      setLastSavedBody('');
      setLastSavedDraftSubject(null);
      setLastSavedDraftBody(null);
      setShowSentSuccess(false);
    }
  }, [open, pendingDraft]);

  if (!contact) return null;

  const fullName = `${contact.first_name} ${contact.last_name}`;
  const initials = `${contact.first_name?.[0] || ''}${contact.last_name?.[0] || ''}`;

  // Get sequence progress
  const currentStep = pendingDraft?.sequence?.step || contact.sequence_progress?.current_step || 1;
  const totalSteps = pendingDraft?.sequence?.total_steps || contact.sequence_progress?.total_steps || 3;
  const stepLabel = pendingDraft
    ? (currentStep === 1 ? 'Draft ready' : `Step ${currentStep} · Draft ready`)
    : (contact.tracking?.status === 'awaiting_response' ? 'Awaiting reply' : `Step ${currentStep}`);

  const formatDate = (dateStr: string) => {
    const date = new Date(dateStr);
    return date.toLocaleDateString('en-US', {
      month: 'short',
      day: 'numeric',
    });
  };

  // Combine messages with pending draft
  const allMessages: Message[] = [
    ...(pendingDraft
      ? [
          {
            id: 'draft',
            direction: 'sent' as const,
            subject: isEditing ? editedSubject : pendingDraft.subject,
            body: isEditing ? editedBody : pendingDraft.body,
            timestamp: pendingDraft.created_at,
            sequenceStep: pendingDraft.sequence?.step,
            isDraft: true,
          },
        ]
      : []),
    ...messages,
  ];

  const isLoading = isSending || isSaving || isSkipping || isPausing || isResuming || isPreviewing || !!deletingDraftId;
  const isPaused = contact.tracking?.status === 'paused';
  const hasSentMessages = messages?.some(m => m.direction === 'sent') ?? false;
  const isInActiveSequence = ['draft_pending', 'awaiting_response', 'paused'].includes(contact.tracking?.status ?? '');
  const canComposeNew = hasSentMessages && !isInActiveSequence;

  // Handlers
  const handleEdit = () => {
    if (pendingDraft) {
      setEditedSubject(pendingDraft.subject);
      setEditedBody(pendingDraft.body);
      setIsEditing(true);
    }
  };

  const handleSend = async () => {
    if (isEditing) {
      await onSendDraft?.(editedSubject, editedBody, includeResume);
    } else {
      await onSendDraft?.(undefined, undefined, includeResume);
    }
    // Show success animation then close
    setShowSentSuccess(true);
    setTimeout(() => {
      handleClose();
    }, 1500);
  };

  const handleRevert = () => {
    if (pendingDraft) {
      setEditedSubject(pendingDraft.subject);
      setEditedBody(pendingDraft.body);
    }
  };

  const handleSave = async () => {
    await onSaveDraft?.(editedSubject, editedBody);
    // Track what we just saved so Save button hides until next edit
    setLastSavedDraftSubject(editedSubject);
    setLastSavedDraftBody(editedBody);
  };

  // Check if draft has been modified (compare against last saved OR original draft)
  const baseSubject = lastSavedDraftSubject ?? pendingDraft?.subject;
  const baseBody = lastSavedDraftBody ?? pendingDraft?.body;
  const hasUnsavedChanges = isEditing && pendingDraft && (
    editedSubject !== baseSubject || editedBody !== baseBody
  );

  const handleCompose = () => {
    setIsComposing(true);
    setComposeSubject('');
    setComposeBody('');
  };

  const handleClose = () => {
    setIsEditing(false);
    setIsComposing(false);
    setShowTemplateSelector(false);
    onClose();
  };

  const handleTemplateSelect = async (template: Template) => {
    setShowTemplateSelector(false);

    // Render template with real contact/company data
    const rendered = await previewContent({
      subject_template: template.subject || '',
      body_template: template.body,
      contact_id: contact.id,
    });

    if (isComposing) {
      setComposeSubject(rendered?.subject || template.subject || '');
      setComposeBody(rendered?.body || template.body);
    } else {
      setEditedSubject(rendered?.subject || template.subject || '');
      setEditedBody(rendered?.body || template.body);
      setIsEditing(true);
    }
  };

  const handleInsertPlaceholder = async (placeholder: string) => {
    const rendered = await previewContent({
      subject_template: '',
      body_template: placeholder,
      contact_id: contact.id,
    });

    const valueToInsert = rendered?.body || placeholder;
    const textarea = bodyTextareaRef.current;

    if (isComposing) {
      if (!textarea) {
        setComposeBody(composeBody + valueToInsert);
        return;
      }
      const start = textarea.selectionStart;
      const end = textarea.selectionEnd;
      const newBody = composeBody.slice(0, start) + valueToInsert + composeBody.slice(end);
      setComposeBody(newBody);
    } else {
      if (!textarea) {
        setEditedBody(editedBody + valueToInsert);
        return;
      }
      const start = textarea.selectionStart;
      const end = textarea.selectionEnd;
      const newBody = editedBody.slice(0, start) + valueToInsert + editedBody.slice(end);
      setEditedBody(newBody);
    }

    setTimeout(() => {
      if (textarea) {
        textarea.focus();
        const cursorPos = textarea.selectionStart + valueToInsert.length;
        textarea.selectionStart = textarea.selectionEnd = cursorPos;
      }
    }, 0);
  };

  return (
    <>
      <Dialog open={open && !showTemplateSelector} onClose={handleClose}>
        {showSentSuccess ? (
          /* Success state */
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            className="flex flex-col items-center justify-center py-16 px-8"
          >
            <motion.div
              initial={{ scale: 0, rotate: -180 }}
              animate={{ scale: 1, rotate: 0 }}
              transition={{ type: "spring", stiffness: 200, damping: 15 }}
              className="w-20 h-20 rounded-full bg-success/20 flex items-center justify-center mb-4"
            >
              <motion.div
                initial={{ scale: 0 }}
                animate={{ scale: 1 }}
                transition={{ delay: 0.2, type: "spring", stiffness: 300 }}
              >
                <Check className="w-10 h-10 text-success" strokeWidth={3} />
              </motion.div>
            </motion.div>
            <motion.p
              initial={{ opacity: 0, y: 10 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: 0.3 }}
              className="text-xl font-semibold text-foreground"
            >
              Message Sent!
            </motion.p>
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              transition={{ delay: 0.4 }}
              className="flex items-center gap-1.5 mt-3 text-muted-foreground"
            >
              <Sparkles className="w-4 h-4 text-success" />
              <span className="text-sm">On its way to {contact.first_name}</span>
              <Sparkles className="w-4 h-4 text-success" />
            </motion.div>
          </motion.div>
        ) : (
        <>
        {/* Header */}
        <div className="flex items-start justify-between p-6 border-b border-border">
          <div className="flex items-center gap-4">
            <div className="w-12 h-12 rounded-full bg-primary/15 flex items-center justify-center text-sm font-medium text-primary">
              {initials}
            </div>
            <div>
              <h2 className="text-lg font-semibold text-foreground">{fullName}</h2>
              <p className="text-sm text-muted-foreground">
                {contact.title}
                {contact.email && ` · ${contact.email}`}
              </p>
            </div>
          </div>
          <button
            onClick={handleClose}
            className="p-2 hover:bg-elevated rounded-lg transition-colors cursor-pointer"
          >
            <X className="h-5 w-5 text-muted-foreground hover:text-foreground transition-colors" />
          </button>
        </div>

        {/* Step progress bar */}
        <div className="px-6 py-3 border-b border-border flex items-center justify-between">
          <div className="flex items-center gap-3">
            {contact.linkedin_url && (
              <a
                href={contact.linkedin_url}
                target="_blank"
                rel="noopener noreferrer"
                className="w-8 h-8 rounded-lg bg-secondary flex items-center justify-center hover:bg-elevated transition-colors"
              >
                <svg className="h-4 w-4 text-muted-foreground" viewBox="0 0 24 24" fill="currentColor">
                  <path d="M20.447 20.452h-3.554v-5.569c0-1.328-.027-3.037-1.852-3.037-1.853 0-2.136 1.445-2.136 2.939v5.667H9.351V9h3.414v1.561h.046c.477-.9 1.637-1.85 3.37-1.85 3.601 0 4.267 2.37 4.267 5.455v6.286zM5.337 7.433c-1.144 0-2.063-.926-2.063-2.065 0-1.138.92-2.063 2.063-2.063 1.14 0 2.064.925 2.064 2.063 0 1.139-.925 2.065-2.064 2.065zm1.782 13.019H3.555V9h3.564v11.452zM22.225 0H1.771C.792 0 0 .774 0 1.729v20.542C0 23.227.792 24 1.771 24h20.451C23.2 24 24 23.227 24 22.271V1.729C24 .774 23.2 0 22.222 0h.003z"/>
                </svg>
              </a>
            )}
            {contact.email && (
              <a
                href={`mailto:${contact.email}`}
                className="w-8 h-8 rounded-lg bg-secondary flex items-center justify-center hover:bg-elevated transition-colors"
              >
                <Mail className="h-4 w-4 text-muted-foreground" />
              </a>
            )}
          </div>
          {!readOnly && (
            <div className="flex items-center gap-3">
              <StepProgress currentStep={currentStep} totalSteps={totalSteps} />
              <span className="text-xs text-muted-foreground">{stepLabel}</span>
            </div>
          )}
        </div>

        {/* Compose View */}
        {isComposing ? (
          <DialogContent className="max-h-[60vh] overflow-y-auto">
            <div className="space-y-4">
              {/* To line */}
              <div>
                <p className="text-sm font-medium text-foreground mb-1">
                  To: <span className="font-semibold">{fullName}</span>
                </p>
                <p className="text-xs text-muted-foreground">{contact.title} · {contact.email}</p>
              </div>

              {/* Subject */}
              <div>
                <label className="text-sm font-medium text-foreground block mb-1.5">Subject</label>
                <Input
                  value={composeSubject}
                  onChange={(e) => setComposeSubject(e.target.value)}
                  placeholder="Enter subject..."
                />
              </div>

              {/* Message */}
              <div>
                <div className="flex items-center justify-between mb-1.5">
                  <label className="text-sm font-medium text-foreground">Message</label>
                  <div className="flex items-center gap-1">
                    <PlaceholderPicker onSelect={handleInsertPlaceholder} disabled={isLoading} />
                    <Button
                      size="sm"
                      variant="outline"
                      className="h-7 text-xs"
                      onClick={() => setShowTemplateSelector(true)}
                    >
                      <FileText className="w-3 h-3 mr-1" /> Use Template
                    </Button>
                  </div>
                </div>
                <Textarea
                  ref={bodyTextareaRef}
                  value={composeBody}
                  onChange={(e) => setComposeBody(e.target.value)}
                  className="min-h-[200px] text-sm leading-relaxed font-mono"
                  placeholder="Write your message..."
                />
                <div className="flex justify-end mt-1">
                  <Button
                    size="sm"
                    variant="ghost"
                    className="text-xs text-muted-foreground h-6 px-2"
                    onClick={() => setComposeBody('')}
                  >
                    <RotateCcw className="w-3 h-3 mr-1" /> Clear
                  </Button>
                </div>
              </div>

              {/* Resume attachment */}
              <div
                className="flex items-center gap-3 p-3 rounded-lg bg-secondary/50 border border-border/50 cursor-pointer hover:border-primary/20 transition-colors"
                onClick={() => setIncludeResume(!includeResume)}
              >
                {includeResume ? (
                  <CheckSquare className="w-4 h-4 text-primary shrink-0" />
                ) : (
                  <Square className="w-4 h-4 text-muted-foreground shrink-0" />
                )}
                <FileText className="w-4 h-4 text-muted-foreground shrink-0" />
                <div className="flex-1 min-w-0">
                  <p className="text-sm text-foreground">Include Resume</p>
                  <p className="text-xs text-muted-foreground">resume_2024.pdf</p>
                </div>
              </div>
            </div>
          </DialogContent>
        ) : (
          /* Thread View */
          <DialogContent className="max-h-[50vh] overflow-y-auto">
            <div className="space-y-3">
              {allMessages.length === 0 ? (
                <div className="text-center py-8">
                  <Mail className="w-8 h-8 text-muted-foreground mx-auto mb-2" />
                  <p className="text-sm text-muted-foreground">No messages yet</p>
                  <p className="text-xs text-muted-foreground mt-1">Start a conversation by composing an email below.</p>
                </div>
              ) : (
                allMessages.map((message) => (
                  <div
                    key={message.id}
                    className={cn(
                      'rounded-lg border p-4',
                      message.isDraft
                        ? 'border-primary/30 bg-primary/10'
                        : message.direction === 'received'
                          ? 'border-success/30 bg-success/10'
                          : 'border-border bg-muted/20'
                    )}
                  >
                    {/* Message header */}
                    <div className="flex items-center justify-between mb-2">
                      <div className="flex items-center gap-2">
                        <span className="text-xs font-medium text-foreground">
                          {message.direction === 'sent' ? 'You' : contact.first_name}
                          {message.isDraft && ' (draft)'}
                        </span>
                        {message.isDraft && (
                          <Badge variant="default" className="text-[10px]">
                            Draft
                          </Badge>
                        )}
                        {message.direction === 'received' && (
                          <Badge className="bg-success/15 text-success border-success/30 text-[10px]">
                            Received
                          </Badge>
                        )}
                        {message.channel === 'linkedin' && (
                          <Badge className="bg-[#0A66C2]/15 text-[#0A66C2] border-[#0A66C2]/30 text-[10px]">
                            LinkedIn
                          </Badge>
                        )}
                      </div>
                      <div className="flex items-center gap-2">
                        <span className="text-[11px] text-muted-foreground flex items-center gap-1">
                          <Clock className="w-3 h-3" />
                          {message.isDraft ? 'Ready to send' : formatDate(message.timestamp)}
                        </span>
                        {/* Delete button for non-pending drafts */}
                        {message.isDraft && message.id !== 'draft' && onDeleteDraft && (
                          <button
                            onClick={() => onDeleteDraft(message.id)}
                            disabled={isLoading}
                            className="p-1 rounded hover:bg-error/10 text-muted-foreground hover:text-error transition-colors disabled:opacity-50"
                            title="Delete draft"
                          >
                            {deletingDraftId === message.id ? (
                              <Loader2 className="w-3 h-3 animate-spin" />
                            ) : (
                              <Trash2 className="w-3 h-3" />
                            )}
                          </button>
                        )}
                      </div>
                    </div>

                    {/* Message body - inline editing for drafts */}
                    {message.isDraft && isEditing ? (
                      <div className="space-y-3">
                        <div>
                          <label className="text-xs text-muted-foreground mb-1 block">Subject</label>
                          <Input
                            value={editedSubject}
                            onChange={(e) => setEditedSubject(e.target.value)}
                            className="text-sm"
                          />
                        </div>
                        <div>
                          <div className="flex items-center justify-between mb-1">
                            <label className="text-xs text-muted-foreground">Message</label>
                            <div className="flex items-center gap-1">
                              <PlaceholderPicker onSelect={handleInsertPlaceholder} disabled={isLoading} />
                              <Button
                                size="sm"
                                variant="ghost"
                                className="h-6 text-xs"
                                onClick={() => setShowTemplateSelector(true)}
                              >
                                <FileText className="w-3 h-3 mr-1" /> Template
                              </Button>
                            </div>
                          </div>
                          <Textarea
                            ref={bodyTextareaRef}
                            value={editedBody}
                            onChange={(e) => setEditedBody(e.target.value)}
                            className="min-h-[180px] text-sm leading-relaxed"
                          />
                        </div>
                        <div className="flex justify-end gap-2">
                          <Button
                            size="sm"
                            variant="ghost"
                            className="text-xs text-muted-foreground h-6 px-2"
                            onClick={handleRevert}
                            disabled={isLoading}
                          >
                            <RotateCcw className="w-3 h-3 mr-1" /> Revert
                          </Button>
                          {hasUnsavedChanges && (
                            <Button
                              size="sm"
                              variant="secondary"
                              className="text-xs h-6 px-2"
                              onClick={handleSave}
                              disabled={isLoading}
                            >
                              {isSaving ? (
                                <Loader2 className="w-3 h-3 mr-1 animate-spin" />
                              ) : (
                                <Save className="w-3 h-3 mr-1" />
                              )}
                              Save Draft
                            </Button>
                          )}
                        </div>
                      </div>
                    ) : (
                      <pre className="text-sm text-secondary-foreground whitespace-pre-wrap font-sans leading-relaxed">
                        {message.body}
                      </pre>
                    )}
                  </div>
                ))
              )}
            </div>
          </DialogContent>
        )}

        {/* Error message */}
        {error && (
          <div className="mx-6 mb-4 p-3 rounded-lg bg-error/20 border border-error/30 flex items-center gap-2">
            <AlertCircle className="h-4 w-4 text-error flex-shrink-0" />
            <p className="text-sm text-error">{error}</p>
          </div>
        )}

        {/* Footer with actions */}
        {readOnly ? null : isComposing ? (
          <div className="p-6 border-t border-border flex items-center justify-between">
            <div className="flex items-center gap-2">
              <Button size="sm" variant="ghost" className="text-xs text-muted-foreground" onClick={onSkip} disabled={isLoading}>
                {isSkipping ? <Loader2 className="w-3.5 h-3.5 mr-1.5 animate-spin" /> : <SkipForward className="w-3.5 h-3.5 mr-1.5" />}
                Skip Contact
              </Button>
              {isPaused ? (
                <Button size="sm" variant="ghost" className="text-xs text-muted-foreground" onClick={onResume} disabled={isLoading}>
                  {isResuming ? <Loader2 className="w-3.5 h-3.5 mr-1.5 animate-spin" /> : <Play className="w-3.5 h-3.5 mr-1.5" />}
                  Resume Sequence
                </Button>
              ) : (
                <Button size="sm" variant="ghost" className="text-xs text-muted-foreground" onClick={onPause} disabled={isLoading}>
                  {isPausing ? <Loader2 className="w-3.5 h-3.5 mr-1.5 animate-spin" /> : <Pause className="w-3.5 h-3.5 mr-1.5" />}
                  Pause Sequence
                </Button>
              )}
            </div>
            <div className="flex items-center gap-2">
              {(composeSubject || composeBody) && (composeSubject !== lastSavedSubject || composeBody !== lastSavedBody) && (
                <Button
                  variant="outline"
                  onClick={async () => {
                    await onSaveDraft?.(composeSubject, composeBody);
                    setLastSavedSubject(composeSubject);
                    setLastSavedBody(composeBody);
                  }}
                  disabled={isLoading}
                >
                  {isSaving ? <Loader2 className="w-4 h-4 mr-2 animate-spin" /> : <Save className="w-4 h-4 mr-2" />}
                  Save Draft
                </Button>
              )}
              <Button
                onClick={async () => {
                  await onSendDraft?.(composeSubject, composeBody, includeResume);
                  setShowSentSuccess(true);
                  setTimeout(() => handleClose(), 1500);
                }}
                disabled={!composeSubject || !composeBody || isLoading || showSentSuccess}
              >
                {isSending ? <Loader2 className="w-4 h-4 mr-2 animate-spin" /> : <Send className="w-4 h-4 mr-2" />}
                Send Now
              </Button>
            </div>
          </div>
        ) : pendingDraft ? (
          <div className="p-6 border-t border-border">
            {/* Resume attachment toggle when editing */}
            {isEditing && (
              <div
                className="flex items-center gap-3 p-3 mb-4 rounded-lg bg-secondary/50 border border-border/50 cursor-pointer hover:border-primary/20 transition-colors"
                onClick={() => setIncludeResume(!includeResume)}
              >
                {includeResume ? (
                  <CheckSquare className="w-4 h-4 text-primary shrink-0" />
                ) : (
                  <Square className="w-4 h-4 text-muted-foreground shrink-0" />
                )}
                <FileText className="w-4 h-4 text-muted-foreground shrink-0" />
                <div className="flex-1 min-w-0">
                  <p className="text-sm text-foreground">Include Resume</p>
                  <p className="text-xs text-muted-foreground">resume_2024.pdf</p>
                </div>
              </div>
            )}

            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                <Button size="sm" variant="ghost" className="text-xs text-muted-foreground" onClick={onSkip} disabled={isLoading}>
                  {isSkipping ? <Loader2 className="w-3.5 h-3.5 mr-1.5 animate-spin" /> : <SkipForward className="w-3.5 h-3.5 mr-1.5" />}
                  Skip
                </Button>
                {isPaused ? (
                  <Button size="sm" variant="ghost" className="text-xs text-muted-foreground" onClick={onResume} disabled={isLoading}>
                    {isResuming ? <Loader2 className="w-3.5 h-3.5 mr-1.5 animate-spin" /> : <Play className="w-3.5 h-3.5 mr-1.5" />}
                    Resume
                  </Button>
                ) : (
                  <Button size="sm" variant="ghost" className="text-xs text-muted-foreground" onClick={onPause} disabled={isLoading}>
                    {isPausing ? <Loader2 className="w-3.5 h-3.5 mr-1.5 animate-spin" /> : <Pause className="w-3.5 h-3.5 mr-1.5" />}
                    Pause
                  </Button>
                )}
              </div>
              <div className="flex items-center gap-2">
                {!isEditing && (
                  <Button variant="outline" onClick={handleEdit}>
                    <Pencil className="h-4 w-4 mr-2" />
                    Edit
                  </Button>
                )}
                {isEditing && hasUnsavedChanges && (
                  <Button variant="outline" onClick={handleSave} disabled={isLoading}>
                    {isSaving ? (
                      <Loader2 className="h-4 w-4 mr-2 animate-spin" />
                    ) : (
                      <Save className="h-4 w-4 mr-2" />
                    )}
                    Save Draft
                  </Button>
                )}
                <Button onClick={handleSend} disabled={isLoading}>
                  {isSending ? (
                    <Loader2 className="h-4 w-4 mr-2 animate-spin" />
                  ) : (
                    <Send className="h-4 w-4 mr-2" />
                  )}
                  {isSending ? 'Sending...' : 'Send Draft'}
                </Button>
              </div>
            </div>
          </div>
        ) : (
          <div className="p-6 border-t border-border flex gap-2">
            {isPaused && (
              <Button variant="default" className="flex-1" onClick={onResume} disabled={isLoading}>
                {isResuming ? <Loader2 className="w-4 h-4 mr-2 animate-spin" /> : <Play className="w-4 h-4 mr-2" />}
                Resume Sequence
              </Button>
            )}
            <span title={!canComposeNew ? "Complete a sequence before sending one-off emails" : undefined} className="flex-1">
              <Button variant="outline" className="w-full" onClick={handleCompose} disabled={!canComposeNew}>
                <Send className="w-4 h-4 mr-2" /> Compose New
              </Button>
            </span>
          </div>
        )}

        </>
        )}
      </Dialog>

      {/* Template Selector Modal */}
      <TemplateSelector
        open={showTemplateSelector}
        onClose={() => setShowTemplateSelector(false)}
        onSelect={handleTemplateSelect}
        channel="email"
      />
    </>
  );
}
