import { useState } from 'react';
import {
  Newspaper,
  ExternalLink,
  RefreshCw,
  AlertCircle,
  Calendar,
  ChevronDown,
  ChevronUp,
  Globe,
  Clock,
} from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Card, CardContent } from '@/components/ui/card';
import { Spinner } from '@/components/ui/spinner';
import { useCompanyNews } from '@/hooks/useCompanyNews';
import type { NewsArticle } from '@/types/company';

interface NewsSectionProps {
  companyId: string;
  companyName: string;
}

export function NewsSection({ companyId, companyName }: NewsSectionProps) {
  const {
    articles,
    blogUrl,
    newsStatus,
    newsError,
    lastUpdatedAt,
    isLoading,
    isDiscovering,
    error,
    discoverNews,
  } = useCompanyNews(companyId);

  const [isExpanded, setIsExpanded] = useState(true);

  if (isLoading) {
    return (
      <Card>
        <CardContent className="py-8">
          <div className="flex flex-col items-center justify-center gap-3">
            <Spinner />
            <p className="text-secondary text-sm">Loading news...</p>
          </div>
        </CardContent>
      </Card>
    );
  }

  // Only show error-only state when there are no articles to display
  // If articles exist, we'll show them with an inline error notice instead
  if (error && articles.length === 0) {
    return (
      <Card>
        <CardContent className="py-8">
          <div className="flex flex-col items-center justify-center gap-3 text-error">
            <AlertCircle className="h-8 w-8" />
            <p className="text-sm">{error}</p>
            <Button variant="outline" size="sm" onClick={discoverNews}>
              Try Again
            </Button>
          </div>
        </CardContent>
      </Card>
    );
  }

  // Empty state - no articles and no discovery in progress
  if (articles.length === 0 && newsStatus !== 'processing') {
    return (
      <Card>
        <CardContent className="py-8">
          <div className="flex flex-col items-center justify-center gap-4">
            <div className="h-16 w-16 rounded-full bg-elevated flex items-center justify-center">
              <Newspaper className="h-8 w-8 text-muted" />
            </div>
            <div className="text-center">
              <h3 className="text-lg font-medium text-primary">No News Yet</h3>
              <p className="text-secondary text-sm mt-1 max-w-md">
                Discover recent news and blog posts from {companyName}.
                This will find their blog and extract the latest articles.
              </p>
              {newsStatus === 'failed' && newsError && (
                <p className="text-warning text-xs mt-2">
                  {newsError === 'no_blog_found'
                    ? 'No blog or news page found for this company.'
                    : newsError}
                </p>
              )}
            </div>
            <Button onClick={discoverNews} disabled={isDiscovering}>
              {isDiscovering ? (
                <>
                  <Spinner className="mr-2 h-4 w-4" />
                  Discovering...
                </>
              ) : (
                <>
                  <Newspaper className="mr-2 h-4 w-4" />
                  Discover News
                </>
              )}
            </Button>
            {isDiscovering && (
              <p className="text-muted text-xs">This may take a minute...</p>
            )}
          </div>
        </CardContent>
      </Card>
    );
  }

  // Loading state during discovery
  if (isDiscovering || newsStatus === 'processing') {
    return (
      <Card>
        <CardContent className="py-8">
          <div className="flex flex-col items-center justify-center gap-3">
            <Spinner />
            <p className="text-secondary text-sm">Discovering news articles...</p>
            <p className="text-muted text-xs">This may take a minute...</p>
          </div>
        </CardContent>
      </Card>
    );
  }

  // Articles exist - show them
  return (
    <Card className="overflow-hidden">
      <button
        className="w-full flex items-center justify-between p-4 hover:bg-elevated/50 transition-colors cursor-pointer"
        onClick={() => setIsExpanded(!isExpanded)}
      >
        <div className="flex items-center gap-2">
          <span className="text-accent"><Newspaper className="h-4 w-4" /></span>
          <h3 className="text-sm font-medium text-primary">
            Recent News ({articles.length})
          </h3>
          {blogUrl && (
            <a
              href={blogUrl}
              target="_blank"
              rel="noopener noreferrer"
              className="text-xs text-accent hover:underline flex items-center gap-1 ml-2"
              onClick={(e) => e.stopPropagation()}
            >
              <Globe className="h-3 w-3" />
              Blog
            </a>
          )}
        </div>
        <div className="flex items-center gap-2">
          {lastUpdatedAt && (
            <span className="text-xs text-muted flex items-center gap-1">
              <Clock className="h-3 w-3" />
              {formatRelativeDate(lastUpdatedAt)}
            </span>
          )}
          <Button
            variant="ghost"
            size="sm"
            onClick={(e) => {
              e.stopPropagation();
              discoverNews();
            }}
            disabled={isDiscovering}
            className="h-8 px-2"
          >
            {isDiscovering ? (
              <Spinner className="h-4 w-4" />
            ) : (
              <RefreshCw className="h-4 w-4" />
            )}
          </Button>
          <div className="text-secondary">
            {isExpanded ? (
              <ChevronUp className="w-4 h-4" />
            ) : (
              <ChevronDown className="w-4 h-4" />
            )}
          </div>
        </div>
      </button>
      {isExpanded && (
        <CardContent className="pt-0 pb-4">
          {error && (
            <div className="mb-3 p-2 rounded-md bg-warning/10 border border-warning/20 flex items-center gap-2 text-warning text-xs">
              <AlertCircle className="h-3.5 w-3.5 flex-shrink-0" />
              <span>{error}</span>
            </div>
          )}
          <div className="space-y-3">
            {articles.map((article) => (
              <ArticleCard key={article.id} article={article} />
            ))}
          </div>
        </CardContent>
      )}
    </Card>
  );
}

interface ArticleCardProps {
  article: NewsArticle;
}

function ArticleCard({ article }: ArticleCardProps) {
  const [isExpanded, setIsExpanded] = useState(false);

  const formattedDate = article.published_date
    ? formatRelativeDate(article.published_date, true)
    : null;

  const hasSummary = article.summary && article.summary.length > 0;
  const isLongSummary = article.summary && article.summary.length > 150;

  return (
    <div className="p-3 rounded-lg bg-elevated/50 hover:bg-elevated transition-colors">
      <div className="flex items-start justify-between gap-2">
        <div className="min-w-0 flex-1">
          <a
            href={article.url}
            target="_blank"
            rel="noopener noreferrer"
            className="text-sm font-medium text-primary hover:text-accent transition-colors"
          >
            {article.title}
          </a>
          {formattedDate && (
            <div className="flex items-center gap-1 text-xs text-muted mt-1">
              <Calendar className="h-3 w-3" />
              {formattedDate}
            </div>
          )}
        </div>
        <a
          href={article.url}
          target="_blank"
          rel="noopener noreferrer"
          className="text-secondary hover:text-accent transition-colors flex-shrink-0"
        >
          <ExternalLink className="h-4 w-4" />
        </a>
      </div>
      {hasSummary && (
        <div className="mt-2">
          <p className={`text-xs text-secondary leading-relaxed ${!isExpanded && isLongSummary ? 'line-clamp-2' : ''}`}>
            {article.summary}
          </p>
          {isLongSummary && (
            <button
              onClick={() => setIsExpanded(!isExpanded)}
              className="text-xs text-accent hover:underline mt-1 flex items-center gap-1 cursor-pointer"
            >
              {isExpanded ? (
                <>
                  <ChevronUp className="h-3 w-3" />
                  Show less
                </>
              ) : (
                <>
                  <ChevronDown className="h-3 w-3" />
                  Show more
                </>
              )}
            </button>
          )}
        </div>
      )}
    </div>
  );
}

function formatRelativeDate(dateString: string, verbose = false): string {
  const date = new Date(dateString);
  const now = new Date();
  const diffDays = Math.floor((now.getTime() - date.getTime()) / (1000 * 60 * 60 * 24));

  if (diffDays === 0) return 'Today';
  if (diffDays === 1) return 'Yesterday';
  if (diffDays < 7) return `${diffDays} days ago`;
  if (diffDays < 30) return `${Math.floor(diffDays / 7)} weeks ago`;

  if (verbose) {
    return date.toLocaleDateString('en-US', {
      year: 'numeric',
      month: 'short',
      day: 'numeric',
    });
  }
  return date.toLocaleDateString();
}
