import { useState, useEffect, useCallback } from 'react';
import { Newspaper, ChevronDown, ChevronUp, ExternalLink, RefreshCw, Check } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Spinner } from '@/components/ui/spinner';
import { useAuthenticatedFetch } from '@/hooks/useAuthenticatedFetch';
import { useToast } from '@/contexts/ToastContext';
import { API_ENDPOINTS } from '@/lib/constants';

interface NewsFailure {
  id: string;
  company_id: string;
  company_name: string;
  domain: string;
  error_reason: string;
  attempted_paths: string[];
  created_at: string;
  resolved_at: string | null;
  blog_url: string | null;
}

interface NewsFailuresData {
  failures: NewsFailure[];
  total: number;
}

function formatDate(dateStr: string | null): string {
  if (!dateStr) return 'Never';
  return new Date(dateStr).toLocaleDateString('en-US', {
    year: 'numeric',
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  });
}

function formatErrorReason(reason: string): string {
  const mapping: Record<string, string> = {
    no_blog_found: 'No blog page found',
    no_articles_found: 'No articles found',
    crawl_failed: 'Crawl failed',
  };
  return mapping[reason] || reason;
}

interface FailureRowProps {
  failure: NewsFailure;
  onResolve: (companyId: string, blogUrl?: string) => Promise<void>;
  onRetry: (companyId: string) => Promise<void>;
  actionLoading: string | null;
}

function FailureRow({ failure, onResolve, onRetry, actionLoading }: FailureRowProps) {
  const [expanded, setExpanded] = useState(false);
  const [blogUrlInput, setBlogUrlInput] = useState('');
  const isLoading = actionLoading === failure.company_id;

  const handleResolve = async () => {
    await onResolve(failure.company_id, blogUrlInput || undefined);
    setBlogUrlInput('');
    setExpanded(false);
  };

  const handleRetry = async () => {
    await onRetry(failure.company_id);
  };

  return (
    <>
      <tr className="hover:bg-muted/30">
        <td className="px-6 py-4">
          <div>
            <div className="font-medium text-foreground">{failure.company_name}</div>
            <div className="text-sm text-muted-foreground">{failure.domain}</div>
          </div>
        </td>
        <td className="px-6 py-4 text-sm">
          <span className="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium bg-yellow-100 text-yellow-800 dark:bg-yellow-900/30 dark:text-yellow-400">
            {formatErrorReason(failure.error_reason)}
          </span>
        </td>
        <td className="px-6 py-4 text-sm text-muted-foreground">
          {formatDate(failure.created_at)}
        </td>
        <td className="px-6 py-4 text-right">
          <div className="flex justify-end gap-2">
            <Button
              variant="ghost"
              size="sm"
              onClick={handleRetry}
              disabled={isLoading}
              className="gap-1"
              title="Retry news discovery"
            >
              <RefreshCw className="h-4 w-4" />
              Retry
            </Button>
            <Button
              variant="ghost"
              size="sm"
              onClick={() => setExpanded(!expanded)}
              className="gap-1"
            >
              Resolve
              {expanded ? <ChevronUp className="h-4 w-4" /> : <ChevronDown className="h-4 w-4" />}
            </Button>
          </div>
        </td>
      </tr>
      {expanded && (
        <tr className="bg-muted/20">
          <td colSpan={4} className="px-6 py-4">
            <div className="space-y-3">
              {failure.attempted_paths && failure.attempted_paths.length > 0 && (
                <div>
                  <div className="text-xs font-medium text-muted-foreground mb-1">
                    Paths tried:
                  </div>
                  <div className="text-sm font-mono text-muted-foreground">
                    {failure.attempted_paths.join(', ')}
                  </div>
                </div>
              )}
              <div className="flex items-center gap-2">
                <input
                  type="text"
                  value={blogUrlInput}
                  onChange={(e) => setBlogUrlInput(e.target.value)}
                  placeholder="Optional: Enter blog URL manually"
                  className="flex-1 px-3 py-2 text-sm border border-border rounded-md bg-background"
                />
                <Button
                  variant="outline"
                  size="sm"
                  onClick={handleResolve}
                  disabled={isLoading}
                  className="gap-1"
                >
                  {isLoading ? (
                    <Spinner size="sm" />
                  ) : (
                    <Check className="h-4 w-4" />
                  )}
                  {blogUrlInput ? 'Set URL & Resolve' : 'Mark Resolved'}
                </Button>
              </div>
              {failure.blog_url && (
                <div className="text-sm">
                  <span className="text-muted-foreground">Current blog URL: </span>
                  <a
                    href={failure.blog_url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="text-primary hover:underline inline-flex items-center gap-1"
                  >
                    {failure.blog_url} <ExternalLink className="h-3 w-3" />
                  </a>
                </div>
              )}
            </div>
          </td>
        </tr>
      )}
    </>
  );
}

export function NewsFailuresSection() {
  const [data, setData] = useState<NewsFailuresData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [actionLoading, setActionLoading] = useState<string | null>(null);
  const authenticatedFetch = useAuthenticatedFetch();
  const { toast } = useToast();

  const fetchData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const response = await authenticatedFetch(API_ENDPOINTS.ADMIN.NEWS_FAILURES);
      const result = await response.json();
      if (result.status === 'success') {
        setData(result.data);
      } else {
        setError(result.message || 'Failed to fetch news failures');
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to fetch news failures');
    } finally {
      setLoading(false);
    }
  }, [authenticatedFetch]);

  useEffect(() => {
    fetchData();
  }, [fetchData]);

  const handleResolve = async (companyId: string, blogUrl?: string) => {
    setActionLoading(companyId);
    try {
      const response = await authenticatedFetch(
        API_ENDPOINTS.ADMIN.NEWS_FAILURE_RESOLVE(companyId),
        {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ blog_url: blogUrl }),
        }
      );
      const result = await response.json();
      if (result.status === 'success') {
        toast({
          title: blogUrl ? 'Blog URL set and resolved' : 'Marked as resolved',
          variant: 'success',
        });
        fetchData(); // Refresh the list
      } else {
        toast({ title: result.message || 'Failed to resolve', variant: 'error' });
      }
    } catch (err) {
      toast({
        title: err instanceof Error ? err.message : 'Failed to resolve',
        variant: 'error',
      });
    } finally {
      setActionLoading(null);
    }
  };

  const handleRetry = async (companyId: string) => {
    setActionLoading(companyId);
    try {
      const response = await authenticatedFetch(
        API_ENDPOINTS.ADMIN.NEWS_FAILURE_RETRY(companyId),
        { method: 'POST' }
      );
      const result = await response.json();
      if (result.status === 'success') {
        toast({ title: 'News discovery retry queued', variant: 'success' });
        fetchData(); // Refresh the list
      } else {
        toast({ title: result.message || 'Failed to retry', variant: 'error' });
      }
    } catch (err) {
      toast({
        title: err instanceof Error ? err.message : 'Failed to retry',
        variant: 'error',
      });
    } finally {
      setActionLoading(null);
    }
  };

  const failures = data?.failures ?? [];
  const total = data?.total ?? 0;

  return (
    <div className="bg-card rounded-lg border border-border overflow-hidden">
      <div className="px-6 py-4 border-b border-border flex items-center justify-between">
        <div>
          <h2 className="text-lg font-semibold flex items-center gap-2">
            <Newspaper className="h-5 w-5" />
            News Discovery Failures
            {total > 0 && (
              <span className="text-xs bg-yellow-100 text-yellow-800 dark:bg-yellow-900/30 dark:text-yellow-400 px-2 py-0.5 rounded-full">
                {total}
              </span>
            )}
          </h2>
          <p className="text-sm text-muted-foreground">
            Companies where blog/news page discovery failed
          </p>
        </div>
        <Button variant="ghost" size="sm" onClick={fetchData} disabled={loading}>
          <RefreshCw className={`h-4 w-4 ${loading ? 'animate-spin' : ''}`} />
        </Button>
      </div>

      {loading && (
        <div className="flex justify-center py-12">
          <Spinner size="lg" />
        </div>
      )}

      {error && (
        <div className="bg-destructive/10 text-destructive px-6 py-4">{error}</div>
      )}

      {!loading && !error && failures.length === 0 && (
        <div className="text-center py-12 text-muted-foreground">
          No news discovery failures
        </div>
      )}

      {!loading && !error && failures.length > 0 && (
        <div className="overflow-x-auto">
          <table className="w-full">
            <thead className="bg-muted/50">
              <tr>
                <th className="px-6 py-3 text-left text-xs font-medium text-muted-foreground uppercase tracking-wider">
                  Company
                </th>
                <th className="px-6 py-3 text-left text-xs font-medium text-muted-foreground uppercase tracking-wider">
                  Error
                </th>
                <th className="px-6 py-3 text-left text-xs font-medium text-muted-foreground uppercase tracking-wider">
                  Failed At
                </th>
                <th className="px-6 py-3 text-right text-xs font-medium text-muted-foreground uppercase tracking-wider">
                  Actions
                </th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {failures.map((failure) => (
                <FailureRow
                  key={failure.id}
                  failure={failure}
                  onResolve={handleResolve}
                  onRetry={handleRetry}
                  actionLoading={actionLoading}
                />
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
