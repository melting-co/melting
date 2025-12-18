/**
 * Format large numbers with K/M/B suffixes
 * 1500 → "1.5K", 1500000 → "1.5M"
 */
export function formatNumber(n: number): string {
  if (n >= 1_000_000_000) {
    return `${(n / 1_000_000_000).toFixed(1).replace(/\.0$/, '')}B`;
  }
  if (n >= 1_000_000) {
    return `${(n / 1_000_000).toFixed(1).replace(/\.0$/, '')}M`;
  }
  if (n >= 1_000) {
    return `${(n / 1_000).toFixed(1).replace(/\.0$/, '')}K`;
  }
  return n.toString();
}

/**
 * Format token counts with appropriate suffix
 * 15000 → "15K tokens"
 */
export function formatTokens(n: number): string {
  return `${formatNumber(n)} tokens`;
}

/**
 * Format a ratio as percentage
 * 0.75 → "75%"
 */
export function formatPercentage(ratio: number): string {
  return `${Math.round(ratio * 100)}%`;
}

/**
 * Get human-readable period label
 * 'day' → "Today", 'week' → "This Week", 'month' → "This Month"
 */
export function getPeriodLabel(period: 'day' | 'week' | 'month'): string {
  switch (period) {
    case 'day':
      return 'Today';
    case 'week':
      return 'This Week';
    case 'month':
      return 'This Month';
  }
}

/**
 * Format operation name for display
 * 'enrich_organization' → "Enrich Organization"
 */
export function formatOperationName(operation: string): string {
  return operation
    .split('_')
    .map((word) => word.charAt(0).toUpperCase() + word.slice(1))
    .join(' ');
}
