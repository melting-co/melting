import { useEffect, useCallback, useRef } from 'react';
import { Button } from '@/components/ui/button';
import { ArrowLeft, Send, X, User, Building2, Mail, RefreshCw } from 'lucide-react';
import { useStudio } from '@/hooks/useStudio';
import { DraftEditor } from './DraftEditor';
import { AgentChat } from './AgentChat';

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

interface PersonalizationStudioProps {
  contactId: string;
  companyId: string;
  jobId?: string;
  context?: StudioContext;
  onClose: () => void;
  onSent?: () => void;
  onReconnectGmail?: () => void;
}

/**
 * Personalization Studio page.
 *
 * Simple 2-panel layout: draft editor (left) + agent chat (right).
 * The messaging agent fetches context via tools - frontend just manages IDs and draft.
 */
export function PersonalizationStudio({
  contactId,
  companyId,
  jobId,
  context,
  onClose,
  onSent,
  onReconnectGmail,
}: PersonalizationStudioProps) {
  const {
    session,
    isCreatingSession,
    isGenerating,
    isChatting,
    isSending,
    error,
    needsGmailReauth,
    chatHistory,
    createSession,
    generateDraft,
    chat,
    saveDraft,
    sendEmail,
    clearError,
  } = useStudio({ contactId, companyId, jobId });

  // Track if we've already triggered draft generation
  const hasTriggeredGenerate = useRef(false);

  // Create session on mount
  useEffect(() => {
    createSession();
  }, [createSession]);

  // Generate draft after session created (only once)
  useEffect(() => {
    if (session && !session.draft && !isGenerating && !hasTriggeredGenerate.current) {
      hasTriggeredGenerate.current = true;
      generateDraft();
    }
  }, [session?.id, isGenerating]); // eslint-disable-line react-hooks/exhaustive-deps

  const handleSend = useCallback(async () => {
    const result = await sendEmail();
    if (result) {
      onSent?.();
      onClose();
    }
  }, [sendEmail, onSent, onClose]);

  const handleChat = useCallback(async (message: string) => {
    await chat(message);
  }, [chat]);

  const contactName = context?.contact
    ? `${context.contact.first_name} ${context.contact.last_name}`
    : 'Contact';
  const contactEmail = context?.contact?.email || '';
  const contactTitle = context?.contact?.title;
  const companyName = context?.company?.name || 'Company';

  const canSend = session?.draft && !isSending && !isGenerating;

  return (
    <div className="min-h-screen bg-background flex flex-col">
      {/* Header */}
      <header className="flex items-center justify-between px-6 py-4 border-b border-border bg-surface">
        <div className="flex items-center gap-4">
          <Button variant="ghost" size="icon" onClick={onClose}>
            <ArrowLeft className="w-5 h-5" />
          </Button>
          <div>
            <h1 className="text-lg font-semibold text-primary">Compose Email</h1>
            <div className="flex items-center gap-3 text-sm text-secondary mt-0.5">
              <span className="flex items-center gap-1">
                <User className="w-3.5 h-3.5" />
                {contactName}
                {contactTitle && <span className="text-muted">({contactTitle})</span>}
              </span>
              <span className="text-muted">at</span>
              <span className="flex items-center gap-1">
                <Building2 className="w-3.5 h-3.5" />
                {companyName}
              </span>
            </div>
          </div>
        </div>

        <div className="flex items-center gap-3">
          {contactEmail && (
            <span className="text-xs text-muted flex items-center gap-1">
              <Mail className="w-3 h-3" />
              {contactEmail}
            </span>
          )}
          <Button variant="ghost" onClick={onClose}>
            Cancel
          </Button>
          <Button
            onClick={handleSend}
            disabled={!canSend}
          >
            {isSending ? (
              <>Sending...</>
            ) : (
              <>
                <Send className="w-4 h-4 mr-1" />
                Send
              </>
            )}
          </Button>
        </div>
      </header>

      {/* Error Banner */}
      {error && (
        <div className="mx-6 mt-4 px-4 py-3 rounded-lg bg-error/10 border border-error/20 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <span className="text-sm text-error">{error}</span>
            {needsGmailReauth && onReconnectGmail && (
              <Button
                size="sm"
                variant="outline"
                onClick={() => {
                  clearError();
                  onReconnectGmail();
                }}
                className="border-error/30 text-error hover:bg-error/10"
              >
                <RefreshCw className="w-3.5 h-3.5 mr-1.5" />
                Reconnect Gmail
              </Button>
            )}
          </div>
          <button onClick={clearError} className="text-error hover:text-error/80 ml-2">
            <X className="w-4 h-4" />
          </button>
        </div>
      )}

      {/* Main Content - 2 Panel Layout */}
      <main className="flex-1 flex gap-6 p-6 min-h-0">
        <DraftEditor
          draft={session?.draft || null}
          hooksUsed={session?.hooks_used || []}
          isLoading={isCreatingSession || isGenerating}
          onSave={saveDraft}
        />
        <AgentChat
          chatHistory={chatHistory}
          onSend={handleChat}
          isSending={isChatting}
          isGenerating={isGenerating}
        />
      </main>
    </div>
  );
}
