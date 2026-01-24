/**
 * Hooks for fetching company data from the API.
 *
 * - useCompany: Fetch company by ID
 * - useCompanyJobs: Fetch jobs for a company
 * - useCompanyContacts: Fetch contacts for a company
 */

import { useState, useEffect, useCallback } from 'react';
import { useAuthenticatedFetch } from './useAuthenticatedFetch';
import { API_ENDPOINTS } from '@/lib/constants';
import type { Company, Job, Contact, NewsArticle } from '@/types';

// =============================================================================
// Backend Response Types
// =============================================================================

interface BackendCompany {
  id: string;
  name: string;
  domain: string | null;
  website: string | null;
  career_page_url: string | null;
  logo_url: string | null;
  description: string | null;
  industry: string | null;
  company_size: string | null;
  location: string | null;
  enrichment: Record<string, unknown> | null;
  last_contact_search_at: string | null;
  last_jobs_scrape_at: string | null;
  jobs_scrape_status: string | null;
  news_status: string | null;
  news_error: string | null;
  blog_url: string | null;
  news_updated_at: string | null;
  created_at: string;
  updated_at: string;
}

interface BackendNewsArticle {
  id: string;
  company_id: string;
  article_url: string;
  headline: string | null;
  published_date: string | null;
  tldr: string | null;
  discovered_at: string;
}

interface BackendJob {
  id: string;
  company_id: string;
  title: string;
  location: string | null;
  department: string | null;
  seniority: string | null;
  employment_type: string | null;
  remote_policy: string | null;
  salary_min: number | null;
  salary_max: number | null;
  salary_currency: string | null;
  application_url: string;
  source: string | null;
  external_id: string | null;
  is_active: boolean | null;
  posted_at: string | null;
  discovered_at: string | null;
  enrichment: Record<string, unknown> | null;
  enrichment_status: string | null;
  enriched_at: string | null;
  created_at: string;
  updated_at: string;
}

interface BackendContact {
  id: string;
  company_id: string;
  first_name: string | null;
  last_name: string | null;
  email: string | null;
  linkedin_url: string | null;
  title: string | null;
  department: string | null;
  seniority: string | null;
  created_at: string;
  updated_at: string;
}

interface ApiResponse<T> {
  status: 'success' | 'failed';
  data?: T;
  message?: string;
}

// =============================================================================
// Transform Functions
// =============================================================================

function transformCompany(backend: BackendCompany): Company {
  const enrichment = backend.enrichment as Record<string, unknown> | null;

  return {
    id: backend.id,
    name: backend.name,
    domain: backend.domain ?? '',
    description: backend.description ?? undefined,
    industry: backend.industry ?? undefined,
    location: backend.location ?? undefined,
    employee_count: (enrichment?.employees as number) ?? undefined,
    founded_year: undefined,
    funding_stage: (enrichment?.funding_stage as string) ?? undefined,
    total_funding: (enrichment?.funding_total as number) ?? undefined,
    linkedin_url: (enrichment?.linkedin_url as string) ?? undefined,
    careers_page_url: backend.career_page_url ?? undefined,
    logo_url: backend.logo_url ?? undefined,
    last_contacts_search_at: backend.last_contact_search_at ?? undefined,
    last_jobs_scrape_at: backend.last_jobs_scrape_at ?? undefined,
    jobs_scrape_status: (backend.jobs_scrape_status as Company['jobs_scrape_status']) ?? undefined,
    news_status: (backend.news_status as Company['news_status']) ?? undefined,
    news_error: backend.news_error ?? undefined,
    blog_url: backend.blog_url ?? undefined,
    news_updated_at: backend.news_updated_at ?? undefined,
    created_at: backend.created_at,
    updated_at: backend.updated_at,
  };
}

function transformNewsArticle(backend: BackendNewsArticle): NewsArticle {
  return {
    id: backend.id,
    company_id: backend.company_id,
    article_url: backend.article_url,
    headline: backend.headline ?? undefined,
    published_date: backend.published_date ?? undefined,
    tldr: backend.tldr ?? undefined,
    discovered_at: backend.discovered_at,
  };
}

function transformJob(backend: BackendJob): Job {
  return {
    id: backend.id,
    company_id: backend.company_id,
    title: backend.title,
    location: backend.location ?? undefined,
    department: backend.department ?? undefined,
    seniority: backend.seniority ?? undefined,
    employment_type: (backend.employment_type as Job['employment_type']) ?? undefined,
    remote_policy: (backend.remote_policy as Job['remote_policy']) ?? undefined,
    salary_min: backend.salary_min ?? undefined,
    salary_max: backend.salary_max ?? undefined,
    salary_currency: backend.salary_currency ?? 'USD',
    application_url: backend.application_url,
    source: backend.source ?? undefined,
    external_id: backend.external_id ?? undefined,
    is_active: backend.is_active ?? true,
    posted_at: backend.posted_at ?? undefined,
    discovered_at: backend.discovered_at ?? undefined,
    enrichment: backend.enrichment as Job['enrichment'],
    enrichment_status: (backend.enrichment_status as Job['enrichment_status']) ?? undefined,
    enriched_at: backend.enriched_at ?? undefined,
    created_at: backend.created_at,
    updated_at: backend.updated_at,
  };
}

function transformContact(backend: BackendContact): Contact {
  return {
    id: backend.id,
    company_id: backend.company_id,
    first_name: backend.first_name ?? '',
    last_name: backend.last_name ?? '',
    email: backend.email ?? undefined,
    linkedin_url: backend.linkedin_url ?? undefined,
    title: backend.title ?? undefined,
    department: backend.department ?? undefined,
    seniority: backend.seniority ?? undefined,
    phone: undefined,
    location: undefined,
    created_at: backend.created_at,
    updated_at: backend.updated_at,
  };
}

// =============================================================================
// useCompany Hook
// =============================================================================

interface UseCompanyResult {
  company: Company | null;
  isLoading: boolean;
  error: string | null;
  refetch: () => Promise<void>;
}

export function useCompany(companyId: string | undefined): UseCompanyResult {
  const [company, setCompany] = useState<Company | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const authenticatedFetch = useAuthenticatedFetch();

  const fetchCompany = useCallback(async () => {
    if (!companyId) {
      setCompany(null);
      setIsLoading(false);
      return;
    }

    setIsLoading(true);
    setError(null);

    try {
      const response = await authenticatedFetch<ApiResponse<BackendCompany>>(
        API_ENDPOINTS.COMPANIES.GET(companyId)
      );

      if (response.status === 'success' && response.data) {
        setCompany(transformCompany(response.data));
      } else {
        setError(response.message ?? 'Failed to fetch company');
        setCompany(null);
      }
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Failed to fetch company';
      setError(message);
      setCompany(null);
    } finally {
      setIsLoading(false);
    }
  }, [companyId, authenticatedFetch]);

  useEffect(() => {
    fetchCompany();
  }, [fetchCompany]);

  return {
    company,
    isLoading,
    error,
    refetch: fetchCompany,
  };
}

// =============================================================================
// useCompanyJobs Hook
// =============================================================================

interface UseCompanyJobsResult {
  jobs: Job[];
  isLoading: boolean;
  error: string | null;
  refetch: () => Promise<void>;
}

export function useCompanyJobs(companyId: string | undefined): UseCompanyJobsResult {
  const [jobs, setJobs] = useState<Job[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const authenticatedFetch = useAuthenticatedFetch();

  const fetchJobs = useCallback(async () => {
    if (!companyId) {
      setJobs([]);
      setIsLoading(false);
      return;
    }

    setIsLoading(true);
    setError(null);

    try {
      const response = await authenticatedFetch<ApiResponse<BackendJob[]>>(
        API_ENDPOINTS.COMPANIES.JOBS(companyId)
      );

      if (response.status === 'success' && response.data) {
        setJobs(response.data.map(transformJob));
      } else {
        setError(response.message ?? 'Failed to fetch jobs');
        setJobs([]);
      }
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Failed to fetch jobs';
      setError(message);
      setJobs([]);
    } finally {
      setIsLoading(false);
    }
  }, [companyId, authenticatedFetch]);

  useEffect(() => {
    fetchJobs();
  }, [fetchJobs]);

  return {
    jobs,
    isLoading,
    error,
    refetch: fetchJobs,
  };
}

// =============================================================================
// useCompanyContacts Hook
// =============================================================================

interface UseCompanyContactsResult {
  contacts: Contact[];
  isLoading: boolean;
  error: string | null;
  refetch: () => Promise<void>;
}

export function useCompanyContacts(companyId: string | undefined): UseCompanyContactsResult {
  const [contacts, setContacts] = useState<Contact[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const authenticatedFetch = useAuthenticatedFetch();

  const fetchContacts = useCallback(async () => {
    if (!companyId) {
      setContacts([]);
      setIsLoading(false);
      return;
    }

    setIsLoading(true);
    setError(null);

    try {
      const response = await authenticatedFetch<ApiResponse<BackendContact[]>>(
        `${API_ENDPOINTS.COMPANIES.CONTACTS(companyId)}?limit=2000`
      );

      if (response.status === 'success' && response.data) {
        setContacts(response.data.map(transformContact));
      } else {
        setError(response.message ?? 'Failed to fetch contacts');
        setContacts([]);
      }
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Failed to fetch contacts';
      setError(message);
      setContacts([]);
    } finally {
      setIsLoading(false);
    }
  }, [companyId, authenticatedFetch]);

  useEffect(() => {
    fetchContacts();
  }, [fetchContacts]);

  return {
    contacts,
    isLoading,
    error,
    refetch: fetchContacts,
  };
}

// =============================================================================
// useCompanyNews Hook
// =============================================================================

interface UseCompanyNewsResult {
  news: NewsArticle[];
  isLoading: boolean;
  error: string | null;
  isDiscovering: boolean;
  refetch: () => Promise<void>;
  discoverNews: () => Promise<void>;
}

export function useCompanyNews(companyId: string | undefined): UseCompanyNewsResult {
  const [news, setNews] = useState<NewsArticle[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [isDiscovering, setIsDiscovering] = useState(false);
  const authenticatedFetch = useAuthenticatedFetch();

  const fetchNews = useCallback(async () => {
    if (!companyId) {
      setNews([]);
      setIsLoading(false);
      return;
    }

    setIsLoading(true);
    setError(null);

    try {
      const response = await authenticatedFetch<ApiResponse<BackendNewsArticle[]>>(
        `${API_ENDPOINTS.COMPANIES.NEWS(companyId)}?limit=50`
      );

      if (response.status === 'success' && response.data) {
        setNews(response.data.map(transformNewsArticle));
      } else {
        setError(response.message ?? 'Failed to fetch news');
        setNews([]);
      }
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Failed to fetch news';
      setError(message);
      setNews([]);
    } finally {
      setIsLoading(false);
    }
  }, [companyId, authenticatedFetch]);

  const discoverNews = useCallback(async () => {
    if (!companyId) return;

    setIsDiscovering(true);
    setError(null);

    try {
      const response = await authenticatedFetch<ApiResponse<{ status: string }>>(
        API_ENDPOINTS.COMPANIES.DISCOVER_NEWS(companyId),
        { method: 'POST' }
      );

      if (response.status !== 'success') {
        setError(response.message ?? 'Failed to start news discovery');
      }
      // SSE will handle updating when discovery completes
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Failed to start news discovery';
      setError(message);
      setIsDiscovering(false);
    }
  }, [companyId, authenticatedFetch]);

  // Subscribe to SSE for news discovery completion
  useEffect(() => {
    if (!companyId || !isDiscovering) return;

    const eventSource = new EventSource(
      `${API_ENDPOINTS.COMPANIES.NEWS_EVENTS(companyId)}`,
      { withCredentials: true }
    );

    eventSource.onmessage = (event) => {
      try {
        const data = JSON.parse(event.data);
        if (data.status === 'success' || data.status === 'failed') {
          setIsDiscovering(false);
          if (data.status === 'success') {
            fetchNews();
          } else if (data.error) {
            setError(data.error);
          }
          eventSource.close();
        }
      } catch {
        // Ignore parse errors from keepalive messages
      }
    };

    eventSource.onerror = () => {
      setIsDiscovering(false);
      eventSource.close();
    };

    return () => {
      eventSource.close();
    };
  }, [companyId, isDiscovering, fetchNews]);

  useEffect(() => {
    fetchNews();
  }, [fetchNews]);

  return {
    news,
    isLoading,
    error,
    isDiscovering,
    refetch: fetchNews,
    discoverNews,
  };
}
