import { useState, useEffect, useCallback, useRef } from 'react';
import { useAuthenticatedFetch } from './useAuthenticatedFetch';
import { API_ENDPOINTS } from '@/lib/constants';
import type { NewsArticle, CompanyNewsResponse, NewsStatus } from '@/types/company';

interface UseCompanyNewsReturn {
  articles: NewsArticle[];
  blogUrl: string | null;
  newsStatus: NewsStatus;
  newsError: string | null;
  lastUpdatedAt: string | null;
  isLoading: boolean;
  isDiscovering: boolean;
  error: string | null;
  discoverNews: () => Promise<void>;
  refetch: () => Promise<void>;
}

export function useCompanyNews(companyId: string): UseCompanyNewsReturn {
  const [articles, setArticles] = useState<NewsArticle[]>([]);
  const [blogUrl, setBlogUrl] = useState<string | null>(null);
  const [newsStatus, setNewsStatus] = useState<NewsStatus>(null);
  const [newsError, setNewsError] = useState<string | null>(null);
  const [lastUpdatedAt, setLastUpdatedAt] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [isDiscovering, setIsDiscovering] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const authenticatedFetch = useAuthenticatedFetch();
  const eventSourceRef = useRef<EventSource | null>(null);

  const fetchNews = useCallback(async () => {
    setIsLoading(true);
    setError(null);

    try {
      const response = await authenticatedFetch(API_ENDPOINTS.COMPANIES.NEWS(companyId));

      if (!response.ok) {
        throw new Error('Failed to fetch news');
      }

      const data = await response.json();

      if (data.status === 'success' && data.data) {
        const newsData = data.data as CompanyNewsResponse;
        setArticles(newsData.articles || []);
        setBlogUrl(newsData.blog_url);
        setNewsStatus(newsData.news_status);
        setNewsError(newsData.news_error);
        setLastUpdatedAt(newsData.news_last_updated_at);

        // If discovery is in progress, subscribe to SSE
        if (newsData.news_status === 'processing') {
          setIsDiscovering(true);
          subscribeToNewsEvents();
        }
      }
    } catch (err) {
      const message = err instanceof Error ? err.message : 'An error occurred';
      setError(message);
    } finally {
      setIsLoading(false);
    }
  }, [companyId, authenticatedFetch]);

  const subscribeToNewsEvents = useCallback(() => {
    // Close existing connection
    if (eventSourceRef.current) {
      eventSourceRef.current.close();
    }

    const eventSource = new EventSource(API_ENDPOINTS.COMPANIES.NEWS_EVENTS(companyId));
    eventSourceRef.current = eventSource;

    eventSource.addEventListener('news_discovery', (event) => {
      try {
        const data = JSON.parse(event.data);
        if (data.status === 'completed') {
          setIsDiscovering(false);
          setNewsStatus('completed');
          // Refetch to get the articles
          fetchNews();
          eventSource.close();
        } else if (data.status === 'failed') {
          setIsDiscovering(false);
          setNewsStatus('failed');
          setNewsError(data.error || 'News discovery failed');
          eventSource.close();
        }
      } catch (e) {
        console.warn('Failed to parse SSE news_discovery event:', e);
      }
    });

    eventSource.onerror = () => {
      eventSource.close();
      eventSourceRef.current = null;
      // Don't show error - could just be connection timeout
    };
  }, [companyId, fetchNews]);

  const discoverNews = useCallback(async () => {
    setIsDiscovering(true);
    setError(null);
    setNewsError(null);

    try {
      const response = await authenticatedFetch(
        API_ENDPOINTS.COMPANIES.DISCOVER_NEWS(companyId),
        { method: 'POST' }
      );

      if (!response.ok) {
        throw new Error('Failed to start news discovery');
      }

      const data = await response.json();
      const discoveryStatus = data.data?.discovery_status;

      if (discoveryStatus === 'no_domain') {
        // Company has no domain - can't discover news
        setIsDiscovering(false);
        setError('Company has no domain configured for news discovery');
      } else if (discoveryStatus === 'cooldown') {
        setIsDiscovering(false);
        setError('News was recently discovered. Try again tomorrow.');
      } else if (discoveryStatus === 'queued' || discoveryStatus === 'in_progress') {
        // Either newly queued or already in progress - subscribe to SSE for completion
        subscribeToNewsEvents();
      } else {
        // Unexpected response - refetch to get current state
        setIsDiscovering(false);
        await fetchNews();
      }
    } catch (err) {
      setIsDiscovering(false);
      const message = err instanceof Error ? err.message : 'An error occurred';
      setError(message);
    }
  }, [companyId, authenticatedFetch, fetchNews, subscribeToNewsEvents]);

  const refetch = useCallback(async () => {
    await fetchNews();
  }, [fetchNews]);

  // Fetch news on mount and when companyId changes
  useEffect(() => {
    fetchNews();
  }, [fetchNews]);

  // Cleanup on unmount
  useEffect(() => {
    return () => {
      if (eventSourceRef.current) {
        eventSourceRef.current.close();
      }
    };
  }, []);

  return {
    articles,
    blogUrl,
    newsStatus,
    newsError,
    lastUpdatedAt,
    isLoading,
    isDiscovering,
    error,
    discoverNews,
    refetch,
  };
}
