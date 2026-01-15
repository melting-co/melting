import { useState } from 'react';
import {
  X,
  Paperclip,
  FileText,
  Link2,
  ChevronDown,
  Sparkles,
  Eye,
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
import type { TrackedContact } from '@/types';

interface MessageComposerProps {
  open: boolean;
  onClose: () => void;
  contact?: TrackedContact | null;
  companyName?: string;
  /** Pre-filled subject (for replies or sequence drafts) */
  initialSubject?: string;
  /** Pre-filled body (for sequence drafts) */
  initialBody?: string;
  /** Sequence context for draft review mode */
  sequenceContext?: {
    name: string;
    currentStep: number;
    totalSteps: number;
    personalizationHooks?: string[];
  };
  /** Callback when message is sent */
  onSend?: (data: { subject: string; body: string; attachResume: boolean; links: LinkAttachment[] }) => void;
}

interface LinkAttachment {
  url: string;
  label: string;
}

interface Template {
  id: string;
  name: string;
  description: string;
  category: 'outreach' | 'followup' | 'thank_you' | 'general';
  isFavorite: boolean;
}

// Mock templates
const mockTemplates: Template[] = [
  {
    id: 'cold_outreach',
    name: 'Cold Outreach',
    description: 'Professional intro for first contact',
    category: 'outreach',
    isFavorite: true,
  },
  {
    id: 'followup',
    name: 'Follow-up',
    description: 'Gentle nudge after no response',
    category: 'followup',
    isFavorite: false,
  },
  {
    id: 'thank_you',
    name: 'Thank You',
    description: 'Post-interview gratitude',
    category: 'thank_you',
    isFavorite: false,
  },
];

export function MessageComposer({
  open,
  onClose,
  contact,
  companyName,
  initialSubject = '',
  initialBody = '',
  sequenceContext,
  onSend,
}: MessageComposerProps) {
  const [subject, setSubject] = useState(initialSubject);
  const [body, setBody] = useState(initialBody);
  const [attachResume, setAttachResume] = useState(true);
  const [links, setLinks] = useState<LinkAttachment[]>([]);
  const [showLinkInput, setShowLinkInput] = useState(false);
  const [newLinkUrl, setNewLinkUrl] = useState('');
  const [newLinkLabel, setNewLinkLabel] = useState('');
  const [selectedTemplate, setSelectedTemplate] = useState<Template | null>(
    mockTemplates[0] ?? null
  );
  const [showTemplateSelector, setShowTemplateSelector] = useState(false);
  const [showPreview, setShowPreview] = useState(false);

  const handleAddLink = () => {
    if (newLinkUrl && newLinkLabel && links.length < 5) {
      setLinks([...links, { url: newLinkUrl, label: newLinkLabel }]);
      setNewLinkUrl('');
      setNewLinkLabel('');
      setShowLinkInput(false);
    }
  };

  const handleRemoveLink = (index: number) => {
    setLinks(links.filter((_, i) => i !== index));
  };

  const handleSend = () => {
    onSend?.({ subject, body, attachResume, links });
    onClose();
  };

  const handleSaveDraft = () => {
    // TODO: Implement save draft
    onClose();
  };

  const isDraftReview = !!sequenceContext;
  const fullName = contact
    ? `${contact.first_name} ${contact.last_name}`
    : 'Recipient';

  return (
    <Dialog open={open} onClose={onClose} className="max-w-3xl">
      <DialogHeader onClose={onClose}>
        <DialogTitle>
          {isDraftReview ? 'Review Draft' : 'New Message'}
        </DialogTitle>
        {isDraftReview && sequenceContext && (
          <div className="flex items-center gap-2 mt-2">
            <Badge variant="secondary">
              Step {sequenceContext.currentStep} of {sequenceContext.totalSteps}
            </Badge>
            <span className="text-sm text-muted">
              {sequenceContext.name}
            </span>
          </div>
        )}
      </DialogHeader>

      <DialogContent>
        <div className="space-y-4">
          {/* Recipient */}
          <div>
            <label className="text-sm font-medium text-secondary mb-1.5 block">
              To
            </label>
            <div className="flex items-center gap-2 p-3 rounded-lg border border-border bg-surface">
              <span className="text-sm text-primary font-medium">
                {fullName}
              </span>
              {contact?.title && (
                <>
                  <span className="text-muted">·</span>
                  <span className="text-sm text-secondary">{contact.title}</span>
                </>
              )}
              {companyName && (
                <>
                  <span className="text-muted">·</span>
                  <span className="text-sm text-secondary">{companyName}</span>
                </>
              )}
              {contact?.email && (
                <span className="text-xs text-muted ml-auto">
                  {contact.email}
                </span>
              )}
            </div>
          </div>

          {/* Template selector (only for new messages) */}
          {!isDraftReview && (
            <div>
              <label className="text-sm font-medium text-secondary mb-1.5 block">
                Template
              </label>
              <button
                onClick={() => setShowTemplateSelector(!showTemplateSelector)}
                className="w-full flex items-center justify-between p-3 rounded-lg border border-border bg-surface hover:bg-elevated transition-colors"
              >
                <div className="flex items-center gap-2">
                  {selectedTemplate?.isFavorite && (
                    <Sparkles className="h-4 w-4 text-accent" />
                  )}
                  <span className="text-sm text-primary">
                    {selectedTemplate?.name || 'Select template'}
                  </span>
                  {selectedTemplate && (
                    <span className="text-xs text-muted">
                      - {selectedTemplate.description}
                    </span>
                  )}
                </div>
                <ChevronDown
                  className={cn(
                    'h-4 w-4 text-muted transition-transform',
                    showTemplateSelector && 'rotate-180'
                  )}
                />
              </button>
              {showTemplateSelector && (
                <div className="mt-2 p-2 rounded-lg border border-border bg-surface">
                  {mockTemplates.map((template) => (
                    <button
                      key={template.id}
                      onClick={() => {
                        setSelectedTemplate(template);
                        setShowTemplateSelector(false);
                      }}
                      className={cn(
                        'w-full flex items-center gap-2 p-2 rounded text-left hover:bg-elevated transition-colors',
                        selectedTemplate?.id === template.id && 'bg-elevated'
                      )}
                    >
                      {template.isFavorite && (
                        <Sparkles className="h-4 w-4 text-accent" />
                      )}
                      <div>
                        <p className="text-sm text-primary">{template.name}</p>
                        <p className="text-xs text-muted">
                          {template.description}
                        </p>
                      </div>
                    </button>
                  ))}
                </div>
              )}
            </div>
          )}

          {/* Personalization hooks (for draft review) */}
          {isDraftReview && sequenceContext?.personalizationHooks && (
            <div className="bg-accent/10 rounded-lg border border-accent/20 p-3">
              <div className="flex items-center gap-2 mb-2">
                <Sparkles className="h-4 w-4 text-accent" />
                <span className="text-sm font-medium text-accent">
                  Personalization hooks used
                </span>
              </div>
              <ul className="space-y-1">
                {sequenceContext.personalizationHooks.map((hook, i) => (
                  <li key={i} className="text-sm text-secondary flex items-start gap-2">
                    <span className="text-muted">•</span>
                    {hook}
                  </li>
                ))}
              </ul>
            </div>
          )}

          {/* Subject */}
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

          {/* Body */}
          <div>
            <label className="text-sm font-medium text-secondary mb-1.5 block">
              Message
            </label>
            <Textarea
              value={body}
              onChange={(e) => setBody(e.target.value)}
              placeholder="Write your message..."
              rows={8}
              className="font-mono text-sm"
            />
            <div className="flex justify-end mt-1">
              <span className="text-xs text-muted">
                {body.length} characters
              </span>
            </div>
          </div>

          {/* Attachments */}
          <div className="space-y-3">
            <label className="text-sm font-medium text-secondary block">
              Attachments
            </label>

            {/* Resume toggle */}
            <label className="flex items-center gap-3 p-3 rounded-lg border border-border bg-surface cursor-pointer hover:bg-elevated transition-colors">
              <input
                type="checkbox"
                checked={attachResume}
                onChange={(e) => setAttachResume(e.target.checked)}
                className="rounded border-border"
              />
              <FileText className="h-4 w-4 text-muted" />
              <div className="flex-1">
                <p className="text-sm text-primary">Attach Resume</p>
                <p className="text-xs text-muted">resume_2024.pdf - 2MB</p>
              </div>
            </label>

            {/* Links */}
            <div className="space-y-2">
              {links.map((link, i) => (
                <div
                  key={i}
                  className="flex items-center gap-2 p-2 rounded-lg border border-border bg-surface"
                >
                  <Link2 className="h-4 w-4 text-muted" />
                  <span className="text-sm text-primary flex-1">
                    {link.label}
                  </span>
                  <span className="text-xs text-muted truncate max-w-[150px]">
                    {link.url}
                  </span>
                  <button
                    onClick={() => handleRemoveLink(i)}
                    className="p-1 hover:bg-elevated rounded"
                  >
                    <X className="h-3 w-3 text-muted" />
                  </button>
                </div>
              ))}

              {showLinkInput ? (
                <div className="p-3 rounded-lg border border-border bg-surface space-y-2">
                  <Input
                    value={newLinkUrl}
                    onChange={(e) => setNewLinkUrl(e.target.value)}
                    placeholder="https://..."
                    className="text-sm"
                  />
                  <Input
                    value={newLinkLabel}
                    onChange={(e) => setNewLinkLabel(e.target.value)}
                    placeholder="Label (e.g., GitHub Profile)"
                    className="text-sm"
                  />
                  <div className="flex justify-end gap-2">
                    <Button
                      size="sm"
                      variant="ghost"
                      onClick={() => {
                        setShowLinkInput(false);
                        setNewLinkUrl('');
                        setNewLinkLabel('');
                      }}
                    >
                      Cancel
                    </Button>
                    <Button
                      size="sm"
                      onClick={handleAddLink}
                      disabled={!newLinkUrl || !newLinkLabel}
                    >
                      Add
                    </Button>
                  </div>
                </div>
              ) : (
                links.length < 5 && (
                  <button
                    onClick={() => setShowLinkInput(true)}
                    className="flex items-center gap-2 text-sm text-accent hover:text-accent-hover"
                  >
                    <Paperclip className="h-4 w-4" />
                    Add link
                  </button>
                )
              )}

              {links.length >= 5 && (
                <p className="text-xs text-muted">Maximum 5 links reached</p>
              )}
            </div>
          </div>
        </div>
      </DialogContent>

      {/* Footer */}
      <div className="flex items-center justify-between p-6 border-t border-border">
        <div className="flex items-center gap-2">
          <Button variant="ghost" size="sm" onClick={handleSaveDraft}>
            Save Draft
          </Button>
          <Button
            variant="ghost"
            size="sm"
            onClick={() => setShowPreview(!showPreview)}
          >
            <Eye className="h-4 w-4 mr-1" />
            Preview
          </Button>
        </div>
        <div className="flex items-center gap-2">
          {isDraftReview && (
            <>
              <Button variant="ghost" onClick={onClose}>
                Skip
              </Button>
              <Button
                variant="secondary"
                onClick={() => {
                  // TODO: Regenerate draft
                }}
              >
                <Sparkles className="h-4 w-4 mr-1" />
                Regenerate
              </Button>
            </>
          )}
          <Button onClick={handleSend} disabled={!subject || !body}>
            Send
          </Button>
        </div>
      </div>
    </Dialog>
  );
}
