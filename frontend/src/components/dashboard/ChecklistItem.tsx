/**
 * Individual checklist item component.
 *
 * Displays an actionable item with:
 * - Checkbox for marking done
 * - Action text and company name
 * - Colored tag badge by type
 * - Type-specific icon
 */

import { motion } from 'framer-motion';
import {
  Circle,
  CheckCircle2,
  MessageSquare,
  Calendar,
  Eye,
  Send,
  PenLine,
<<<<<<< HEAD
=======
  X,
>>>>>>> f2a7f1cbf94a1313096bb4ed369d4d6130cfee3f
  LucideIcon,
} from 'lucide-react';
import { cn } from '@/lib/utils';
import type { ChecklistItem as ChecklistItemType, ChecklistItemType as ItemType } from '@/hooks/useChecklist';

// =============================================================================
// Config
// =============================================================================

interface TypeConfig {
  icon: LucideIcon;
  tagColor: string;
  tagBg: string;
}

const typeConfigs: Record<ItemType, TypeConfig> = {
  respond: {
    icon: MessageSquare,
    tagColor: 'text-amber-400',
    tagBg: 'bg-amber-400/10',
  },
  interview: {
    icon: Calendar,
    tagColor: 'text-violet-400',
    tagBg: 'bg-violet-400/10',
  },
  review: {
    icon: Eye,
    tagColor: 'text-emerald-400',
    tagBg: 'bg-emerald-400/10',
  },
  email: {
    icon: Send,
    tagColor: 'text-accent',
    tagBg: 'bg-accent/10',
  },
  apply: {
    icon: PenLine,
    tagColor: 'text-rose-400',
    tagBg: 'bg-rose-400/10',
  },
};

// =============================================================================
<<<<<<< HEAD
=======
// Tooltip text per item type
// =============================================================================

const removeTooltips: Record<ItemType, string> = {
  apply: 'Untrack job',
  review: 'Untrack job',
  interview: 'Remove from schedule',
  respond: 'Untrack contact',
  email: 'Untrack contact',
};

// =============================================================================
>>>>>>> f2a7f1cbf94a1313096bb4ed369d4d6130cfee3f
// Props
// =============================================================================

interface ChecklistItemProps {
  item: ChecklistItemType;
  isChecked: boolean;
  onToggle: () => void;
  onClick: () => void;
<<<<<<< HEAD
=======
  onRemove?: () => void;
>>>>>>> f2a7f1cbf94a1313096bb4ed369d4d6130cfee3f
  index?: number;
}

// =============================================================================
// Component
// =============================================================================

export function ChecklistItem({
  item,
  isChecked,
  onToggle,
  onClick,
<<<<<<< HEAD
=======
  onRemove,
>>>>>>> f2a7f1cbf94a1313096bb4ed369d4d6130cfee3f
  index = 0,
}: ChecklistItemProps) {
  const config = typeConfigs[item.type];
  const Icon = config.icon;

  return (
    <motion.div
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ delay: index * 0.03 }}
      className={cn(
<<<<<<< HEAD
        'glass-card p-3 flex items-center gap-3 cursor-pointer hover:border-accent/20 transition-all',
=======
        'glass-card p-3 flex items-center gap-3 cursor-pointer hover:border-accent/20 transition-all group',
>>>>>>> f2a7f1cbf94a1313096bb4ed369d4d6130cfee3f
        isChecked && 'opacity-50'
      )}
      onClick={onClick}
    >
      {/* Checkbox */}
      <button
        onClick={(e) => {
          e.stopPropagation();
          onToggle();
        }}
        className="shrink-0 p-0.5 rounded-full hover:bg-elevated transition-colors"
        aria-label={isChecked ? 'Mark as incomplete' : 'Mark as complete'}
      >
        {isChecked ? (
          <CheckCircle2 className="w-5 h-5 text-success" />
        ) : (
          <Circle className="w-5 h-5 text-muted-foreground" />
        )}
      </button>

      {/* Content */}
      <div className="flex-1 min-w-0">
        <div className="flex items-center gap-2 mb-0.5">
          <span
            className={cn(
              'text-sm font-medium text-foreground',
              isChecked && 'line-through'
            )}
          >
            {item.action}
          </span>
          <span
            className={cn(
              'text-[10px] px-1.5 py-0.5 rounded-md font-medium uppercase tracking-wide',
              config.tagBg,
              config.tagColor
            )}
          >
            {item.tag}
          </span>
        </div>
        <p className="text-xs text-muted-foreground truncate">
          {item.company}
          {item.detail && ` — ${item.detail}`}
        </p>
      </div>

<<<<<<< HEAD
=======
      {/* Remove button */}
      {onRemove && (
        <button
          onClick={(e) => {
            e.stopPropagation();
            onRemove();
          }}
          aria-label={removeTooltips[item.type]}
          className="group/remove shrink-0 flex items-center gap-1 p-1.5 rounded-md text-muted-foreground/50 group-hover:text-muted-foreground hover:!text-hot hover:bg-elevated transition-all"
        >
          <span className="text-[11px] max-w-0 overflow-hidden group-hover/remove:max-w-[120px] transition-all duration-200 whitespace-nowrap">
            {removeTooltips[item.type]}
          </span>
          <X className="w-4 h-4 shrink-0" />
        </button>
      )}

>>>>>>> f2a7f1cbf94a1313096bb4ed369d4d6130cfee3f
      {/* Type icon */}
      <div className={cn('shrink-0 w-8 h-8 rounded-lg bg-elevated flex items-center justify-center')}>
        <Icon className={cn('w-4 h-4', config.tagColor)} />
      </div>
    </motion.div>
  );
}
