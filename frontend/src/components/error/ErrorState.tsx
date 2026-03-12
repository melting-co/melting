import { AlertCircle, WifiOff, RefreshCw, Mail } from 'lucide-react';
import { Button } from '@/components/ui';
import { cn } from '@/lib/utils';

type ErrorType = 'generic' | 'network' | 'gmail' | 'notFound';

interface ErrorStateProps {
  type?: ErrorType;
  title?: string;
  description?: string;
  action?: {
    label: string;
    onClick: () => void;
  };
  className?: string;
  compact?: boolean;
}

const errorDefaults: Record<ErrorType, { icon: typeof AlertCircle; title: string; description: string }> = {
  generic: {
    icon: AlertCircle,
    title: 'Something went wrong',
    description: 'An error occurred while loading this content.',
  },
  network: {
    icon: WifiOff,
    title: 'Connection error',
    description: 'Unable to connect. Check your internet connection and try again.',
  },
  gmail: {
    icon: Mail,
    title: 'Gmail disconnected',
    description: 'Reconnect to Gmail to send emails.',
  },
  notFound: {
    icon: AlertCircle,
    title: 'Not found',
    description: 'The requested resource could not be found.',
  },
};

export function ErrorState({
  type = 'generic',
  title,
  description,
  action,
  className,
  compact = false,
}: ErrorStateProps) {
  const defaults = errorDefaults[type];
  const Icon = defaults.icon;

  return (
    <div
      className={cn(
        'flex flex-col items-center justify-center text-center rounded-lg border border-error/30 bg-error/10',
        compact ? 'py-6 px-4' : 'py-12 px-6',
        className
      )}
    >
      <div className={cn('text-error', compact ? 'mb-3' : 'mb-4')}>
        <Icon className={compact ? 'h-6 w-6' : 'h-8 w-8'} />
      </div>
      <h3
        className={cn(
          'font-medium text-foreground',
          compact ? 'text-sm' : 'text-base'
        )}
      >
        {title || defaults.title}
      </h3>
      <p
        className={cn(
          'text-muted-foreground mt-1 max-w-sm',
          compact ? 'text-xs' : 'text-sm'
        )}
      >
        {description || defaults.description}
      </p>
      {action && (
        <Button
          onClick={action.onClick}
          variant="secondary"
          size={compact ? 'sm' : 'default'}
          className="mt-4"
        >
          <RefreshCw className="h-4 w-4 mr-2" />
          {action.label}
        </Button>
      )}
    </div>
  );
}

// Inline error for small error messages within components
interface InlineErrorProps {
  message: string;
  onRetry?: () => void;
  className?: string;
}

export function InlineError({ message, onRetry, className }: InlineErrorProps) {
  return (
    <div className={cn('flex items-center gap-2 text-error text-sm', className)}>
      <AlertCircle className="h-4 w-4 flex-shrink-0" />
      <span>{message}</span>
      {onRetry && (
        <button
          onClick={onRetry}
          className="text-accent hover:text-accent-hover underline"
        >
          Try again
        </button>
      )}
    </div>
  );
}

// Gmail disconnected banner
interface GmailDisconnectedBannerProps {
  onReconnect: () => void;
  className?: string;
}

export function GmailDisconnectedBanner({ onReconnect, className }: GmailDisconnectedBannerProps) {
  return (
    <div
      className={cn(
        'flex items-center justify-between p-4 rounded-lg border border-warning/30 bg-warning/10',
        className
      )}
    >
      <div className="flex items-center gap-3">
        <Mail className="h-5 w-5 text-warning" />
        <div>
          <p className="text-sm font-medium text-foreground">Gmail disconnected</p>
          <p className="text-xs text-muted-foreground">Reconnect to send emails</p>
        </div>
      </div>
      <Button onClick={onReconnect} size="sm">
        Reconnect Gmail
      </Button>
    </div>
  );
}

// API error banner - for top of page
interface ErrorBannerProps {
  message: string;
  onDismiss?: () => void;
  onRetry?: () => void;
  className?: string;
}

export function ErrorBanner({ message, onDismiss, onRetry, className }: ErrorBannerProps) {
  return (
    <div
      className={cn(
        'flex items-center justify-between p-3 rounded-lg bg-error/20 border border-error/30',
        className
      )}
    >
      <div className="flex items-center gap-2 text-error">
        <AlertCircle className="h-4 w-4" />
        <span className="text-sm">{message}</span>
      </div>
      <div className="flex items-center gap-2">
        {onRetry && (
          <button
            onClick={onRetry}
            className="text-sm text-accent hover:text-accent-hover"
          >
            Try again
          </button>
        )}
        {onDismiss && (
          <button
            onClick={onDismiss}
            className="text-sm text-muted-foreground hover:text-muted-foreground"
          >
            Dismiss
          </button>
        )}
      </div>
    </div>
  );
}
