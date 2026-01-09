import { useState, useEffect, useCallback } from 'react';
import { Input } from '@/components/ui/input';
import { Textarea } from '@/components/ui/textarea';
import { Button } from '@/components/ui/button';
import { Sparkles, Save, Paperclip, Link } from 'lucide-react';
import type { StudioDraft } from '@/types/studio';

interface DraftEditorProps {
  draft: StudioDraft | null;
  hooksUsed: string[];
  isLoading: boolean;
  isGenerating: boolean;
  onSave: (draft: StudioDraft) => void;
  onGenerate: () => Promise<unknown>;
}

export function DraftEditor({ draft, hooksUsed, isLoading, isGenerating, onSave, onGenerate }: DraftEditorProps) {
  const [subject, setSubject] = useState('');
  const [body, setBody] = useState('');
  const [isDirty, setIsDirty] = useState(false);

  // Sync with draft from session
  useEffect(() => {
    if (draft) {
      setSubject(draft.subject);
      setBody(draft.body);
      setIsDirty(false);
    }
  }, [draft]);

  const handleSubjectChange = useCallback((value: string) => {
    setSubject(value);
    setIsDirty(true);
  }, []);

  const handleBodyChange = useCallback((value: string) => {
    setBody(value);
    setIsDirty(true);
  }, []);

  const handleSave = useCallback(() => {
    onSave({
      subject,
      body,
      include_resume: draft?.include_resume ?? false,
      links: draft?.links ?? null,
    });
    setIsDirty(false);
  }, [subject, body, draft, onSave]);

  const wordCount = body.split(/\s+/).filter(Boolean).length;
  const charCount = subject.length;

  // Loading state (creating session)
  if (isLoading) {
    return (
      <div className="flex-1 flex flex-col items-center justify-center gap-4 bg-surface rounded-lg border border-border p-8">
        <div className="relative">
          <div className="w-12 h-12 rounded-full border-2 border-accent/30 animate-spin border-t-accent" />
          <Sparkles className="absolute inset-0 m-auto w-5 h-5 text-accent" />
        </div>
        <div className="text-center">
          <p className="text-primary font-medium">Setting up studio...</p>
          <p className="text-secondary text-sm mt-1">
            Loading contact and company context
          </p>
        </div>
      </div>
    );
  }

  // Generating state
  if (isGenerating) {
    return (
      <div className="flex-1 flex flex-col items-center justify-center gap-4 bg-surface rounded-lg border border-border p-8">
        <div className="relative">
          <div className="w-12 h-12 rounded-full border-2 border-accent/30 animate-spin border-t-accent" />
          <Sparkles className="absolute inset-0 m-auto w-5 h-5 text-accent" />
        </div>
        <div className="text-center">
          <p className="text-primary font-medium">Generating personalized email...</p>
          <p className="text-secondary text-sm mt-1">
            Analyzing contact, company, and your profile
          </p>
        </div>
      </div>
    );
  }

  // Empty state - no draft yet
  if (!draft) {
    return (
      <div className="flex-1 flex flex-col items-center justify-center gap-4 bg-surface rounded-lg border border-border p-8">
        <Sparkles className="w-12 h-12 text-muted" />
        <div className="text-center">
          <p className="text-primary font-medium">Ready to compose</p>
          <p className="text-secondary text-sm mt-1">
            Generate a personalized draft or start writing from scratch
          </p>
        </div>
        <Button onClick={onGenerate} className="mt-2">
          <Sparkles className="w-4 h-4 mr-2" />
          Generate Draft
        </Button>
      </div>
    );
  }

  return (
    <div className="flex-1 flex flex-col bg-surface rounded-lg border border-border">
      {/* Header */}
      <div className="flex items-center justify-between px-4 py-3 border-b border-border">
        <h2 className="font-medium text-primary">Email Draft</h2>
        {isDirty && (
          <Button variant="ghost" size="sm" onClick={handleSave}>
            <Save className="w-4 h-4 mr-1" />
            Save
          </Button>
        )}
      </div>

      {/* Editor Content */}
      <div className="flex-1 flex flex-col p-4 gap-4 overflow-auto">
        {/* Subject Field */}
        <div className="space-y-1.5">
          <label className="text-sm font-medium text-secondary">Subject</label>
          <Input
            value={subject}
            onChange={(e) => handleSubjectChange(e.target.value)}
            placeholder="Email subject..."
            className="text-base"
          />
          <div className="flex justify-end">
            <span className={`text-xs ${charCount > 60 ? 'text-warning' : 'text-muted'}`}>
              {charCount}/60 characters
            </span>
          </div>
        </div>

        {/* Body Field */}
        <div className="flex-1 flex flex-col space-y-1.5 min-h-0">
          <label className="text-sm font-medium text-secondary">Body</label>
          <Textarea
            value={body}
            onChange={(e) => handleBodyChange(e.target.value)}
            placeholder="Email body..."
            className="flex-1 min-h-[300px] text-base leading-relaxed resize-none"
          />
          <div className="flex justify-end">
            <span className={`text-xs ${wordCount > 150 ? 'text-warning' : 'text-muted'}`}>
              {wordCount} words
            </span>
          </div>
        </div>

        {/* Attachments */}
        {draft && (draft.include_resume || (draft.links && draft.links.length > 0)) && (
          <div className="space-y-2 pt-2 border-t border-border">
            <p className="text-xs font-medium text-secondary uppercase tracking-wide">
              Attachments
            </p>
            <div className="flex flex-wrap gap-2">
              {draft.include_resume && (
                <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-md text-xs bg-blue-500/10 text-blue-400 border border-blue-500/20">
                  <Paperclip className="w-3 h-3" />
                  Resume attached
                </span>
              )}
              {draft.links && draft.links.map((link, i) => (
                <span
                  key={i}
                  className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-md text-xs bg-purple-500/10 text-purple-400 border border-purple-500/20"
                >
                  <Link className="w-3 h-3" />
                  {link.label}
                </span>
              ))}
            </div>
          </div>
        )}

        {/* Personalization Hooks */}
        {hooksUsed.length > 0 && (
          <div className="space-y-2 pt-2 border-t border-border">
            <p className="text-xs font-medium text-secondary uppercase tracking-wide">
              Personalization Used
            </p>
            <div className="flex flex-wrap gap-1.5">
              {hooksUsed.map((hook, i) => (
                <span
                  key={i}
                  className="inline-flex items-center px-2 py-0.5 rounded-full text-xs bg-accent/10 text-accent"
                >
                  {formatHook(hook)}
                </span>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

// Helper to format hook names for display
function formatHook(hook: string): string {
  return hook
    .replace(/_/g, ' ')
    .replace(/\b\w/g, (c) => c.toUpperCase());
}
