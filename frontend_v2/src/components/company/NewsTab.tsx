import { useState } from 'react';
import { RefreshCw, ExternalLink, Loader2, AlertCircle, Newspaper, Rss, ChevronDown, ChevronUp } from 'lucide-react';
import { Button } from '@/components/ui';
import { useCompanyNews } from '@/hooks';
import type { NewsArticle } from '@/types';

interface NewsTabProps {
  companyId: string;
  newsStatus?: 'processing' | 'completed' | 'failed' | null;
  blogUrl?: string;
}

function formatDate(dateString: string | undefined): string {
  if (!dateString) return '';
  const date = new Date(dateString);
  return date.toLocaleDateString('en-US', {
    month: 'short',
    day: 'numeric',
    year: date.getFullYear() !== new Date().getFullYear() ? 'numeric' : undefined,
  });
}

function NewsArticleCard({ article, isExpanded, onToggle }: {
  article: NewsArticle;
  isExpanded: boolean;
  onToggle: () => void;
}) {
  return (
    <div className="rounded-lg border border-border bg-surface p-4 transition-colors">
      <div
        className="flex items-start justify-between gap-4 cursor-pointer"
        onClick={onToggle}
      >
        <div className="flex-1 min-w-0">
          <div className="flex items-center gap-2 mb-1">
            {article.published_date && (
              <span className="text-xs text-muted">{formatDate(article.published_date)}</span>
            )}
          </div>
          <h4 className={`text-sm font-medium text-primary ${isExpanded ? '' : 'line-clamp-2'}`}>
            {article.headline || 'Untitled Article'}
          </h4>
          {article.tldr && (
            <p className={`text-sm text-secondary mt-2 ${isExpanded ? '' : 'line-clamp-2'}`}>
              {article.tldr}
            </p>
          )}
        </div>
        <div className="flex items-center gap-2 shrink-0 mt-1">
          {isExpanded ? (
            <ChevronUp className="h-4 w-4 text-muted" />
          ) : (
            <ChevronDown className="h-4 w-4 text-muted" />
          )}
        </div>
      </div>

      {isExpanded && (
        <div className="mt-3 pt-3 border-t border-border">
          <a
            href={article.article_url}
            target="_blank"
            rel="noopener noreferrer"
            className="inline-flex items-center gap-1.5 text-sm text-accent hover:text-accent-hover transition-colors"
          >
            Read full article
            <ExternalLink className="h-3.5 w-3.5" />
          </a>
        </div>
      )}
    </div>
  );
}

export function NewsTab({ companyId, newsStatus, blogUrl }: NewsTabProps) {
  const { news, isLoading, error, isDiscovering, refetch, discoverNews } = useCompanyNews(companyId);
  const [expandedId, setExpandedId] = useState<string | null>(null);

  // Determine if we're in a discovering state (from prop or local state)
  const isCurrentlyDiscovering = isDiscovering || newsStatus === 'processing';

  const toggleExpanded = (id: string) => {
    setExpandedId(expandedId === id ? null : id);
  };

  if (isLoading) {
    return (
      <div className="rounded-lg border border-border bg-surface p-12 text-center">
        <Loader2 className="h-6 w-6 animate-spin text-muted mx-auto mb-3" />
        <p className="text-secondary text-sm">Loading news...</p>
      </div>
    );
  }

  if (error && news.length === 0) {
    return (
      <div className="rounded-lg border border-border bg-surface p-12 text-center">
        <AlertCircle className="h-6 w-6 text-red-500 mx-auto mb-3" />
        <p className="text-primary font-medium mb-2">Failed to load news</p>
        <p className="text-secondary text-sm mb-4">{error}</p>
        <Button variant="secondary" onClick={refetch}>
          <RefreshCw className="h-4 w-4 mr-2" />
          Try Again
        </Button>
      </div>
    );
  }

  if (isCurrentlyDiscovering) {
    return (
      <div className="rounded-lg border border-border bg-surface p-12 text-center">
        <Loader2 className="h-6 w-6 animate-spin text-muted mx-auto mb-3" />
        <p className="text-primary font-medium mb-2">Discovering news...</p>
        <p className="text-secondary text-sm">
          Searching for blog posts and company news. This may take a minute.
        </p>
      </div>
    );
  }

  // Empty state - differentiate between "never searched" and "searched but empty"
  if (news.length === 0) {
    const hasSearchedBefore = newsStatus === 'completed' || newsStatus === 'failed';

    return (
      <div className="rounded-lg border border-border bg-surface p-12 text-center">
        <Newspaper className="h-8 w-8 text-muted mx-auto mb-3" />
        {hasSearchedBefore ? (
          <>
            <p className="text-primary font-medium mb-2">No news found</p>
            <p className="text-secondary text-sm mb-4">
              No blog posts or news articles were found for this company.
            </p>
          </>
        ) : (
          <>
            <p className="text-primary font-medium mb-2">No news discovered yet</p>
            <p className="text-secondary text-sm mb-4">
              Click below to search for blog posts and company news.
            </p>
          </>
        )}
        <Button variant="default" onClick={discoverNews}>
          <Rss className="h-4 w-4 mr-2" />
          {hasSearchedBefore ? 'Search Again' : 'Discover News'}
        </Button>
      </div>
    );
  }

  return (
    <div className="space-y-4">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h3 className="text-sm font-medium text-secondary uppercase tracking-wide">
            Company News
          </h3>
          <p className="text-xs text-muted mt-1">
            {news.length} article{news.length !== 1 ? 's' : ''} found
            {blogUrl && (
              <>
                {' · '}
                <a
                  href={blogUrl}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="text-accent hover:text-accent-hover"
                >
                  View blog
                </a>
              </>
            )}
          </p>
        </div>
        <Button variant="secondary" size="sm" onClick={discoverNews} disabled={isDiscovering}>
          {isDiscovering ? (
            <Loader2 className="h-4 w-4 mr-2 animate-spin" />
          ) : (
            <RefreshCw className="h-4 w-4 mr-2" />
          )}
          Refresh
        </Button>
      </div>

      {/* News Articles */}
      <div className="space-y-3">
        {news.map((article) => (
          <NewsArticleCard
            key={article.id}
            article={article}
            isExpanded={expandedId === article.id}
            onToggle={() => toggleExpanded(article.id)}
          />
        ))}
      </div>
    </div>
  );
}
