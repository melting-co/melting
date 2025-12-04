import { useState, useEffect } from 'react';
import { X, ChevronLeft, Send, Star, FileText, Loader2 } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Textarea } from '@/components/ui/textarea';
import { useTemplates } from '@/hooks/useTemplates';
import { useAuthenticatedFetch } from '@/hooks/useAuthenticatedFetch';
import { API_ENDPOINTS } from '@/lib/constants';
import type { Contact } from './ContactsList';
import type { EmailTemplate } from '@/types/templates';
import { cn } from '@/lib/utils';

interface SendTemplateModalProps {
  isOpen: boolean;
  onClose: () => void;
  contact: Contact;
  companyId: string;
  companyName?: string;
  onSent?: () => void;
}

type Step = 'select' | 'preview' | 'sending';

const CATEGORY_LABELS: Record<string, string> = {
  outreach: 'Outreach',
  followup: 'Follow-up',
  thank_you: 'Thank You',
  general: 'General',
};

export function SendTemplateModal({
  isOpen,
  onClose,
  contact,
  companyId,
  companyName,
  onSent,
}: SendTemplateModalProps) {
  const authenticatedFetch = useAuthenticatedFetch();
  const { userTemplates, systemTemplates, isLoading: isLoadingTemplates } = useTemplates();

  // State
  const [step, setStep] = useState<Step>('select');
  const [selectedTemplate, setSelectedTemplate] = useState<EmailTemplate | null>(null);
  const [subject, setSubject] = useState('');
  const [body, setBody] = useState('');
  const [isLoadingPreview, setIsLoadingPreview] = useState(false);
  const [isSending, setIsSending] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // All templates sorted: favorites first, then user templates, then system templates
  const allTemplates = [
    ...userTemplates.filter((t) => t.is_favorite),
    ...systemTemplates.filter((t) => t.is_favorite),
    ...userTemplates.filter((t) => !t.is_favorite),
    ...systemTemplates.filter((t) => !t.is_favorite),
  ];

  // Reset state when modal opens/closes
  useEffect(() => {
    if (isOpen) {
      setStep('select');
      setSelectedTemplate(null);
      setSubject('');
      setBody('');
      setError(null);
    }
  }, [isOpen]);

  // Handle escape key
  useEffect(() => {
    const handleEscape = (e: KeyboardEvent) => {
      if (e.key === 'Escape' && step !== 'sending') onClose();
    };
    if (isOpen) {
      document.addEventListener('keydown', handleEscape);
      document.body.style.overflow = 'hidden';
    }
    return () => {
      document.removeEventListener('keydown', handleEscape);
      document.body.style.overflow = 'unset';
    };
  }, [isOpen, onClose, step]);

  if (!isOpen) return null;

  const handleSelectTemplate = async (template: EmailTemplate) => {
    setSelectedTemplate(template);
    setError(null);
    setIsLoadingPreview(true);

    try {
      // Preview the template with real contact/company data
      const response = await authenticatedFetch(API_ENDPOINTS.TEMPLATES.PREVIEW(template.id), {
        method: 'POST',
        body: JSON.stringify({
          contact_id: contact.id,
          company_id: companyId,
          use_sample_data: false,
        }),
      });

      const data = await response.json();
      if (data.status === 'success') {
        setSubject(data.data.subject);
        setBody(data.data.body);
        setStep('preview');
      } else {
        setError(data.message || 'Failed to preview template');
      }
    } catch (err) {
      setError('Failed to preview template');
    } finally {
      setIsLoadingPreview(false);
    }
  };

  const handleBack = () => {
    setStep('select');
    setSelectedTemplate(null);
    setSubject('');
    setBody('');
    setError(null);
  };

  const handleSend = async () => {
    if (!subject.trim() || !body.trim()) {
      setError('Subject and body are required');
      return;
    }

    setStep('sending');
    setIsSending(true);
    setError(null);

    try {
      const response = await authenticatedFetch(API_ENDPOINTS.MESSAGES.SEND, {
        method: 'POST',
        body: JSON.stringify({
          contact_id: contact.id,
          subject: subject.trim(),
          body: body.trim(),
          company_id: companyId,
          template_id: selectedTemplate?.id,
        }),
      });

      const data = await response.json();
      if (data.status === 'success') {
        onSent?.();
        onClose();
      } else {
        setError(data.message || 'Failed to send message');
        setStep('preview');
      }
    } catch (err) {
      setError('Failed to send message');
      setStep('preview');
    } finally {
      setIsSending(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center">
      {/* Backdrop */}
      <div className="absolute inset-0 bg-black/50" onClick={step !== 'sending' ? onClose : undefined} />

      {/* Modal */}
      <div className="relative bg-surface border border-border rounded-lg shadow-xl w-full max-w-2xl max-h-[90vh] overflow-hidden flex flex-col m-4">
        {/* Header */}
        <div className="flex items-center justify-between px-6 py-4 border-b border-border">
          <div className="flex items-center gap-3">
            {step === 'preview' && (
              <button
                onClick={handleBack}
                className="text-secondary hover:text-primary transition-colors"
                disabled={isSending}
              >
                <ChevronLeft className="h-5 w-5" />
              </button>
            )}
            <h2 className="text-lg font-semibold text-primary">
              {step === 'select' && 'Select Template'}
              {step === 'preview' && 'Preview & Send'}
              {step === 'sending' && 'Sending...'}
            </h2>
          </div>
          <button
            onClick={onClose}
            className="text-secondary hover:text-primary transition-colors"
            disabled={step === 'sending'}
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        {/* Content */}
        <div className="flex-1 overflow-y-auto p-6">
          {/* Error message */}
          {error && (
            <div className="rounded-md bg-error/10 border border-error/20 p-3 text-sm text-error mb-4">
              {error}
            </div>
          )}

          {/* Step 1: Template Selection */}
          {step === 'select' && (
            <div className="space-y-4">
              {/* Recipient info */}
              <div className="p-3 bg-elevated rounded-lg">
                <p className="text-sm text-secondary">Sending to:</p>
                <p className="font-medium text-primary">{contact.name}</p>
                <p className="text-sm text-muted">{contact.email}</p>
                {companyName && (
                  <p className="text-sm text-muted">{companyName}</p>
                )}
              </div>

              {/* Templates list */}
              {isLoadingTemplates ? (
                <div className="flex items-center justify-center py-12">
                  <Loader2 className="h-8 w-8 animate-spin text-muted" />
                </div>
              ) : allTemplates.length === 0 ? (
                <div className="text-center py-12">
                  <FileText className="h-12 w-12 mx-auto text-muted mb-4" />
                  <p className="text-secondary">No templates available</p>
                  <p className="text-sm text-muted">Create templates in Settings to use them here</p>
                </div>
              ) : (
                <div className="space-y-2">
                  <p className="text-sm text-secondary font-medium">Choose a template:</p>
                  {allTemplates.map((template) => (
                    <button
                      key={template.id}
                      onClick={() => handleSelectTemplate(template)}
                      disabled={isLoadingPreview}
                      className={cn(
                        'w-full text-left p-4 rounded-lg border border-border',
                        'hover:bg-elevated hover:border-accent/50 transition-colors',
                        'disabled:opacity-50 disabled:cursor-not-allowed',
                        isLoadingPreview && selectedTemplate?.id === template.id && 'border-accent'
                      )}
                    >
                      <div className="flex items-start gap-3">
                        <div className="flex-1 min-w-0">
                          <div className="flex items-center gap-2">
                            {template.is_favorite && (
                              <Star className="h-4 w-4 text-warning fill-warning flex-shrink-0" />
                            )}
                            <span className="font-medium text-primary truncate">
                              {template.name}
                            </span>
                            <span className="text-xs px-2 py-0.5 rounded bg-elevated text-muted flex-shrink-0">
                              {template.is_system ? 'Platform' : 'My Template'}
                            </span>
                          </div>
                          {template.description && (
                            <p className="text-sm text-secondary mt-1 line-clamp-2">
                              {template.description}
                            </p>
                          )}
                          <p className="text-xs text-muted mt-1">
                            Category: {CATEGORY_LABELS[template.category] || template.category}
                          </p>
                        </div>
                        {isLoadingPreview && selectedTemplate?.id === template.id && (
                          <Loader2 className="h-5 w-5 animate-spin text-accent flex-shrink-0" />
                        )}
                      </div>
                    </button>
                  ))}
                </div>
              )}
            </div>
          )}

          {/* Step 2: Preview & Edit */}
          {(step === 'preview' || step === 'sending') && (
            <div className="space-y-4">
              {/* Recipient info */}
              <div className="p-3 bg-elevated rounded-lg">
                <p className="text-sm text-secondary">To:</p>
                <p className="font-medium text-primary">
                  {contact.name} &lt;{contact.email}&gt;
                </p>
              </div>

              {/* Subject */}
              <div>
                <label className="block text-sm font-medium text-primary mb-1.5">
                  Subject
                </label>
                <Input
                  value={subject}
                  onChange={(e) => setSubject(e.target.value)}
                  placeholder="Email subject"
                  disabled={step === 'sending'}
                />
              </div>

              {/* Body */}
              <div>
                <label className="block text-sm font-medium text-primary mb-1.5">
                  Message
                </label>
                <Textarea
                  value={body}
                  onChange={(e) => setBody(e.target.value)}
                  placeholder="Email body"
                  className="min-h-[200px]"
                  disabled={step === 'sending'}
                />
              </div>

              {selectedTemplate && (
                <p className="text-xs text-muted">
                  Using template: {selectedTemplate.name}
                </p>
              )}
            </div>
          )}
        </div>

        {/* Footer */}
        <div className="flex items-center justify-end gap-3 px-6 py-4 border-t border-border bg-elevated/30">
          {step === 'select' && (
            <Button variant="ghost" onClick={onClose}>
              Cancel
            </Button>
          )}

          {step === 'preview' && (
            <>
              <Button variant="ghost" onClick={handleBack} disabled={isSending}>
                Back
              </Button>
              <Button onClick={handleSend} disabled={isSending || !subject.trim() || !body.trim()}>
                {isSending ? (
                  <>
                    <Loader2 className="h-4 w-4 mr-2 animate-spin" />
                    Sending...
                  </>
                ) : (
                  <>
                    <Send className="h-4 w-4 mr-2" />
                    Send Email
                  </>
                )}
              </Button>
            </>
          )}

          {step === 'sending' && (
            <div className="flex items-center gap-2 text-muted">
              <Loader2 className="h-4 w-4 animate-spin" />
              Sending email...
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
