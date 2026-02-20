/**
 * Today's Checklist section for the dashboard.
 *
 * Displays aggregated actionable items with:
 * - Collapsible/expandable section
 * - Shows top 5 items by default
 * - Progress indicator
 * - Local storage for checked state (daily reset)
 * - Loading skeleton
 * - Empty state
 */

<<<<<<< HEAD
import { useState, useEffect } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { Clock, CheckCircle2, Loader2, ChevronDown, ChevronUp } from 'lucide-react';
import { useChecklist } from '@/hooks/useChecklist';
import { useTrackJob, useTrackContact } from '@/hooks';
import { useToast } from '@/contexts/ToastContext';
import { ChecklistItem } from './ChecklistItem';
import type { ChecklistItem as ChecklistItemType } from '@/hooks/useChecklist';
=======
import { useState, useEffect, useCallback } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { Clock, CheckCircle2, Loader2, ChevronDown, ChevronUp } from 'lucide-react';
import { useChecklist } from '@/hooks/useChecklist';
import { useTrackJob, useTrackContact } from '@/hooks';
import { useToast } from '@/contexts/ToastContext';
import { ChecklistItem } from './ChecklistItem';
import type { ChecklistItem as ChecklistItemType, ChecklistItemType as ItemType } from '@/hooks/useChecklist';
>>>>>>> f2a7f1cbf94a1313096bb4ed369d4d6130cfee3f

// =============================================================================
// Constants
// =============================================================================

const MAX_VISIBLE_ITEMS = 5;

// =============================================================================
// Utils
// =============================================================================

function getTodayKey(): string {
  return `melting_checklist_${new Date().toISOString().split('T')[0]}`;
}

function getStoredChecked(): string[] {
  try {
    const stored = localStorage.getItem(getTodayKey());
    return stored ? JSON.parse(stored) : [];
  } catch {
    return [];
  }
}

function setStoredChecked(checked: string[]): void {
  localStorage.setItem(getTodayKey(), JSON.stringify(checked));
}

function getStoredExpanded(): boolean {
  try {
    const stored = localStorage.getItem('melting_checklist_expanded');
    return stored ? JSON.parse(stored) : true;
  } catch {
    return true;
  }
}

function setStoredExpanded(expanded: boolean): void {
  localStorage.setItem('melting_checklist_expanded', JSON.stringify(expanded));
}

// =============================================================================
// Props
// =============================================================================

interface TodaysChecklistProps {
  onItemClick: (item: ChecklistItemType) => void;
}

// =============================================================================
// Component
// =============================================================================

export function TodaysChecklist({ onItemClick }: TodaysChecklistProps) {
  const { items, isLoading, refetch } = useChecklist();
  const [checked, setChecked] = useState<string[]>(getStoredChecked);
  const [isExpanded, setIsExpanded] = useState(getStoredExpanded);
  const [showAll, setShowAll] = useState(false);

<<<<<<< HEAD
=======
  const { untrackJob } = useTrackJob();
  const { untrackContact } = useTrackContact();
  const { toast } = useToast();

  const handleRemove = useCallback(async (item: ChecklistItemType) => {
    const type = item.type as ItemType;

    if (type === 'apply' || type === 'review' || type === 'interview') {
      const jobId = item.metadata.job_id as string;
      const success = await untrackJob(jobId);
      if (success) await refetch();
      else toast({ title: 'Failed to untrack job', variant: 'error' });
    } else if (type === 'respond' || type === 'email') {
      const contactId = item.metadata.contact_id as string;
      const success = await untrackContact(contactId);
      if (success) await refetch();
      else toast({ title: 'Failed to untrack contact', variant: 'error' });
    }
  }, [untrackJob, untrackContact, refetch, toast]);

>>>>>>> f2a7f1cbf94a1313096bb4ed369d4d6130cfee3f
  // Sync checked state to localStorage
  useEffect(() => {
    setStoredChecked(checked);
  }, [checked]);

  // Sync expanded state to localStorage
  useEffect(() => {
    setStoredExpanded(isExpanded);
  }, [isExpanded]);

  // Expose refetch for parent components
  useEffect(() => {
    (window as unknown as { refetchChecklist?: () => Promise<void> }).refetchChecklist = refetch;
    return () => {
      delete (window as unknown as { refetchChecklist?: () => Promise<void> }).refetchChecklist;
    };
  }, [refetch]);

  const handleToggle = (itemId: string) => {
    setChecked((prev) =>
      prev.includes(itemId)
        ? prev.filter((id) => id !== itemId)
        : [...prev, itemId]
    );
  };

  const toggleExpanded = () => {
    setIsExpanded((prev) => !prev);
  };

  const checkedCount = items.filter((item) => checked.includes(item.id)).length;
  const totalCount = items.length;
  const hasMoreItems = totalCount > MAX_VISIBLE_ITEMS;
  const visibleItems = showAll ? items : items.slice(0, MAX_VISIBLE_ITEMS);
  const hiddenCount = totalCount - MAX_VISIBLE_ITEMS;

  // Loading state
  if (isLoading) {
    return (
      <motion.section
        initial={{ opacity: 0, y: 8 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ delay: 0.1 }}
        className="mb-6"
      >
        <div className="flex items-center justify-between mb-3">
          <div className="flex items-center gap-2">
            <Clock className="w-4 h-4 text-muted-foreground" />
            <h2 className="text-sm font-semibold text-foreground">Today's Checklist</h2>
          </div>
          <Loader2 className="w-4 h-4 animate-spin text-muted-foreground" />
        </div>
        <div className="space-y-2">
          {[1, 2, 3].map((i) => (
            <div
              key={i}
              className="glass-card p-3 h-16 animate-pulse bg-elevated/50"
            />
          ))}
        </div>
      </motion.section>
    );
  }

  // Empty state
  if (items.length === 0) {
    return (
      <motion.section
        initial={{ opacity: 0, y: 8 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ delay: 0.1 }}
        className="mb-6"
      >
        <div className="flex items-center gap-2 mb-3">
          <Clock className="w-4 h-4 text-muted-foreground" />
          <h2 className="text-sm font-semibold text-foreground">Today's Checklist</h2>
        </div>
        <div className="glass-card p-6 flex flex-col items-center justify-center text-center">
          <CheckCircle2 className="w-8 h-8 text-success mb-2" />
          <p className="text-sm font-medium text-foreground">You're all caught up!</p>
          <p className="text-xs text-muted-foreground mt-1">
            No pending actions for today
          </p>
        </div>
      </motion.section>
    );
  }

  return (
    <motion.section
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ delay: 0.1 }}
      className="mb-6"
    >
      {/* Header - clickable to collapse/expand */}
      <button
        onClick={toggleExpanded}
        className="w-full flex items-center justify-between mb-3 group cursor-pointer"
      >
        <div className="flex items-center gap-2">
          <Clock className="w-4 h-4 text-muted-foreground" />
          <h2 className="text-sm font-semibold text-foreground">Today's Checklist</h2>
          <span className="text-xs text-muted-foreground">
            {checkedCount}/{totalCount} done
          </span>
        </div>
        <div className="flex items-center gap-1">
          {isExpanded ? (
            <ChevronUp className="w-4 h-4 text-muted-foreground group-hover:text-foreground transition-colors" />
          ) : (
            <ChevronDown className="w-4 h-4 text-muted-foreground group-hover:text-foreground transition-colors" />
          )}
        </div>
      </button>

      {/* Collapsible content */}
      <AnimatePresence>
        {isExpanded && (
          <motion.div
            initial={{ opacity: 0, height: 0 }}
            animate={{ opacity: 1, height: 'auto' }}
            exit={{ opacity: 0, height: 0 }}
            transition={{ duration: 0.2 }}
            className="overflow-hidden"
          >
            {/* Items */}
            <div className="space-y-2">
              {visibleItems.map((item, index) => (
                <ChecklistItem
                  key={item.id}
                  item={item}
                  isChecked={checked.includes(item.id)}
                  onToggle={() => handleToggle(item.id)}
                  onClick={() => onItemClick(item)}
<<<<<<< HEAD
=======
                  onRemove={() => handleRemove(item)}
>>>>>>> f2a7f1cbf94a1313096bb4ed369d4d6130cfee3f
                  index={index}
                />
              ))}
            </div>

            {/* Show more/less button */}
            {hasMoreItems && (
              <button
                onClick={() => setShowAll((prev) => !prev)}
                className="w-full mt-2 py-2 text-xs text-muted-foreground hover:text-foreground transition-colors flex items-center justify-center gap-1 cursor-pointer"
              >
                {showAll ? (
                  <>
                    <ChevronUp className="w-3 h-3" />
                    Show less
                  </>
                ) : (
                  <>
                    <ChevronDown className="w-3 h-3" />
                    Show {hiddenCount} more
                  </>
                )}
              </button>
            )}
          </motion.div>
        )}
      </AnimatePresence>
    </motion.section>
  );
}
