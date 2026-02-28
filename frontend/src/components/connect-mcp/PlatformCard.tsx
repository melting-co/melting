/**
 * PlatformCard
 *
 * Displays setup steps for Claude or ChatGPT with an external link.
 * Used in ConnectMCPPage and ConnectMCPStep.
 */

import { ExternalLink } from 'lucide-react';
import { cn } from '@/lib/utils';
import type { Platform } from './constants';
import { PLATFORMS } from './constants';

export interface PlatformCardProps {
  platform: Platform;
  /** Optional className for the card */
  className?: string;
}

export function PlatformCard({ platform, className }: PlatformCardProps) {
  const config = PLATFORMS[platform];

  return (
    <div
      className={cn(
        'w-full rounded-xl border border-border bg-elevated p-6 flex flex-col gap-5',
        className
      )}
    >
      {/* Header — name + redirect arrow + plan note */}
      <div className="space-y-1">
        <a
          href={config.url}
          target="_blank"
          rel="noopener noreferrer"
          className="inline-flex items-center gap-2 w-fit group"
        >
          <span className="text-base font-semibold text-foreground group-hover:text-accent transition-colors">
            {config.label}
          </span>
          <ExternalLink className="h-3.5 w-3.5 text-muted-foreground group-hover:text-accent transition-colors" />
        </a>
        <p className="text-xs text-muted-foreground">{config.planNote}</p>
      </div>

      {/* Steps */}
      <div className="space-y-3">
        {config.steps.map((step, i) => (
          <div key={i} className="flex gap-3">
            <span className="flex-shrink-0 w-5 h-5 rounded-full text-xs font-semibold flex items-center justify-center mt-0.5 text-accent bg-accent/10">
              {i + 1}
            </span>
            <p className="text-sm text-muted-foreground leading-snug">{step}</p>
          </div>
        ))}
      </div>
    </div>
  );
}
