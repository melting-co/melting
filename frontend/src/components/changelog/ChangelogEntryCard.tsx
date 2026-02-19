/**
 * Single changelog entry card with expand/collapse functionality.
 */

import { useState } from 'react';
import { Link } from 'react-router-dom';
import { ChevronDown, ChevronUp, Calendar, Sparkles, Wrench, Bug, Megaphone } from 'lucide-react';
import { cn } from '@/lib/utils';
import { Badge } from '@/components/ui';
import { ContentBlockRenderer } from './ContentBlockRenderer';
import type { ChangelogEntry, ChangelogEntryType } from '@/lib/content';

interface ChangelogEntryCardProps {
  entry: ChangelogEntry;
  defaultExpanded?: boolean;
}

const typeConfig: Record<
  ChangelogEntryType,
  { label: string; variant: 'default' | 'success' | 'warning' | 'secondary'; icon: React.ReactNode }
> = {
  feature: {
    label: 'New Feature',
    variant: 'default',
    icon: <Sparkles className="h-3.5 w-3.5" />,
  },
  improvement: {
    label: 'Improvement',
    variant: 'success',
    icon: <Wrench className="h-3.5 w-3.5" />,
  },
  fix: {
    label: 'Bug Fix',
    variant: 'warning',
    icon: <Bug className="h-3.5 w-3.5" />,
  },
  announcement: {
    label: 'Announcement',
    variant: 'secondary',
    icon: <Megaphone className="h-3.5 w-3.5" />,
  },
};

export function ChangelogEntryCard({ entry, defaultExpanded = false }: ChangelogEntryCardProps) {
  const [isExpanded, setIsExpanded] = useState(defaultExpanded);
  const hasContent = entry.content && entry.content.length > 0;
  const config = typeConfig[entry.type];

  return (
    <article className="p-6 rounded-lg border border-border bg-surface">
      {/* Header */}
      <div className="flex flex-col gap-3">
        {/* Meta row: date, type badge, version */}
        <div className="flex flex-wrap items-center gap-2 text-sm">
          <span className="flex items-center gap-1.5 text-muted-foreground">
            <Calendar className="h-4 w-4" />
            {new Date(entry.date).toLocaleDateString('en-US', {
              year: 'numeric',
              month: 'long',
              day: 'numeric',
            })}
          </span>
          <Badge variant={config.variant} className="flex items-center gap-1">
            {config.icon}
            {config.label}
          </Badge>
          {entry.version && (
            <Badge variant="outline" className="font-mono">
              v{entry.version}
            </Badge>
          )}
        </div>

        {/* Title and subtitle */}
        <div>
          <h2 className="text-xl font-semibold text-foreground">{entry.title}</h2>
          {entry.subtitle && <p className="text-muted-foreground mt-1">{entry.subtitle}</p>}
        </div>

        {/* Tags */}
        {entry.tags && entry.tags.length > 0 && (
          <div className="flex flex-wrap gap-1.5">
            {entry.tags.map((tag) => (
              <span
                key={tag}
                className="px-2 py-0.5 text-xs rounded-full bg-elevated text-muted-foreground"
              >
                {tag}
              </span>
            ))}
          </div>
        )}
      </div>

      {/* Summary */}
      <p className="text-foreground/80 mt-4">{entry.summary}</p>

      {/* Highlights */}
      {entry.highlights && entry.highlights.length > 0 && (
        <ul className="mt-4 space-y-2">
          {entry.highlights.map((highlight, index) => (
            <li key={index} className="flex items-start gap-2 text-sm text-foreground/80">
              <span className="text-accent mt-1">•</span>
              {highlight}
            </li>
          ))}
        </ul>
      )}

      {/* Expand/Collapse for content */}
      {hasContent && (
        <>
          <button
            onClick={() => setIsExpanded(!isExpanded)}
            className="mt-4 flex items-center gap-1.5 text-sm text-accent hover:underline"
          >
            {isExpanded ? (
              <>
                <ChevronUp className="h-4 w-4" />
                Show less
              </>
            ) : (
              <>
                <ChevronDown className="h-4 w-4" />
                Read more
              </>
            )}
          </button>

          {/* Expanded content */}
          {isExpanded && (
            <div className="mt-6 pt-6 border-t border-border space-y-4">
              {entry.content!.map((block, index) => (
                <ContentBlockRenderer key={index} block={block} />
              ))}
            </div>
          )}
        </>
      )}

      {/* CTA */}
      {entry.cta && (
        <div className="mt-6">
          <Link
            to={entry.cta.route}
            className={cn(
              'inline-flex items-center gap-2 px-4 py-2 rounded-md text-sm font-medium',
              'bg-accent text-white hover:bg-accent/90 transition-colors'
            )}
          >
            {entry.cta.label}
          </Link>
        </div>
      )}
    </article>
  );
}
