import { Rocket, Briefcase, Newspaper, type LucideIcon } from 'lucide-react';

export interface SignalTypeConfig {
  icon: LucideIcon;
  label: string;
  bgColor: string;
  textColor: string;
  badgeColor: string;
}

export const signalConfig: Record<'hiring' | 'funding' | 'news', SignalTypeConfig> = {
  hiring: {
    icon: Briefcase,
    label: 'HIRING',
    bgColor: 'bg-success/20',
    textColor: 'text-success',
    badgeColor: 'bg-success/30 text-success',
  },
  funding: {
    icon: Rocket,
    label: 'FUNDING',
    bgColor: 'bg-warning/20',
    textColor: 'text-warning',
    badgeColor: 'bg-warning/30 text-warning',
  },
  news: {
    icon: Newspaper,
    label: 'NEWS',
    bgColor: 'bg-accent/20',
    textColor: 'text-accent',
    badgeColor: 'bg-accent/30 text-accent',
  },
};

/**
 * Format signal date string as relative or short date.
 * Uses local timezone parsing to avoid UTC shift bugs.
 */
export function formatSignalDate(dateStr: string): string {
  const parts = dateStr.split('-').map(Number);
  const year = parts[0] ?? 0;
  const month = parts[1] ?? 1;
  const day = parts[2] ?? 1;
  const date = new Date(year, month - 1, day);

  const today = new Date();
  today.setHours(0, 0, 0, 0);

  const yesterday = new Date(today);
  yesterday.setDate(yesterday.getDate() - 1);

  if (date.toDateString() === today.toDateString()) {
    return 'Today';
  } else if (date.toDateString() === yesterday.toDateString()) {
    return 'Yesterday';
  } else {
    return date.toLocaleDateString('en-US', { month: 'short', day: 'numeric' });
  }
}

/**
 * Group signals by formatted date string.
 */
export function groupSignalsByDate(
  signals: { date: string }[]
): Record<string, typeof signals> {
  const grouped: Record<string, typeof signals> = {};

  signals.forEach((signal) => {
    const dateKey = formatSignalDate(signal.date);
    if (!grouped[dateKey]) {
      grouped[dateKey] = [];
    }
    grouped[dateKey].push(signal);
  });

  return grouped;
}
