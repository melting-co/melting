import { useState, useEffect } from 'react';
import { X, Send, Loader2 } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Textarea } from '@/components/ui/textarea';
import { useAuthenticatedFetch } from '@/hooks/useAuthenticatedFetch';
import { API_ENDPOINTS } from '@/lib/constants';
import type { Message } from '@/types/message';

interface ReplyModalProps {
  isOpen: boolean;
  onClose: () => void;
  message: Message;
  companyId: string;
  onSent?: () => void;
}

export function ReplyModal({
  isOpen,
  onClose,
  message,
  companyId,
  onSent,
}: ReplyModalProps) {
  const authenticatedFetch = useAuthenticatedFetch();

  // State
  const [subject, setSubject] = useState('');
  const [body, setBody] = useState('');
  const [isSending, setIsSending] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // Initialize subject with "Re:" prefix when modal opens
  useEffect(() => {
    if (isOpen) {
      const originalSubject = message.subject || '';
      // Add "Re:" prefix if not already present
      const replySubject = originalSubject.toLowerCase().startsWith('re:')
        ? originalSubject
        : `Re: ${originalSubject}`;
      setSubject(replySubject);
      setBody('');
      setError(null);
    }
  }, [isOpen, message.subject]);

  // Handle escape key
  useEffect(() => {
    const handleEscape = (e: KeyboardEvent) => {
      if (e.key === 'Escape' && !isSending) onClose();
    };
    if (isOpen) {
      document.addEventListener('keydown', handleEscape);
      document.body.style.overflow = 'hidden';
    }
    return () => {
      document.removeEventListener('keydown', handleEscape);
      document.body.style.overflow = 'unset';
    };
  }, [isOpen, onClose, isSending]);

  if (!isOpen) return null;

  const handleSend = async () => {
    if (!subject.trim() || !body.trim()) {
      setError('Subject and body are required');
      return;
    }

    if (!message.contact_id) {
      setError('Cannot reply: no contact associated with this message');
      return;
    }

    setIsSending(true);
    setError(null);

    try {
      const response = await authenticatedFetch(API_ENDPOINTS.MESSAGES.SEND, {
        method: 'POST',
        body: JSON.stringify({
          contact_id: message.contact_id,
          subject: subject.trim(),
          body: body.trim(),
          company_id: companyId,
          gmail_thread_id: message.gmail_thread_id,
          received_message_id: message.id,
        }),
      });

      const data = await response.json();
      if (data.status === 'success') {
        onSent?.();
        onClose();
      } else {
        setError(data.message || 'Failed to send reply');
      }
    } catch (err) {
      setError('Failed to send reply');
    } finally {
      setIsSending(false);
    }
  };

  // Get display name for the recipient
  const recipientName = message.from_name || message.from_email || 'Unknown';
  const recipientEmail = message.from_email || '';

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center">
      {/* Backdrop */}
      <div className="absolute inset-0 bg-black/50" onClick={!isSending ? onClose : undefined} />

      {/* Modal */}
      <div className="relative bg-surface border border-border rounded-lg shadow-xl w-full max-w-2xl max-h-[90vh] overflow-hidden flex flex-col m-4">
        {/* Header */}
        <div className="flex items-center justify-between px-6 py-4 border-b border-border">
          <h2 className="text-lg font-semibold text-primary">Reply to Message</h2>
          <button
            onClick={onClose}
            className="text-secondary hover:text-primary transition-colors"
            disabled={isSending}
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

          <div className="space-y-4">
            {/* Recipient info */}
            <div className="p-3 bg-elevated rounded-lg">
              <p className="text-sm text-secondary">Replying to:</p>
              <p className="font-medium text-primary">{recipientName}</p>
              {recipientEmail && recipientName !== recipientEmail && (
                <p className="text-sm text-muted">{recipientEmail}</p>
              )}
            </div>

            {/* Original message preview */}
            <div className="p-3 bg-elevated/50 rounded-lg border border-border">
              <p className="text-xs text-muted mb-2">Original message:</p>
              <p className="text-sm text-secondary italic line-clamp-3">
                {message.body_text}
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
                disabled={isSending}
              />
            </div>

            {/* Body */}
            <div>
              <label className="block text-sm font-medium text-primary mb-1.5">
                Your Reply
              </label>
              <Textarea
                value={body}
                onChange={(e) => setBody(e.target.value)}
                placeholder="Type your reply..."
                className="min-h-[200px]"
                disabled={isSending}
                autoFocus
              />
            </div>
          </div>
        </div>

        {/* Footer */}
        <div className="flex items-center justify-end gap-3 px-6 py-4 border-t border-border bg-elevated/30">
          <Button variant="ghost" onClick={onClose} disabled={isSending}>
            Cancel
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
                Send Reply
              </>
            )}
          </Button>
        </div>
      </div>
    </div>
  );
}
