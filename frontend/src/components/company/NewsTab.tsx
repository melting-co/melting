<<<<<<< HEAD
import { motion } from 'framer-motion';
import { ExternalLink, Loader2, AlertCircle, Newspaper, Sparkles, RefreshCw } from 'lucide-react';
=======
import { useState } from 'react';
import { motion } from 'framer-motion';
import { ExternalLink, Loader2, AlertCircle, Newspaper, Sparkles, RefreshCw, Bot, Copy, Check } from 'lucide-react';
>>>>>>> f2a7f1cbf94a1313096bb4ed369d4d6130cfee3f
import { Button } from '@/components/ui';
import { useCompanyNews } from '@/hooks';
import type { NewsArticle } from '@/types';

interface NewsTabProps {
  companyId: string;
  companyName: string;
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

function NewsArticleCard({ article, index }: {
  article: NewsArticle;
  index: number;
}) {
  // Extract source from URL domain if not provided
  const source = article.article_url ? new URL(article.article_url).hostname.replace('www.', '') : 'News';

  return (
    <motion.a
      href={article.article_url}
      target="_blank"
      rel="noopener noreferrer"
      initial={{ opacity: 0, y: 4 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ delay: index * 0.04 }}
      className="glass-card overflow-hidden hover:border-primary/30 transition-all group block"
    >
      <div className="p-5">
        <div className="flex items-start justify-between gap-4">
          <div className="flex-1">
            {/* Source + date row */}
            <div className="flex items-center gap-2 mb-1.5 flex-wrap">
              <span className="text-[11px] text-muted-foreground">{source}</span>
              {article.published_date && (
                <>
                  <span className="text-[11px] text-muted-foreground">·</span>
                  <span className="text-[11px] text-muted-foreground">{formatDate(article.published_date)}</span>
                </>
              )}
            </div>
            {/* Title */}
            <p className="text-sm font-medium text-foreground group-hover:text-primary transition-colors">
              {article.headline || 'Untitled Article'}
            </p>
          </div>
          <ExternalLink className="w-4 h-4 text-muted-foreground opacity-0 group-hover:opacity-100 transition-opacity shrink-0 mt-1" />
        </div>

        {/* TLDR section */}
        {article.tldr && (
          <div className="mt-3 p-3 rounded-md bg-secondary/50 border border-border/50">
            <p className="text-xs text-muted-foreground mb-1 font-medium flex items-center gap-1">
              <Sparkles className="w-3 h-3 text-primary" /> TLDR
            </p>
            <p className="text-sm text-secondary-foreground leading-relaxed">{article.tldr}</p>
          </div>
        )}
      </div>
    </motion.a>
  );
}

export function NewsTab({ companyId, companyName, blogUrl }: NewsTabProps) {
  const { news, isLoading, error, refetch } = useCompanyNews(companyId);
<<<<<<< HEAD
=======
  const [copied, setCopied] = useState(false);

  const suggestedPrompt = `What's the latest news on ${companyName}?`;

  const handleCopyPrompt = async () => {
    await navigator.clipboard.writeText(suggestedPrompt);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };
>>>>>>> f2a7f1cbf94a1313096bb4ed369d4d6130cfee3f

  if (isLoading) {
    return (
      <div className="glass-card p-12 text-center">
        <Loader2 className="h-6 w-6 animate-spin text-muted-foreground mx-auto mb-3" />
        <p className="text-muted-foreground text-sm">Loading news...</p>
      </div>
    );
  }

  if (error && news.length === 0) {
    return (
      <div className="glass-card p-12 text-center">
        <AlertCircle className="h-6 w-6 text-red-500 mx-auto mb-3" />
        <p className="text-foreground font-medium mb-2">Failed to load news</p>
        <p className="text-muted-foreground text-sm mb-4">{error}</p>
        <Button variant="secondary" onClick={refetch}>
          <RefreshCw className="h-4 w-4 mr-2" />
          Try Again
        </Button>
      </div>
    );
  }

  // Empty state - direct users to use AI assistant
  if (news.length === 0) {
    return (
<<<<<<< HEAD
      <div className="space-y-5">
        <div className="glass-card p-12 text-center">
          <Newspaper className="h-8 w-8 text-muted-foreground mx-auto mb-3" />
          <p className="text-foreground font-medium mb-2">No news yet</p>
          <p className="text-muted-foreground text-sm mb-4">
            Ask your AI assistant to find and summarize recent news for {companyName}.
          </p>
        </div>

        {/* AI tip */}
        <div className="rounded-lg border border-primary/20 bg-primary/5 p-5 flex items-start gap-3">
          <Sparkles className="w-5 h-5 text-primary shrink-0 mt-0.5" />
          <div>
            <p className="text-base text-foreground font-medium">Stay informed effortlessly</p>
            <p className="text-sm text-muted-foreground mt-1 leading-relaxed">
              Tell your AI assistant: <span className="text-primary">"What's the latest news on {companyName}?"</span>
              — Melting will find and summarize the most recent articles for you.
            </p>
          </div>
        </div>
=======
      <div className="glass-card p-12 text-center">
        <Newspaper className="h-8 w-8 text-muted-foreground mx-auto mb-3" />
        <p className="text-foreground font-medium mb-2">No news yet</p>
        <p className="text-secondary-foreground text-sm mb-4">
          Ask your AI assistant to find and summarize recent news. Results will be saved here.
        </p>
        <button
          onClick={handleCopyPrompt}
          className="inline-flex items-center gap-2 px-3 py-2 rounded-md bg-elevated hover:bg-muted border border-border transition-colors text-sm text-secondary-foreground cursor-pointer"
        >
          <Bot className="h-4 w-4 text-muted-foreground" />
          <span>"{suggestedPrompt}"</span>
          {copied ? (
            <Check className="h-4 w-4 text-green-500" />
          ) : (
            <Copy className="h-4 w-4 text-muted-foreground" />
          )}
        </button>
>>>>>>> f2a7f1cbf94a1313096bb4ed369d4d6130cfee3f
      </div>
    );
  }

  return (
    <div className="space-y-5">
      {/* Header */}
      <div className="flex items-center gap-3">
        <div className="w-10 h-10 rounded-lg bg-primary/10 flex items-center justify-center">
          <Newspaper className="w-5 h-5 text-primary" />
        </div>
        <div>
          <h3 className="text-base font-semibold text-foreground">News & Updates</h3>
          <p className="text-xs text-muted-foreground">
            {news.length} article{news.length !== 1 ? 's' : ''} · AI-curated TLDR summaries
            {blogUrl && (
              <>
                {' · '}
                <a
                  href={blogUrl}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="text-accent hover:underline"
                >
                  View blog
                </a>
              </>
            )}
          </p>
        </div>
      </div>

      {/* News Articles */}
      <div className="space-y-3">
        {news.map((article, index) => (
          <NewsArticleCard
            key={article.id}
            article={article}
            index={index}
          />
        ))}
      </div>

      {/* AI tip */}
      <div className="rounded-lg border border-primary/20 bg-primary/5 p-5 flex items-start gap-3">
        <Sparkles className="w-5 h-5 text-primary shrink-0 mt-0.5" />
        <div>
          <p className="text-base text-foreground font-medium">Stay informed effortlessly</p>
          <p className="text-sm text-muted-foreground mt-1 leading-relaxed">
            Tell your AI assistant: <span className="text-primary">"What's the latest news on {companyName}?"</span>
            — Melting will find and summarize the most recent articles for you.
          </p>
        </div>
      </div>
    </div>
  );
}
