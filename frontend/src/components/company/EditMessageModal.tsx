import { useState, useEffect } from 'react';
import { X, Copy, Check } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Textarea } from '@/components/ui/textarea';
import type { Message } from '@/types/message';

interface EditMessageModalProps {
  message: Message;
  isOpen: boolean;
  onClose: () => void;
  onSave: (messageId: string, data: { subject: string; body_text: string }) => Promise<void>;
}

export function EditMessageModal({ message, isOpen, onClose, onSave }: EditMessageModalProps) {
  const [subject, setSubject] = useState(message.subject);
  const [bodyText, setBodyText] = useState(message.body_text);
  const [isSaving, setIsSaving] = useState(false);
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    setSubject(message.subject);
    setBodyText(message.body_text);
  }, [message]);

  useEffect(() => {
    const handleEscape = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose();
    };
    if (isOpen) {
      document.addEventListener('keydown', handleEscape);
      document.body.style.overflow = 'hidden';
    }
    return () => {
      document.removeEventListener('keydown', handleEscape);
      document.body.style.overflow = 'unset';
    };
  }, [isOpen, onClose]);

  if (!isOpen) return null;

  const handleSave = async () => {
    setIsSaving(true);
    try {
      await onSave(message.id, { subject, body_text: bodyText });
      onClose();
    } finally {
      setIsSaving(false);
    }
  };

  const handleCopy = async () => {
    const emailContent = `To: ${message.to_email}\nSubject: ${subject}\n\n${bodyText}`;
    await navigator.clipboard.writeText(emailContent);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center">
      {/* Backdrop */}
      <div className="absolute inset-0 bg-black/50" onClick={onClose} />

      {/* Modal */}
      <div className="relative bg-surface border border-border rounded-lg shadow-xl w-full max-w-2xl max-h-[90vh] overflow-hidden flex flex-col m-4">
        {/* Header */}
        <div className="flex items-center justify-between px-6 py-4 border-b border-border">
          <h2 className="text-lg font-semibold text-primary">Edit Draft</h2>
          <button
            onClick={onClose}
            className="text-secondary hover:text-primary transition-colors"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        {/* Content */}
        <div className="flex-1 overflow-y-auto p-6 space-y-4">
          {/* To field (read-only) */}
          <div>
            <label className="block text-sm font-medium text-primary mb-1.5">To</label>
            <div className="h-10 px-3 py-2 rounded-md border border-border bg-elevated text-sm text-secondary flex items-center">
              {message.to_name ? `${message.to_name} <${message.to_email}>` : message.to_email}
            </div>
          </div>

          {/* Subject */}
          <Input
            label="Subject"
            value={subject}
            onChange={(e) => setSubject(e.target.value)}
            placeholder="Email subject"
          />

          {/* Body */}
          <div>
            <label className="block text-sm font-medium text-primary mb-1.5">Message</label>
            <Textarea
              value={bodyText}
              onChange={(e) => setBodyText(e.target.value)}
              placeholder="Email body"
              className="min-h-[250px]"
            />
          </div>
        </div>

        {/* Footer */}
        <div className="flex items-center justify-end gap-3 px-6 py-4 border-t border-border bg-elevated/30">
          <Button variant="ghost" onClick={onClose} disabled={isSaving}>
            Cancel
          </Button>
          <Button variant="secondary" onClick={handleCopy} disabled={isSaving}>
            {copied ? (
              <>
                <Check className="h-4 w-4 mr-2" />
                Copied
              </>
            ) : (
              <>
                <Copy className="h-4 w-4 mr-2" />
                Copy to Clipboard
              </>
            )}
          </Button>
          <Button onClick={handleSave} disabled={isSaving}>
            {isSaving ? 'Saving...' : 'Save Draft'}
          </Button>
        </div>
      </div>
    </div>
  );
}
