/**
 * SessionSidebar — Collapsible sidebar showing conversation history.
 *
 * Replaces the old TabBar + full-page EmptyState session list.
 * Sessions are grouped by date (Today, Yesterday, This week, Older)
 * and show a preview snippet from the last assistant message.
 */

import { useState, useRef, useEffect, useCallback } from 'react';
import { PanelLeftClose, PanelLeftOpen, Plus, Loader2, Trash2, Pencil } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { ModelToggle } from './chat/ModelToggle';
import { useAgentSession } from '@/contexts/AgentSessionContext';
import { cn } from '@/lib/utils';
import type { ChatSession } from '@/types';

interface SessionSidebarProps {
  collapsed: boolean;
  onToggle: () => void;
}

export function SessionSidebar({ collapsed, onToggle }: SessionSidebarProps) {
  const {
    recentSessions,
    tabs,
    activeTabId,
    openTab,
    loadSession,
    createSession,
  } = useAgentSession();

  const handleOpenSession = async (session: ChatSession) => {
    openTab(session.id, session.title ?? 'Chat');
    await loadSession(session.id);
  };

  const [showModelPicker, setShowModelPicker] = useState(false);
  const [pendingModel, setPendingModel] = useState('claude-sonnet-4-6');
  const pickerRef = useRef<HTMLDivElement>(null);

  const handleNewClick = () => {
    setShowModelPicker(true);
    setPendingModel('claude-sonnet-4-6');
  };

  const handleCreateWithModel = async () => {
    setShowModelPicker(false);
    await createSession(pendingModel);
  };

  // Close picker on click outside
  useEffect(() => {
    if (!showModelPicker) return;
    const handlePointerDown = (e: PointerEvent) => {
      if (pickerRef.current && !pickerRef.current.contains(e.target as Node)) {
        setShowModelPicker(false);
      }
    };
    document.addEventListener('pointerdown', handlePointerDown);
    return () => document.removeEventListener('pointerdown', handlePointerDown);
  }, [showModelPicker]);

  // Build a set of running session IDs for status indicators
  const runningIds = new Set(tabs.filter((t) => t.isRunning).map((t) => t.id));

  const groups = groupByDate(recentSessions);

  if (collapsed) {
    return (
      <div className="flex shrink-0 flex-col items-center gap-2 border-r border-border bg-surface py-3 px-1.5">
        <Button
          type="button"
          variant="ghost"
          size="sm"
          onClick={onToggle}
          className="h-8 w-8 p-0 text-muted-foreground"
          title="Show conversations"
        >
          <PanelLeftOpen className="h-4 w-4" />
        </Button>
        <Button
          type="button"
          variant="ghost"
          size="sm"
          onClick={handleNewClick}
          className="h-8 w-8 p-0 text-muted-foreground"
          title="New chat"
        >
          <Plus className="h-4 w-4" />
        </Button>
      </div>
    );
  }

  return (
    <div className="flex w-[260px] shrink-0 flex-col border-r border-border bg-surface">
      {/* Header */}
      <div className="flex items-center justify-between border-b border-border px-3 py-2.5">
        <div className="flex items-center gap-2">
          <Button
            type="button"
            variant="ghost"
            size="sm"
            onClick={onToggle}
            className="h-7 w-7 p-0 text-muted-foreground"
            title="Collapse sidebar"
          >
            <PanelLeftClose className="h-4 w-4" />
          </Button>
          <span className="text-sm font-semibold text-foreground">Conversations</span>
        </div>
        <Button
          type="button"
          variant="ghost"
          size="sm"
          onClick={handleNewClick}
          className="h-7 gap-1 px-2 text-xs text-accent"
        >
          <Plus className="h-3.5 w-3.5" />
          New
        </Button>
      </div>

      {/* Model picker — shown after clicking New */}
      {showModelPicker && (
        <div
          ref={pickerRef}
          className="flex items-center justify-between gap-2 border-b border-border px-3 py-2.5"
        >
          <ModelToggle value={pendingModel} onChange={setPendingModel} />
          <Button
            type="button"
            size="sm"
            onClick={handleCreateWithModel}
            className="h-7 px-3 text-xs"
          >
            Start
          </Button>
        </div>
      )}

      {/* Session list */}
      <div className="flex-1 overflow-y-auto py-1">
        {recentSessions.length === 0 ? (
          <div className="px-4 py-8 text-center text-xs text-muted-foreground">
            No conversations yet
          </div>
        ) : (
          groups.map((group) => (
            <div key={group.label}>
              <div className="px-3 pb-1 pt-3 text-[10px] font-semibold uppercase tracking-wider text-muted-foreground/60">
                {group.label}
              </div>
              {group.sessions.map((session) => (
                <SessionItem
                  key={session.id}
                  session={session}
                  isActive={session.id === activeTabId}
                  isRunning={runningIds.has(session.id)}
                  onClick={() => handleOpenSession(session)}
                />
              ))}
            </div>
          ))
        )}
      </div>
    </div>
  );
}

// =============================================================================
// Session item
// =============================================================================

function SessionItem({
  session,
  isActive,
  isRunning,
  onClick,
}: {
  session: ChatSession;
  isActive: boolean;
  isRunning: boolean;
  onClick: () => void;
}) {
  const { deleteSession, updateSession } = useAgentSession();
  const [showDelete, setShowDelete] = useState(false);
  const [editing, setEditing] = useState(false);
  const [editValue, setEditValue] = useState('');
  const inputRef = useRef<HTMLInputElement>(null);

  const handleDelete = async (e: React.MouseEvent) => {
    e.stopPropagation();
    await deleteSession(session.id);
  };

  const startEdit = useCallback((e: React.MouseEvent) => {
    e.stopPropagation();
    setEditValue(session.title ?? '');
    setEditing(true);
  }, [session.title]);

  useEffect(() => {
    if (editing) inputRef.current?.select();
  }, [editing]);

  const commitEdit = useCallback(async () => {
    setEditing(false);
    const trimmed = editValue.trim();
    if (trimmed === (session.title ?? '')) return;
    await updateSession(session.id, { title: trimmed || null as unknown as string });
  }, [editValue, session.id, session.title, updateSession]);

  const handleInputKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter') { e.preventDefault(); void commitEdit(); }
    if (e.key === 'Escape') { e.stopPropagation(); setEditing(false); }
  };

  return (
    <div
      role="button"
      tabIndex={0}
      onClick={editing ? undefined : onClick}
      onKeyDown={(e) => { if (!editing && e.key === 'Enter') onClick(); }}
      onMouseEnter={() => setShowDelete(true)}
      onMouseLeave={() => setShowDelete(false)}
      className={cn(
        'group flex w-full flex-col gap-0.5 rounded-md px-3 py-2 mx-1 text-left transition-colors cursor-pointer',
        isActive
          ? 'bg-accent/10 text-foreground'
          : 'text-foreground/80 hover:bg-elevated'
      )}
      style={{ width: 'calc(100% - 8px)' }}
    >
      <div className="flex items-center gap-1.5 min-w-0">
        {isRunning && (
          <Loader2 className="h-3 w-3 shrink-0 animate-spin text-accent" />
        )}
        {editing ? (
          <input
            ref={inputRef}
            value={editValue}
            onChange={(e) => setEditValue(e.target.value)}
            onBlur={() => void commitEdit()}
            onKeyDown={handleInputKeyDown}
            onClick={(e) => e.stopPropagation()}
            className="flex-1 min-w-0 bg-transparent text-[13px] font-medium outline-none border-b border-accent"
            placeholder="Chat name"
          />
        ) : (
          <span className="flex-1 truncate text-[13px] font-medium">
            {session.title ?? 'Untitled'}
          </span>
        )}
        {!editing && showDelete && !isRunning && (
          <>
            <button
              type="button"
              onClick={startEdit}
              className="shrink-0 rounded p-0.5 text-muted-foreground/50 hover:text-foreground transition-colors"
              title="Rename"
            >
              <Pencil className="h-3 w-3" />
            </button>
            <button
              type="button"
              onClick={handleDelete}
              className="shrink-0 rounded p-0.5 text-muted-foreground/50 hover:text-destructive transition-colors"
              title="Delete conversation"
            >
              <Trash2 className="h-3 w-3" />
            </button>
          </>
        )}
        {!editing && !showDelete && (
          <span className="shrink-0 text-[11px] text-muted-foreground/50">
            {formatRelativeTime(session.updated_at)}
          </span>
        )}
      </div>
      {session.last_message_preview && (
        <p className="truncate text-[11px] text-muted-foreground/60 pl-[18px]">
          {session.last_message_preview}
        </p>
      )}
    </div>
  );
}

// =============================================================================
// Helpers
// =============================================================================

interface SessionGroup {
  label: string;
  sessions: ChatSession[];
}

function groupByDate(sessions: ChatSession[]): SessionGroup[] {
  const now = new Date();
  const todayStart = new Date(now.getFullYear(), now.getMonth(), now.getDate());
  const yesterdayStart = new Date(todayStart.getTime() - 86400000);
  const weekStart = new Date(todayStart.getTime() - 6 * 86400000);

  const buckets = new Map<string, ChatSession[]>([
    ['Today', []],
    ['Yesterday', []],
    ['This week', []],
    ['Older', []],
  ]);

  for (const session of sessions) {
    const d = new Date(session.updated_at);
    if (d >= todayStart) {
      buckets.get('Today')!.push(session);
    } else if (d >= yesterdayStart) {
      buckets.get('Yesterday')!.push(session);
    } else if (d >= weekStart) {
      buckets.get('This week')!.push(session);
    } else {
      buckets.get('Older')!.push(session);
    }
  }

  const result: SessionGroup[] = [];
  for (const [label, items] of buckets) {
    if (items.length > 0) {
      result.push({ label, sessions: items });
    }
  }
  return result;
}

function formatRelativeTime(isoString: string): string {
  const diff = Date.now() - new Date(isoString).getTime();
  const minutes = Math.floor(diff / 60000);
  if (minutes < 1) return 'now';
  if (minutes < 60) return `${minutes}m`;
  const hours = Math.floor(minutes / 60);
  if (hours < 24) return `${hours}h`;
  const days = Math.floor(hours / 24);
  return `${days}d`;
}
