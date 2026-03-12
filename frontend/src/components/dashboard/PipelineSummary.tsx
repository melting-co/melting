import { ArrowRight, Calendar } from 'lucide-react';
import { Link } from 'react-router-dom';
import type { PipelineSummary as PipelineSummaryType } from '@/types';

interface PipelineSummaryProps {
  summary: PipelineSummaryType;
}

function formatEventDate(dateStr: string): string {
  const date = new Date(dateStr);
  const today = new Date();
  const tomorrow = new Date(today);
  tomorrow.setDate(tomorrow.getDate() + 1);

  if (date.toDateString() === today.toDateString()) {
    return `Today ${date.toLocaleTimeString('en-US', { hour: 'numeric', minute: '2-digit' })}`;
  } else if (date.toDateString() === tomorrow.toDateString()) {
    return `Tomorrow ${date.toLocaleTimeString('en-US', { hour: 'numeric', minute: '2-digit' })}`;
  } else {
    return date.toLocaleDateString('en-US', {
      weekday: 'short',
      month: 'short',
      day: 'numeric',
      hour: 'numeric',
      minute: '2-digit',
    });
  }
}

export function PipelineSummary({ summary }: PipelineSummaryProps) {
  const stages = [
    { label: 'saved', count: summary.saved },
    { label: 'applied', count: summary.applied },
    { label: 'interviewing', count: summary.interviewing },
    { label: 'offers', count: summary.offer },
  ];

  return (
    <section>
      <div className="flex items-center justify-between mb-4">
        <h2 className="text-sm font-medium text-muted-foreground-foreground uppercase tracking-wide">
          Applications
        </h2>
        <Link
          to="/applications"
          className="text-sm text-muted-foreground-foreground hover:text-foreground flex items-center gap-1 transition-colors"
        >
          View all
          <ArrowRight className="h-4 w-4" />
        </Link>
      </div>

      <div className="rounded-lg border border-border bg-surface p-4">
        {/* Pipeline flow */}
        <div className="flex items-center justify-between text-sm">
          {stages.map((stage, i) => (
            <div key={stage.label} className="flex items-center">
              <div className="text-center">
                <span className="text-lg font-semibold text-foreground">
                  {stage.count}
                </span>
                <span className="ml-1 text-muted-foreground-foreground">{stage.label}</span>
              </div>
              {i < stages.length - 1 && (
                <ArrowRight className="h-4 w-4 text-muted-foreground mx-3" />
              )}
            </div>
          ))}
        </div>

        {/* Next event */}
        {summary.next_event && (
          <div className="mt-4 pt-4 border-t border-border flex items-center gap-3">
            <div className="p-2 rounded-md bg-accent/20 text-accent">
              <Calendar className="h-4 w-4" />
            </div>
            <div>
              <p className="text-sm text-foreground">
                Next: {summary.next_event.description}
              </p>
              <p className="text-xs text-muted-foreground-foreground">
                {summary.next_event.company_name} - {formatEventDate(summary.next_event.date)}
              </p>
            </div>
          </div>
        )}
      </div>
    </section>
  );
}
