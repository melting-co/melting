/**
 * Modal for composing an email to a contact.
 *
 * Three composition options:
 * 1. Write from scratch (manual)
 * 2. Use a template (select + customize)
 * 3. Generate with AI (copy prompt to AI assistant)
 */

import { useState, useEffect, useRef } from 'react';
import { Link } from 'react-router-dom';
import {
  ArrowLeft,
  PenLine,
  FileText,
  Sparkles,
  Send,
  Loader2,
  Paperclip,
  Copy,
  Check,
  ExternalLink,
  MessageSquare,
  ChevronDown,
  Mail,
  AlertCircle,
} from 'lucide-react';
import {
  Dialog,
  DialogHeader,
  DialogTitle,
  DialogContent,
  Button,
  Input,
  Textarea,
} from '@/components/ui';
import { useTemplates, useTemplateMutations, useGmailStatus, usePreviewContent } from '@/hooks';
import { PlaceholderPicker } from '@/components/messaging';
import type { Contact, Template, ContactThread } from '@/types';

// =============================================================================
// Helpers
// =============================================================================

/** Check if error is related to Gmail authentication */
function isGmailAuthError(message: string): boolean {
  const gmailKeywords = ['gmail', 'expired', 'revoked', 'reconnect', 'token'];
  const lowerMessage = message.toLowerCase();
  return gmailKeywords.some(keyword => lowerMessage.includes(keyword));
}

// =============================================================================
// Types
// =============================================================================

type ComposeStep = 'choose' | 'manual' | 'template-select' | 'template-edit' | 'claude';

interface ComposeEmailModalProps {
  open: boolean;
  onClose: () => void;
  contact: Contact;
  companyName?: string;
  onSend: (subject: string, body: string, attachResume: boolean, gmailThreadId?: string) => Promise<boolean>;
  isSending?: boolean;
  error?: string | null;
  // Thread picker support
  threads?: ContactThread[];
  fetchThreads?: () => Promise<void>;
  isLoadingThreads?: boolean;
}

// =============================================================================
// Component
// =============================================================================

export function ComposeEmailModal({
  open,
  onClose,
  contact,
  companyName,
  onSend,
  isSending = false,
  error,
  threads = [],
  fetchThreads,
  isLoadingThreads = false,
}: ComposeEmailModalProps) {
  const [step, setStep] = useState<ComposeStep>('choose');
  const [subject, setSubject] = useState('');
  const [body, setBody] = useState('');
  const [attachResume, setAttachResume] = useState(true);
  const [selectedTemplate, setSelectedTemplate] = useState<Template | null>(null);
  const [copied, setCopied] = useState(false);
  const [selectedThreadId, setSelectedThreadId] = useState<string | null>(null);
  const [showThreadPicker, setShowThreadPicker] = useState(false);

  const { templates, isLoading: isLoadingTemplates } = useTemplates();
  const { previewTemplate, isLoading: isRendering } = useTemplateMutations();
  const { isConnected: isGmailConnected } = useGmailStatus();
  const { previewContent, isPreviewing } = usePreviewContent();

  const bodyTextareaRef = useRef<HTMLTextAreaElement>(null);

  // Reset form when modal opens
  useEffect(() => {
    if (open) {
      setStep('choose');
      setSubject('');
      setBody('');
      setAttachResume(true);
      setSelectedTemplate(null);
      setSelectedThreadId(null);
      setShowThreadPicker(false);
      // Fetch threads when modal opens
      if (fetchThreads) {
        fetchThreads();
      }
    }
  }, [open, fetchThreads]);

  // Handle template selection
  const handleSelectTemplate = async (template: Template) => {
    setSelectedTemplate(template);
    // Try to preview with real data substitution
    const rendered = await previewTemplate(template.id, {
      contact_id: contact.id,
      company_id: contact.company_id,
    });
    if (rendered) {
      setSubject(rendered.subject);
      setBody(rendered.body);
    } else {
      // Fallback to raw template
      setSubject(template.subject || '');
      setBody(template.body);
    }
    setStep('template-edit');
  };

  // Handle send
  const handleSend = async () => {
    // When continuing a thread, subject is optional (Gmail uses original)
    const effectiveSubject = selectedThreadId ? (subject.trim() || 'Re: ') : subject;
    if (!selectedThreadId && !subject.trim()) return;
    if (!body.trim()) return;
    const success = await onSend(effectiveSubject, body, attachResume, selectedThreadId ?? undefined);
    if (success) {
      onClose();
    }
  };

  // Get selected thread details
  const selectedThread = threads.find(t => t.gmail_thread_id === selectedThreadId);

  // Format relative date for thread picker
  const formatThreadDate = (dateStr: string) => {
    const date = new Date(dateStr);
    const now = new Date();
    const diffMs = now.getTime() - date.getTime();
    const diffDays = Math.floor(diffMs / (1000 * 60 * 60 * 24));

    if (diffDays === 0) return 'Today';
    if (diffDays === 1) return 'Yesterday';
    if (diffDays < 7) return `${diffDays}d ago`;
    return date.toLocaleDateString('en-US', { month: 'short', day: 'numeric' });
  };

  // Handle placeholder insertion with real data rendering
  const handleInsertPlaceholder = async (placeholder: string) => {
    // Render the placeholder with real contact data
    const rendered = await previewContent({
      subject_template: '',
      body_template: placeholder,
      contact_id: contact.id,
    });

    const valueToInsert = rendered?.body || placeholder;

    const textarea = bodyTextareaRef.current;
    if (!textarea) {
      setBody(body + valueToInsert);
      return;
    }

    const start = textarea.selectionStart;
    const end = textarea.selectionEnd;
    const newBody = body.slice(0, start) + valueToInsert + body.slice(end);
    setBody(newBody);

    setTimeout(() => {
      textarea.focus();
      textarea.selectionStart = textarea.selectionEnd = start + valueToInsert.length;
    }, 0);
  };

  // Copy Claude prompt to clipboard
  const handleCopyClaudePrompt = () => {
    const prompt = `Draft an email to ${contact.first_name} ${contact.last_name}${contact.title ? `, ${contact.title}` : ''}${companyName ? ` at ${companyName}` : ''}.

Their email is: ${contact.email}

Please write a professional, personalized outreach email. Keep it concise (under 150 words).`;

    navigator.clipboard.writeText(prompt);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  // Render step title
  const getStepTitle = () => {
    switch (step) {
      case 'choose':
        return 'Compose Email';
      case 'manual':
        return 'Write Email';
      case 'template-select':
        return 'Select Template';
      case 'template-edit':
        return selectedTemplate?.name || 'Edit Email';
      case 'claude':
        return 'Generate with Claude';
    }
  };

  // Can go back?
  const canGoBack = step !== 'choose';

  // Handle back navigation
  const handleBack = () => {
    switch (step) {
      case 'manual':
      case 'template-select':
      case 'claude':
        setStep('choose');
        break;
      case 'template-edit':
        setStep('template-select');
        break;
    }
  };

  return (
    <Dialog open={open} onClose={onClose} className="max-w-lg">
      <DialogHeader onClose={onClose}>
        <div className="flex items-center gap-2">
          {canGoBack && (
            <button
              onClick={handleBack}
              className="p-1 hover:bg-elevated rounded transition-colors"
            >
              <ArrowLeft className="h-4 w-4 text-secondary" />
            </button>
          )}
          <DialogTitle>{getStepTitle()}</DialogTitle>
        </div>
      </DialogHeader>

      <DialogContent>
        {/* Recipient info */}
        <div className="mb-4 p-3 bg-surface rounded-lg border border-border">
          <div className="flex items-center gap-2">
            <span className="text-sm text-secondary">To:</span>
            <span className="text-sm font-medium text-primary">
              {contact.first_name} {contact.last_name}
            </span>
            <span className="text-sm text-muted">{contact.email}</span>
          </div>
        </div>

        {/* Step: Choose composition method */}
        {step === 'choose' && (
          <div className="space-y-3">
            <button
              onClick={() => setStep('manual')}
              className="w-full p-4 rounded-lg border border-border bg-surface hover:bg-elevated transition-colors text-left"
            >
              <div className="flex items-center gap-3">
                <div className="w-10 h-10 rounded-full bg-accent/10 flex items-center justify-center">
                  <PenLine className="h-5 w-5 text-accent" />
                </div>
                <div>
                  <p className="font-medium text-primary">Write from scratch</p>
                  <p className="text-sm text-secondary">Compose your own email</p>
                </div>
              </div>
            </button>

            <button
              onClick={() => setStep('template-select')}
              className="w-full p-4 rounded-lg border border-border bg-surface hover:bg-elevated transition-colors text-left"
            >
              <div className="flex items-center gap-3">
                <div className="w-10 h-10 rounded-full bg-blue-500/10 flex items-center justify-center">
                  <FileText className="h-5 w-5 text-blue-500" />
                </div>
                <div>
                  <p className="font-medium text-primary">Use a template</p>
                  <p className="text-sm text-secondary">
                    Start from a template and customize
                  </p>
                </div>
              </div>
            </button>

            <button
              onClick={() => setStep('claude')}
              className="w-full p-4 rounded-lg border border-border bg-surface hover:bg-elevated transition-colors text-left"
            >
              <div className="flex items-center gap-3">
                <div className="w-10 h-10 rounded-full bg-purple-500/10 flex items-center justify-center">
                  <Sparkles className="h-5 w-5 text-purple-500" />
                </div>
                <div>
                  <p className="font-medium text-primary">Generate with AI</p>
                  <p className="text-sm text-secondary">
                    AI-assisted drafting via your connected assistant
                  </p>
                </div>
              </div>
            </button>
          </div>
        )}

        {/* Step: Manual composition */}
        {step === 'manual' && (
          <div className="space-y-4">
            {/* Thread Picker */}
            {threads.length > 0 && (
              <div className="relative">
                <label className="text-sm font-medium text-secondary mb-1.5 block">
                  Conversation
                </label>
                <button
                  type="button"
                  onClick={() => setShowThreadPicker(!showThreadPicker)}
                  className="w-full p-3 rounded-lg border border-border bg-surface hover:bg-elevated transition-colors text-left flex items-center justify-between"
                >
                  <div className="flex items-center gap-2">
                    <MessageSquare className="h-4 w-4 text-muted" />
                    {selectedThread ? (
                      <span className="text-sm text-primary truncate">
                        Continue: {selectedThread.subject}
                      </span>
                    ) : (
                      <span className="text-sm text-primary">New conversation</span>
                    )}
                  </div>
                  <ChevronDown className={`h-4 w-4 text-muted transition-transform ${showThreadPicker ? 'rotate-180' : ''}`} />
                </button>

                {/* Thread dropdown */}
                {showThreadPicker && (
                  <div className="absolute z-10 mt-1 w-full bg-surface border border-border rounded-lg shadow-lg max-h-48 overflow-y-auto">
                    {/* New conversation option */}
                    <button
                      type="button"
                      onClick={() => {
                        setSelectedThreadId(null);
                        setShowThreadPicker(false);
                      }}
                      className={`w-full p-3 text-left hover:bg-elevated transition-colors flex items-center gap-2 ${!selectedThreadId ? 'bg-accent/10' : ''}`}
                    >
                      <div className="w-2 h-2 rounded-full bg-success" />
                      <span className="text-sm text-primary">New conversation</span>
                    </button>

                    {/* Existing threads */}
                    {threads.map((thread) => (
                      <button
                        key={thread.gmail_thread_id}
                        type="button"
                        onClick={() => {
                          setSelectedThreadId(thread.gmail_thread_id);
                          setShowThreadPicker(false);
                        }}
                        className={`w-full p-3 text-left hover:bg-elevated transition-colors ${selectedThreadId === thread.gmail_thread_id ? 'bg-accent/10' : ''}`}
                      >
                        <div className="flex items-center justify-between">
                          <span className="text-sm text-primary truncate flex-1">
                            Continue: {thread.subject}
                          </span>
                          <span className="text-xs text-muted ml-2 flex-shrink-0">
                            {formatThreadDate(thread.last_message_at)}
                          </span>
                        </div>
                      </button>
                    ))}
                  </div>
                )}

                {isLoadingThreads && (
                  <div className="absolute right-10 top-1/2 -translate-y-1/2">
                    <Loader2 className="h-4 w-4 animate-spin text-muted" />
                  </div>
                )}
              </div>
            )}

            {/* Subject - hidden when continuing existing thread */}
            {!selectedThreadId && (
              <div>
                <label className="text-sm font-medium text-secondary mb-1.5 block">
                  Subject
                </label>
                <Input
                  value={subject}
                  onChange={(e) => setSubject(e.target.value)}
                  placeholder="Email subject..."
                />
              </div>
            )}

            {/* Show thread subject when continuing */}
            {selectedThread && (
              <div className="p-3 rounded-lg bg-elevated border border-border">
                <p className="text-xs text-muted mb-1">Continuing thread:</p>
                <p className="text-sm text-primary">{selectedThread.subject}</p>
              </div>
            )}

            <div>
              <div className="flex items-center justify-between mb-1.5">
                <label className="text-sm font-medium text-secondary">
                  Message
                </label>
                <PlaceholderPicker
                  onSelect={handleInsertPlaceholder}
                  disabled={isPreviewing}
                />
              </div>
              <Textarea
                ref={bodyTextareaRef}
                value={body}
                onChange={(e) => setBody(e.target.value)}
                placeholder="Write your message..."
                rows={8}
              />
            </div>

            {/* Resume attachment toggle */}
            <label className="flex items-center gap-3 p-3 rounded-lg border border-border bg-surface cursor-pointer hover:bg-elevated transition-colors">
              <input
                type="checkbox"
                checked={attachResume}
                onChange={(e) => setAttachResume(e.target.checked)}
                className="rounded border-border"
              />
              <Paperclip className="h-4 w-4 text-muted" />
              <div className="flex-1">
                <p className="text-sm text-primary">Attach Resume</p>
              </div>
            </label>

            {/* Error message */}
            {error && (
              <div className="p-3 rounded-lg bg-error/10 border border-error/20">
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

            {/* Gmail warning */}
            {!isGmailConnected && (
              <p className="text-sm text-warning">
                Gmail not connected. Connect Gmail to send emails.
              </p>
            )}
          </div>
        )}

        {/* Step: Template selection */}
        {step === 'template-select' && (
          <div className="space-y-3">
            {isLoadingTemplates ? (
              <div className="flex items-center justify-center py-8">
                <Loader2 className="h-6 w-6 animate-spin text-muted" />
              </div>
            ) : templates.length === 0 ? (
              <div className="text-center py-8">
                <FileText className="h-8 w-8 text-muted mx-auto mb-2" />
                <p className="text-secondary">No templates available</p>
                <p className="text-sm text-muted">Create templates in Settings</p>
              </div>
            ) : (
              templates.map((template) => (
                <button
                  key={template.id}
                  onClick={() => handleSelectTemplate(template)}
                  disabled={isRendering}
                  className="w-full p-4 rounded-lg border border-border bg-surface hover:bg-elevated transition-colors text-left disabled:opacity-50"
                >
                  <p className="font-medium text-primary mb-1">{template.name}</p>
                  {template.category && (
                    <span className="inline-block px-1.5 py-0.5 text-xs bg-elevated rounded text-muted mb-2">
                      {template.category.replace('_', ' ')}
                    </span>
                  )}
                  {template.subject && (
                    <p className="text-xs text-muted truncate mt-1">
                      Subject: {template.subject}
                    </p>
                  )}
                </button>
              ))
            )}
          </div>
        )}

        {/* Step: Template edit (same as manual but pre-filled) */}
        {step === 'template-edit' && (
          <div className="space-y-4">
            {/* Thread Picker */}
            {threads.length > 0 && (
              <div className="relative">
                <label className="text-sm font-medium text-secondary mb-1.5 block">
                  Conversation
                </label>
                <button
                  type="button"
                  onClick={() => setShowThreadPicker(!showThreadPicker)}
                  className="w-full p-3 rounded-lg border border-border bg-surface hover:bg-elevated transition-colors text-left flex items-center justify-between"
                >
                  <div className="flex items-center gap-2">
                    <MessageSquare className="h-4 w-4 text-muted" />
                    {selectedThread ? (
                      <span className="text-sm text-primary truncate">
                        Continue: {selectedThread.subject}
                      </span>
                    ) : (
                      <span className="text-sm text-primary">New conversation</span>
                    )}
                  </div>
                  <ChevronDown className={`h-4 w-4 text-muted transition-transform ${showThreadPicker ? 'rotate-180' : ''}`} />
                </button>

                {/* Thread dropdown */}
                {showThreadPicker && (
                  <div className="absolute z-10 mt-1 w-full bg-surface border border-border rounded-lg shadow-lg max-h-48 overflow-y-auto">
                    {/* New conversation option */}
                    <button
                      type="button"
                      onClick={() => {
                        setSelectedThreadId(null);
                        setShowThreadPicker(false);
                      }}
                      className={`w-full p-3 text-left hover:bg-elevated transition-colors flex items-center gap-2 ${!selectedThreadId ? 'bg-accent/10' : ''}`}
                    >
                      <div className="w-2 h-2 rounded-full bg-success" />
                      <span className="text-sm text-primary">New conversation</span>
                    </button>

                    {/* Existing threads */}
                    {threads.map((thread) => (
                      <button
                        key={thread.gmail_thread_id}
                        type="button"
                        onClick={() => {
                          setSelectedThreadId(thread.gmail_thread_id);
                          setShowThreadPicker(false);
                        }}
                        className={`w-full p-3 text-left hover:bg-elevated transition-colors ${selectedThreadId === thread.gmail_thread_id ? 'bg-accent/10' : ''}`}
                      >
                        <div className="flex items-center justify-between">
                          <span className="text-sm text-primary truncate flex-1">
                            Continue: {thread.subject}
                          </span>
                          <span className="text-xs text-muted ml-2 flex-shrink-0">
                            {formatThreadDate(thread.last_message_at)}
                          </span>
                        </div>
                      </button>
                    ))}
                  </div>
                )}

                {isLoadingThreads && (
                  <div className="absolute right-10 top-1/2 -translate-y-1/2">
                    <Loader2 className="h-4 w-4 animate-spin text-muted" />
                  </div>
                )}
              </div>
            )}

            {/* Subject - hidden when continuing existing thread */}
            {!selectedThreadId && (
              <div>
                <label className="text-sm font-medium text-secondary mb-1.5 block">
                  Subject
                </label>
                <Input
                  value={subject}
                  onChange={(e) => setSubject(e.target.value)}
                  placeholder="Email subject..."
                />
              </div>
            )}

            {/* Show thread subject when continuing */}
            {selectedThread && (
              <div className="p-3 rounded-lg bg-elevated border border-border">
                <p className="text-xs text-muted mb-1">Continuing thread:</p>
                <p className="text-sm text-primary">{selectedThread.subject}</p>
              </div>
            )}

            <div>
              <div className="flex items-center justify-between mb-1.5">
                <label className="text-sm font-medium text-secondary">
                  Message
                </label>
                <PlaceholderPicker
                  onSelect={handleInsertPlaceholder}
                  disabled={isPreviewing}
                />
              </div>
              <Textarea
                ref={bodyTextareaRef}
                value={body}
                onChange={(e) => setBody(e.target.value)}
                placeholder="Write your message..."
                rows={8}
              />
            </div>

            {/* Resume attachment toggle */}
            <label className="flex items-center gap-3 p-3 rounded-lg border border-border bg-surface cursor-pointer hover:bg-elevated transition-colors">
              <input
                type="checkbox"
                checked={attachResume}
                onChange={(e) => setAttachResume(e.target.checked)}
                className="rounded border-border"
              />
              <Paperclip className="h-4 w-4 text-muted" />
              <div className="flex-1">
                <p className="text-sm text-primary">Attach Resume</p>
              </div>
            </label>

            {/* Error message */}
            {error && (
              <div className="p-3 rounded-lg bg-error/10 border border-error/20">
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
          </div>
        )}

        {/* Step: Claude generation */}
        {step === 'claude' && (
          <div className="space-y-4">
            <p className="text-sm text-secondary">
              Copy the prompt below and paste it into your AI assistant to generate a
              personalized email draft.
            </p>

            <div className="p-4 rounded-lg border border-border bg-elevated">
              <pre className="text-sm text-primary whitespace-pre-wrap font-sans">
                {`Draft an email to ${contact.first_name} ${contact.last_name}${contact.title ? `, ${contact.title}` : ''}${companyName ? ` at ${companyName}` : ''}.

Their email is: ${contact.email}

Please write a professional, personalized outreach email. Keep it concise (under 150 words).`}
              </pre>
            </div>

            <div className="flex items-center gap-3">
              <Button variant="secondary" onClick={handleCopyClaudePrompt}>
                {copied ? (
                  <>
                    <Check className="h-4 w-4 mr-1" />
                    Copied!
                  </>
                ) : (
                  <>
                    <Copy className="h-4 w-4 mr-1" />
                    Copy Prompt
                  </>
                )}
              </Button>
              <a
                href="https://claude.ai"
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex items-center gap-1 text-sm text-accent hover:text-accent-hover"
              >
                Open Claude
                <ExternalLink className="h-3 w-3" />
              </a>
            </div>

            <p className="text-xs text-muted">
              After Claude generates your email, come back here and paste it using
              "Write from scratch".
            </p>
          </div>
        )}
      </DialogContent>

      {/* Footer with send button (only for manual/template-edit steps) */}
      {(step === 'manual' || step === 'template-edit') && (
        <div className="flex items-center justify-end p-6 border-t border-border">
          <Button
            onClick={handleSend}
            disabled={(!selectedThreadId && !subject.trim()) || !body.trim() || isSending || !isGmailConnected}
          >
            {isSending ? (
              <Loader2 className="h-4 w-4 mr-1 animate-spin" />
            ) : (
              <Send className="h-4 w-4 mr-1" />
            )}
            {isSending ? 'Sending...' : 'Send Email'}
          </Button>
        </div>
      )}
    </Dialog>
  );
}
