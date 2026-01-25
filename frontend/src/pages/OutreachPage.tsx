import { useState } from 'react';
import { Link } from 'react-router-dom';
import { FileText, MessageSquare, Building2, User, ChevronDown, ChevronUp, Loader2, AlertCircle, Send, X, Pencil, Mail, ArrowUpRight, ArrowDownLeft } from 'lucide-react';
import { usePendingDrafts, type PendingDraft } from '@/hooks/usePendingDrafts';
import { useAuthenticatedFetch, useGmailStatus } from '@/hooks';
import { API_ENDPOINTS } from '@/lib/constants';
import { cn } from '@/lib/utils';

/** Contact who has replied and needs user response */
interface PendingReply {
  contact_id: string;
  first_name: string | null;
  last_name: string | null;
  email: string | null;
  title: string | null;
  company_id: string;
  company_name: string | null;
  last_response_at: string;
  temperature: string;
  gmail_thread_ids?: string[];
}

/** Message in a conversation thread */
interface ConversationMessage {
  id: string;
  direction: 'inbound' | 'outbound';
  subject: string | null;
  body: string;
  sent_at: string | null;
  created_at: string;
  gmail_thread_id?: string | null;
}

/** Check if error is related to Gmail authentication */
function isGmailAuthError(message: string): boolean {
  const gmailKeywords = ['gmail', 'expired', 'revoked', 'reconnect', 'token'];
  const lowerMessage = message.toLowerCase();
  return gmailKeywords.some(keyword => lowerMessage.includes(keyword));
}

type Tab = 'drafts' | 'replies';

interface DraftCardProps {
  draft: PendingDraft;
  onSent: () => void;
}

function DraftCard({ draft, onSent }: DraftCardProps) {
  const [isExpanded, setIsExpanded] = useState(false);
  const [isEditing, setIsEditing] = useState(false);
  const [editedSubject, setEditedSubject] = useState(draft.subject);
  const [editedBody, setEditedBody] = useState(draft.body);
  const [isSending, setIsSending] = useState(false);
  const [isDiscarding, setIsDiscarding] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const authenticatedFetch = useAuthenticatedFetch();

  const handleApprove = async () => {
    setIsSending(true);
    setError(null);

    try {
      const response = await authenticatedFetch<{ status: string; message?: string }>(
        API_ENDPOINTS.TRACKING_CONTACTS.APPROVE_DRAFT(draft.contact_id),
        {
          method: 'POST',
          body: {
            subject: editedSubject,
            body: editedBody,
            attach_resume: false,
          },
        }
      );

      if (response.status === 'success') {
        onSent();
      } else {
        setError(response.message ?? 'Failed to send email');
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to send email');
    } finally {
      setIsSending(false);
    }
  };

  const handleDiscard = async () => {
    setIsDiscarding(true);
    setError(null);

    try {
      const response = await authenticatedFetch<{ status: string; message?: string }>(
        API_ENDPOINTS.OUTREACH.DELETE_DRAFT(draft.id),
        { method: 'DELETE' }
      );

      if (response.status === 'success') {
        onSent(); // Refresh the list
      } else {
        setError(response.message ?? 'Failed to discard draft');
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to discard draft');
    } finally {
      setIsDiscarding(false);
    }
  };

  const [isSaving, setIsSaving] = useState(false);

  const handleSaveEdits = async () => {
    setIsSaving(true);
    setError(null);

    try {
      const response = await authenticatedFetch<{ status: string; message?: string }>(
        API_ENDPOINTS.OUTREACH.UPDATE_DRAFT(draft.id),
        {
          method: 'PATCH',
          body: {
            subject: editedSubject,
            body: editedBody,
          },
        }
      );

      if (response.status === 'success') {
        setIsEditing(false);
        // Update the draft object so we compare against the new saved values
        draft.subject = editedSubject;
        draft.body = editedBody;
      } else {
        setError(response.message ?? 'Failed to save draft');
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to save draft');
    } finally {
      setIsSaving(false);
    }
  };

  const resetEdits = () => {
    setEditedSubject(draft.subject);
    setEditedBody(draft.body);
    setIsEditing(false);
  };

  return (
    <div className="rounded-lg border border-border bg-surface overflow-hidden">
      {/* Collapsed header - always visible */}
      <button
        onClick={() => setIsExpanded(!isExpanded)}
        className="w-full p-4 text-left hover:bg-elevated/50 transition-colors"
      >
        <div className="flex items-start gap-3">
          {/* Contact avatar */}
          <div className="flex-shrink-0 w-10 h-10 rounded-full bg-elevated flex items-center justify-center">
            <User className="w-5 h-5 text-secondary" />
          </div>

          <div className="flex-1 min-w-0">
            {/* Contact info */}
            <div className="flex items-center gap-2">
              <span className="text-sm font-medium text-primary">
                {draft.contact.first_name} {draft.contact.last_name}
              </span>
              {draft.contact.title && (
                <>
                  <span className="text-xs text-muted">·</span>
                  <span className="text-xs text-secondary">{draft.contact.title}</span>
                </>
              )}
            </div>

            {/* Subject preview */}
            <p className="text-sm text-secondary mt-1 truncate">{draft.subject}</p>

            {/* Sequence info */}
            <div className="flex items-center gap-2 mt-1">
              <span className="text-xs text-muted">
                Step {draft.sequence.step}/{draft.sequence.total_steps}
              </span>
              <span className="text-xs text-muted">·</span>
              <span className="text-xs text-muted">{draft.sequence.name}</span>
            </div>
          </div>

          <div className="flex items-center gap-2 shrink-0">
            <span className="text-xs text-accent font-medium">Review</span>
            {isExpanded ? (
              <ChevronUp className="h-4 w-4 text-muted" />
            ) : (
              <ChevronDown className="h-4 w-4 text-muted" />
            )}
          </div>
        </div>
      </button>

      {/* Expanded content */}
      {isExpanded && (
        <div className="border-t border-border p-4 bg-background/50">
          {/* Email content */}
          <div className="space-y-4">
            {/* To field */}
            <div className="flex items-center gap-2 text-sm">
              <span className="text-muted w-12">To:</span>
              <span className="text-primary">{draft.contact.email}</span>
            </div>

            {/* Subject field */}
            <div className="flex items-start gap-2 text-sm">
              <span className="text-muted w-12 pt-2">Subject:</span>
              {isEditing ? (
                <input
                  type="text"
                  value={editedSubject}
                  onChange={(e) => setEditedSubject(e.target.value)}
                  className="flex-1 px-3 py-2 rounded-md border border-border bg-surface text-primary text-sm focus:outline-none focus:border-accent focus:ring-0"
                />
              ) : (
                <span className="text-primary flex-1 pt-2">{editedSubject}</span>
              )}
            </div>

            {/* Body field */}
            <div className="flex items-start gap-2 text-sm">
              <span className="text-muted w-12 pt-2">Body:</span>
              {isEditing ? (
                <textarea
                  value={editedBody}
                  onChange={(e) => setEditedBody(e.target.value)}
                  rows={8}
                  className="flex-1 px-3 py-2 rounded-md border border-border bg-surface text-primary text-sm focus:outline-none focus:border-accent focus:ring-0 resize-none"
                />
              ) : (
                <div className="flex-1 pt-2 text-primary whitespace-pre-wrap">{editedBody}</div>
              )}
            </div>
          </div>

          {/* Error message */}
          {error && (
            <div className="mt-4 p-3 rounded-md bg-error/10 border border-error/20">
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
                <p className="text-sm text-error">{error}</p>
              )}
            </div>
          )}

          {/* Actions */}
          <div className="flex items-center justify-between mt-6 pt-4 border-t border-border">
            <div className="flex items-center gap-2">
              {isEditing ? (
                <>
                  <button
                    onClick={resetEdits}
                    disabled={isSaving}
                    className="px-3 py-1.5 text-sm text-secondary hover:text-primary transition-colors disabled:opacity-50"
                  >
                    Cancel
                  </button>
                  <button
                    onClick={handleSaveEdits}
                    disabled={isSaving}
                    className="flex items-center gap-1.5 px-3 py-1.5 text-sm text-accent hover:text-accent-hover transition-colors disabled:opacity-50"
                  >
                    {isSaving && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
                    Save
                  </button>
                </>
              ) : (
                <button
                  onClick={() => setIsEditing(true)}
                  className="flex items-center gap-1.5 px-3 py-1.5 text-sm text-secondary hover:text-primary transition-colors"
                >
                  <Pencil className="h-3.5 w-3.5" />
                  Edit
                </button>
              )}
            </div>

            <div className="flex items-center gap-2">
              <button
                onClick={handleDiscard}
                disabled={isDiscarding || isSending}
                className="flex items-center gap-1.5 px-3 py-1.5 text-sm text-error hover:bg-error/10 rounded-md transition-colors disabled:opacity-50"
              >
                {isDiscarding ? (
                  <Loader2 className="h-3.5 w-3.5 animate-spin" />
                ) : (
                  <X className="h-3.5 w-3.5" />
                )}
                Discard
              </button>
              <button
                onClick={handleApprove}
                disabled={isSending || isDiscarding}
                className="flex items-center gap-1.5 px-4 py-1.5 text-sm font-medium text-white bg-accent hover:bg-accent-hover rounded-md transition-colors disabled:opacity-50"
              >
                {isSending ? (
                  <Loader2 className="h-3.5 w-3.5 animate-spin" />
                ) : (
                  <Send className="h-3.5 w-3.5" />
                )}
                Send
              </button>
            </div>
          </div>

          {/* Link to full contact page */}
          <div className="mt-3 text-center">
            <Link
              to={`/contacts/${draft.contact_id}`}
              className="text-xs text-muted hover:text-secondary transition-colors"
            >
              View full contact profile
            </Link>
          </div>
        </div>
      )}
    </div>
  );
}

interface ReplyCardProps {
  reply: PendingReply;
}

function ReplyCard({ reply, onReplySent }: ReplyCardProps & { onReplySent?: () => void }) {
  const [isExpanded, setIsExpanded] = useState(false);
  const [messages, setMessages] = useState<ConversationMessage[]>([]);
  const [isLoadingMessages, setIsLoadingMessages] = useState(false);
  const [messagesError, setMessagesError] = useState<string | null>(null);
  const authenticatedFetch = useAuthenticatedFetch();

  // Compose state
  const [isComposing, setIsComposing] = useState(false);
  const [replyBody, setReplyBody] = useState('');
  const [isSending, setIsSending] = useState(false);
  const [sendError, setSendError] = useState<string | null>(null);

  const formatDate = (dateStr: string) => {
    const date = new Date(dateStr);
    const now = new Date();
    const diffMs = now.getTime() - date.getTime();
    const diffDays = Math.floor(diffMs / (1000 * 60 * 60 * 24));

    if (diffDays === 0) return 'Today';
    if (diffDays === 1) return 'Yesterday';
    if (diffDays < 7) return `${diffDays} days ago`;
    return date.toLocaleDateString();
  };

  const formatMessageDate = (dateStr: string | null) => {
    if (!dateStr) return '';
    const date = new Date(dateStr);
    return date.toLocaleString(undefined, {
      month: 'short',
      day: 'numeric',
      hour: 'numeric',
      minute: '2-digit',
    });
  };

  const handleExpand = async () => {
    const willExpand = !isExpanded;
    setIsExpanded(willExpand);

    // Fetch messages when expanding for the first time
    if (willExpand && messages.length === 0 && !isLoadingMessages) {
      setIsLoadingMessages(true);
      setMessagesError(null);

      try {
        const response = await authenticatedFetch<{ status: string; data: ConversationMessage[] }>(
          `${API_ENDPOINTS.OUTREACH.CONVERSATIONS}?contact_id=${reply.contact_id}`
        );

        if (response.status === 'success') {
          // Sort messages by date, oldest first
          const sorted = [...response.data].sort(
            (a, b) => new Date(a.sent_at || a.created_at).getTime() - new Date(b.sent_at || b.created_at).getTime()
          );
          setMessages(sorted);
        }
      } catch (err) {
        setMessagesError(err instanceof Error ? err.message : 'Failed to load messages');
      } finally {
        setIsLoadingMessages(false);
      }
    }
  };

  const fetchMessages = async () => {
    setIsLoadingMessages(true);
    try {
      const response = await authenticatedFetch<{ status: string; data: ConversationMessage[] }>(
        `${API_ENDPOINTS.OUTREACH.CONVERSATIONS}?contact_id=${reply.contact_id}`
      );
      if (response.status === 'success') {
        const sorted = [...response.data].sort(
          (a, b) => new Date(a.sent_at || a.created_at).getTime() - new Date(b.sent_at || b.created_at).getTime()
        );
        setMessages(sorted);
      }
    } finally {
      setIsLoadingMessages(false);
    }
  };

  const handleSendReply = async () => {
    if (!replyBody.trim()) return;

    setIsSending(true);
    setSendError(null);

    // Get the thread ID from the most recent message (if available)
    const threadId = messages.find(m => m.gmail_thread_id)?.gmail_thread_id ||
                     (reply.gmail_thread_ids && reply.gmail_thread_ids[0]);

    // Get subject from the last message in thread (for Re: prefix)
    const lastMessage = messages[messages.length - 1];
    const lastSubject = lastMessage?.subject ?? null;
    const subject = lastSubject && lastSubject.startsWith('Re:') ? lastSubject : `Re: ${lastSubject || 'Your message'}`;

    try {
      const response = await authenticatedFetch<{ status: string; message?: string }>(
        API_ENDPOINTS.TRACKING_CONTACTS.SEND_EMAIL(reply.contact_id),
        {
          method: 'POST',
          body: {
            subject,
            body: replyBody,
            attach_resume: false,
            gmail_thread_id: threadId || undefined,
          },
        }
      );

      if (response.status === 'success') {
        // Reset compose state
        setReplyBody('');
        setIsComposing(false);
        // Refresh messages to show the new one
        await fetchMessages();
        // Notify parent that reply was sent (removes from pending list)
        onReplySent?.();
      } else {
        setSendError(response.message ?? 'Failed to send reply');
      }
    } catch (err) {
      const errorMessage = err instanceof Error ? err.message : 'Failed to send reply';
      setSendError(errorMessage);
    } finally {
      setIsSending(false);
    }
  };

  return (
    <div className="rounded-lg border border-border bg-surface overflow-hidden">
      {/* Collapsed header - always visible */}
      <button
        onClick={handleExpand}
        className="w-full p-4 text-left hover:bg-elevated/50 transition-colors"
      >
        <div className="flex items-start gap-3">
          {/* Contact avatar */}
          <div className="flex-shrink-0 w-10 h-10 rounded-full bg-elevated flex items-center justify-center">
            <User className="w-5 h-5 text-secondary" />
          </div>

          <div className="flex-1 min-w-0">
            {/* Contact info */}
            <div className="flex items-center gap-2">
              <span className="text-sm font-medium text-primary">
                {reply.first_name} {reply.last_name}
              </span>
              {reply.title && (
                <>
                  <span className="text-xs text-muted">·</span>
                  <span className="text-xs text-secondary truncate">{reply.title}</span>
                </>
              )}
            </div>

            {/* Company */}
            <p className="text-sm text-secondary mt-0.5">{reply.company_name}</p>

            {/* Response indicator */}
            <div className="flex items-center gap-2 mt-1">
              <span className="text-xs text-green-500 font-medium">Replied</span>
              <span className="text-xs text-muted">·</span>
              <span className="text-xs text-muted">{formatDate(reply.last_response_at)}</span>
            </div>
          </div>

          <div className="flex items-center gap-2 shrink-0">
            <span className="text-xs text-accent font-medium">View thread</span>
            {isExpanded ? (
              <ChevronUp className="h-4 w-4 text-muted" />
            ) : (
              <ChevronDown className="h-4 w-4 text-muted" />
            )}
          </div>
        </div>
      </button>

      {/* Expanded content - conversation thread */}
      {isExpanded && (
        <div className="border-t border-border p-4 bg-background/50">
          {isLoadingMessages ? (
            <div className="flex items-center justify-center py-8">
              <Loader2 className="h-5 w-5 animate-spin text-muted" />
            </div>
          ) : messagesError ? (
            <div className="text-center py-8">
              <p className="text-sm text-error">{messagesError}</p>
            </div>
          ) : messages.length === 0 ? (
            <div className="text-center py-8">
              <p className="text-sm text-muted">No messages found</p>
            </div>
          ) : (
            <div className="space-y-4">
              {/* Message thread */}
              {messages.map((msg) => (
                <div
                  key={msg.id}
                  className={cn(
                    'rounded-lg p-3',
                    msg.direction === 'outbound'
                      ? 'bg-accent/10 ml-8'
                      : 'bg-elevated mr-8'
                  )}
                >
                  {/* Message header */}
                  <div className="flex items-center gap-2 mb-2">
                    {msg.direction === 'outbound' ? (
                      <ArrowUpRight className="h-3.5 w-3.5 text-accent" />
                    ) : (
                      <ArrowDownLeft className="h-3.5 w-3.5 text-green-500" />
                    )}
                    <span className="text-xs font-medium text-secondary">
                      {msg.direction === 'outbound' ? 'You' : reply.first_name}
                    </span>
                    <span className="text-xs text-muted">
                      {formatMessageDate(msg.sent_at || msg.created_at)}
                    </span>
                  </div>

                  {/* Subject (if present) */}
                  {msg.subject && (
                    <p className="text-sm font-medium text-primary mb-1">{msg.subject}</p>
                  )}

                  {/* Body */}
                  <p className="text-sm text-primary whitespace-pre-wrap">{msg.body}</p>
                </div>
              ))}
            </div>
          )}

          {/* Compose form */}
          {isComposing ? (
            <div className="mt-6 pt-4 border-t border-border">
              <div className="space-y-3">
                <div>
                  <label className="block text-xs text-muted mb-1">
                    To: {reply.first_name} {reply.last_name} ({reply.email})
                  </label>
                  <textarea
                    value={replyBody}
                    onChange={(e) => setReplyBody(e.target.value)}
                    placeholder="Write your reply..."
                    rows={5}
                    className="w-full px-3 py-2 rounded-md border border-border bg-surface text-primary text-sm focus:outline-none focus:border-accent focus:ring-0 resize-none"
                    autoFocus
                  />
                </div>

                {/* Send error */}
                {sendError && (
                  <div className="p-3 rounded-md bg-error/10 border border-error/20">
                    {isGmailAuthError(sendError) ? (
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
                      <p className="text-sm text-error">{sendError}</p>
                    )}
                  </div>
                )}

                {/* Compose actions */}
                <div className="flex items-center justify-end gap-2">
                  <button
                    onClick={() => {
                      setIsComposing(false);
                      setReplyBody('');
                      setSendError(null);
                    }}
                    disabled={isSending}
                    className="px-3 py-1.5 text-sm text-secondary hover:text-primary transition-colors disabled:opacity-50"
                  >
                    Cancel
                  </button>
                  <button
                    onClick={handleSendReply}
                    disabled={isSending || !replyBody.trim()}
                    className="flex items-center gap-1.5 px-4 py-1.5 text-sm font-medium text-white bg-accent hover:bg-accent-hover rounded-md transition-colors disabled:opacity-50"
                  >
                    {isSending ? (
                      <Loader2 className="h-3.5 w-3.5 animate-spin" />
                    ) : (
                      <Send className="h-3.5 w-3.5" />
                    )}
                    Send Reply
                  </button>
                </div>
              </div>
            </div>
          ) : (
            /* Actions when not composing */
            <div className="flex items-center justify-between mt-6 pt-4 border-t border-border">
              <Link
                to={`/contacts/${reply.contact_id}`}
                className="text-xs text-muted hover:text-secondary transition-colors"
              >
                View full contact profile
              </Link>

              <button
                onClick={() => setIsComposing(true)}
                className="flex items-center gap-1.5 px-4 py-1.5 text-sm font-medium text-white bg-accent hover:bg-accent-hover rounded-md transition-colors"
              >
                <Send className="h-3.5 w-3.5" />
                Reply
              </button>
            </div>
          )}
        </div>
      )}
    </div>
  );
}

function EmptyState({ tab }: { tab: Tab }) {
  const config = {
    drafts: {
      icon: FileText,
      title: 'No pending drafts',
      description: 'When contacts in your sequences have drafts ready, they\'ll appear here for review.',
    },
    replies: {
      icon: MessageSquare,
      title: 'No replies to review',
      description: 'When contacts reply to your outreach, they\'ll appear here.',
    },
  };

  const { icon: Icon, title, description } = config[tab];

  return (
    <div className="flex flex-col items-center justify-center py-16 text-center">
      <div className="w-12 h-12 rounded-full bg-surface flex items-center justify-center mb-4">
        <Icon className="h-6 w-6 text-muted" />
      </div>
      <p className="text-primary font-medium">{title}</p>
      <p className="text-sm text-secondary mt-1 max-w-sm">{description}</p>
    </div>
  );
}

export function OutreachPage() {
  const [activeTab, setActiveTab] = useState<Tab>('drafts');
  const { drafts, isLoading, error, refetch } = usePendingDrafts();
  const { isConnected: isGmailConnected, isLoading: isGmailLoading } = useGmailStatus();
  const authenticatedFetch = useAuthenticatedFetch();

  // Replies state
  const [replies, setReplies] = useState<PendingReply[]>([]);
  const [isLoadingReplies, setIsLoadingReplies] = useState(false);
  const [repliesError, setRepliesError] = useState<string | null>(null);
  const [repliesFetched, setRepliesFetched] = useState(false);

  // Fetch replies
  const fetchReplies = async (force = false) => {
    if (repliesFetched && !force) return;

    setIsLoadingReplies(true);
    setRepliesError(null);

    try {
      const response = await authenticatedFetch<{ status: string; data: PendingReply[] }>(
        API_ENDPOINTS.TRACKING_CONTACTS.PENDING_REPLIES
      );

      if (response.status === 'success') {
        setReplies(response.data);
        setRepliesFetched(true);
      }
    } catch (err) {
      setRepliesError(err instanceof Error ? err.message : 'Failed to load replies');
    } finally {
      setIsLoadingReplies(false);
    }
  };

  // Refetch replies after sending a reply
  const refetchReplies = () => fetchReplies(true);

  const handleTabChange = (tab: Tab) => {
    setActiveTab(tab);
    if (tab === 'replies' && !repliesFetched) {
      fetchReplies();
    }
  };

  // Group drafts by company
  const draftsByCompany = drafts.reduce((acc, draft) => {
    const companyName = draft.contact.company_name || 'Unknown Company';
    if (!acc[companyName]) {
      acc[companyName] = [];
    }
    acc[companyName].push(draft);
    return acc;
  }, {} as Record<string, typeof drafts>);

  // Group replies by company
  const repliesByCompany = replies.reduce((acc, reply) => {
    const companyName = reply.company_name || 'Unknown Company';
    if (!acc[companyName]) {
      acc[companyName] = [];
    }
    acc[companyName].push(reply);
    return acc;
  }, {} as Record<string, PendingReply[]>);

  return (
    <div className="max-w-4xl mx-auto px-6 py-6">
      {/* Header */}
      <div className="mb-6">
        <h1 className="text-2xl font-semibold text-primary">Outreach</h1>
        <p className="text-sm text-secondary mt-1">Review and send pending emails</p>
      </div>

      {/* Gmail disconnected warning */}
      {!isGmailLoading && !isGmailConnected && (
        <div className="mb-6 p-4 rounded-lg border border-warning/30 bg-warning/10">
          <div className="flex items-start gap-3">
            <Mail className="h-5 w-5 text-warning shrink-0 mt-0.5" />
            <div>
              <p className="text-sm font-medium text-warning">Gmail not connected</p>
              <p className="text-sm text-warning/80 mt-1">
                Connect your Gmail account to send outreach emails.
              </p>
              <Link
                to="/settings"
                className="inline-flex items-center gap-1.5 mt-2 text-sm font-medium text-accent hover:text-accent-hover transition-colors"
              >
                Connect Gmail in Settings
              </Link>
            </div>
          </div>
        </div>
      )}

      {/* Tabs */}
      <div className="flex gap-1 p-1 rounded-lg bg-surface border border-border mb-6 w-fit">
        <button
          onClick={() => handleTabChange('drafts')}
          className={cn(
            'flex items-center gap-2 px-4 py-2 rounded-md text-sm font-medium transition-colors',
            activeTab === 'drafts'
              ? 'bg-accent text-white'
              : 'text-secondary hover:text-primary hover:bg-elevated'
          )}
        >
          <FileText className="h-4 w-4" />
          Drafts
          {drafts.length > 0 && (
            <span className={cn(
              'px-1.5 py-0.5 rounded text-xs',
              activeTab === 'drafts' ? 'bg-white/20' : 'bg-accent/10 text-accent'
            )}>
              {drafts.length}
            </span>
          )}
        </button>
        <button
          onClick={() => handleTabChange('replies')}
          className={cn(
            'flex items-center gap-2 px-4 py-2 rounded-md text-sm font-medium transition-colors',
            activeTab === 'replies'
              ? 'bg-accent text-white'
              : 'text-secondary hover:text-primary hover:bg-elevated'
          )}
        >
          <MessageSquare className="h-4 w-4" />
          Replies
          {replies.length > 0 && (
            <span className={cn(
              'px-1.5 py-0.5 rounded text-xs',
              activeTab === 'replies' ? 'bg-white/20' : 'bg-green-500/10 text-green-500'
            )}>
              {replies.length}
            </span>
          )}
        </button>
      </div>

      {/* Content */}
      {activeTab === 'drafts' ? (
        isLoading ? (
          <div className="flex items-center justify-center py-16">
            <Loader2 className="h-6 w-6 animate-spin text-muted" />
          </div>
        ) : error ? (
          <div className="flex flex-col items-center justify-center py-16 text-center">
            <AlertCircle className="h-8 w-8 text-error mb-2" />
            <p className="text-sm text-secondary">{error}</p>
          </div>
        ) : drafts.length === 0 ? (
          <EmptyState tab="drafts" />
        ) : (
          <div className="space-y-6">
            {Object.entries(draftsByCompany).map(([companyName, companyDrafts]) => (
              <div key={companyName}>
                <h2 className="text-sm font-medium text-secondary mb-3 flex items-center gap-2">
                  <Building2 className="h-4 w-4" />
                  {companyName}
                  <span className="text-muted">({companyDrafts.length})</span>
                </h2>
                <div className="space-y-3">
                  {companyDrafts.map((draft) => (
                    <DraftCard key={draft.id} draft={draft} onSent={refetch} />
                  ))}
                </div>
              </div>
            ))}
          </div>
        )
      ) : (
        // Replies tab
        isLoadingReplies ? (
          <div className="flex items-center justify-center py-16">
            <Loader2 className="h-6 w-6 animate-spin text-muted" />
          </div>
        ) : repliesError ? (
          <div className="flex flex-col items-center justify-center py-16 text-center">
            <AlertCircle className="h-8 w-8 text-error mb-2" />
            <p className="text-sm text-secondary">{repliesError}</p>
          </div>
        ) : replies.length === 0 ? (
          <EmptyState tab="replies" />
        ) : (
          <div className="space-y-6">
            {Object.entries(repliesByCompany).map(([companyName, companyReplies]) => (
              <div key={companyName}>
                <h2 className="text-sm font-medium text-secondary mb-3 flex items-center gap-2">
                  <Building2 className="h-4 w-4" />
                  {companyName}
                  <span className="text-muted">({companyReplies.length})</span>
                </h2>
                <div className="space-y-3">
                  {companyReplies.map((reply) => (
                    <ReplyCard key={reply.contact_id} reply={reply} onReplySent={refetchReplies} />
                  ))}
                </div>
              </div>
            ))}
          </div>
        )
      )}
    </div>
  );
}
