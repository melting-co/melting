import { cn } from '@/lib/utils';
import { useDailyActivity } from '@/hooks';
import { Flame, Send, CheckSquare, UserPlus, FileText } from 'lucide-react';

const ACTION_CONFIG = {
  application: { label: 'Applied', icon: FileText, color: 'text-blue-500', activeBg: 'bg-blue-500/25 border-blue-500/40' },
  email: { label: 'Emails', icon: Send, color: 'text-purple-500', activeBg: 'bg-purple-500/25 border-purple-500/40' },
  task: { label: 'Tasks', icon: CheckSquare, color: 'text-success', activeBg: 'bg-success/25 border-success/40' },
  contact: { label: 'Contacts', icon: UserPlus, color: 'text-warning', activeBg: 'bg-warning/25 border-warning/40' },
} as const;

function getDayLabel(dateStr: string): string {
  const d = new Date(dateStr + 'T12:00:00');
  return d.toLocaleDateString('en-US', { weekday: 'short' }).slice(0, 2);
}

interface DailyActivityTrackerProps {
  showStreak?: boolean;
}

export function DailyActivityTracker({ showStreak = true }: DailyActivityTrackerProps) {
  const { data, isLoading } = useDailyActivity(7);

  if (isLoading || !data) {
    return (
      <div className="glass-card p-5 mb-6 h-[100px] animate-pulse" />
    );
  }

  const { today, streak, days } = data;
  const hasActivity = today.total > 0;

  return (
    <div className="glass-card p-5 mb-6">
      {/* Top row: streak + today count */}
      <div className="flex items-center justify-between mb-4">
        {showStreak ? (
          <div className="flex items-center gap-2">
            {streak > 0 ? (
              <>
                <Flame className="h-5 w-5 text-warning" />
                <span className="text-base font-semibold text-warning">
                  {streak}-day streak
                </span>
              </>
            ) : (
              <span className="text-base font-medium text-muted-foreground">
                Start your streak!
              </span>
            )}
          </div>
        ) : (
          <span className="text-base font-medium text-foreground">Today</span>
        )}
        <span className={cn(
          'text-base font-semibold tabular-nums',
          hasActivity ? 'text-foreground' : 'text-muted-foreground'
        )}>
          {today.total} <span className="font-normal text-sm text-muted-foreground">{today.total === 1 ? 'action' : 'actions'}</span>
        </span>
      </div>

      {/* 7-day dot trail (dashboard only) */}
      {showStreak && (
        <div className="flex items-center gap-3 mb-4">
          {days.map((day) => {
            const isToday = day.date === days[days.length - 1]?.date;
            const hasActions = day.total > 0;
            return (
              <div key={day.date} className="flex flex-col items-center gap-1.5 flex-1">
                <div className="relative flex items-center justify-center">
                  <div
                    className={cn(
                      'w-5 h-5 rounded-full transition-colors',
                      isToday && hasActions
                        ? 'bg-accent ring-2 ring-accent/30'
                        : isToday
                          ? 'bg-muted-foreground/30 ring-2 ring-muted-foreground/20'
                          : hasActions
                            ? 'bg-accent/70'
                            : 'bg-muted-foreground/20'
                    )}
                  />
                  {hasActions && (
                    <span className="absolute text-[9px] font-bold text-white">
                      {day.total}
                    </span>
                  )}
                </div>
                <span className={cn(
                  'text-xs',
                  isToday ? 'text-foreground font-semibold' : 'text-muted-foreground'
                )}>
                  {getDayLabel(day.date)}
                </span>
              </div>
            );
          })}
        </div>
      )}

      {/* Today's breakdown pills */}
      <div className="flex items-center gap-2.5 flex-wrap">
        {(Object.entries(ACTION_CONFIG) as [keyof typeof ACTION_CONFIG, typeof ACTION_CONFIG[keyof typeof ACTION_CONFIG]][]).map(
          ([key, cfg]) => {
            const count = today.breakdown[key] ?? 0;
            const Icon = cfg.icon;
            return (
              <span
                key={key}
                className={cn(
                  'inline-flex items-center gap-1.5 text-sm px-2.5 py-1 rounded-md border font-medium',
                  count > 0
                    ? cn(cfg.activeBg, cfg.color)
                    : 'bg-transparent border-border/60 text-muted-foreground'
                )}
              >
                <Icon className={cn('h-3.5 w-3.5', count > 0 ? cfg.color : 'text-muted-foreground')} />
                {cfg.label}: {count}
              </span>
            );
          }
        )}
      </div>
    </div>
  );
}
