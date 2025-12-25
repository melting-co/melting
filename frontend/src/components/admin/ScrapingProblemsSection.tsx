import { useState, useEffect, useCallback } from 'react';
import { AlertTriangle, FileX, ChevronDown, ChevronUp, ExternalLink } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Spinner } from '@/components/ui/spinner';
import { useAuthenticatedFetch } from '@/hooks/useAuthenticatedFetch';
import { API_ENDPOINTS } from '@/lib/constants';

interface ScrapingCompany {
  id: string;
  name: string;
  domain: string;
  website: string | null;
  career_page_url: string | null;
  job_scrape_status: string;
  job_scrape_attempts: number;
  last_job_scrape_at: string | null;
  job_scrape_error: string | null;
}

interface ScrapingProblemsData {
  failed: {
    companies: ScrapingCompany[];
    total: number;
  };
  no_jobs: {
    companies: ScrapingCompany[];
    total: number;
  };
}

type TabType = 'failed' | 'no_jobs';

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

function CompanyRow({ company }: { company: ScrapingCompany }) {
  const [expanded, setExpanded] = useState(false);

  return (
    <>
      <tr className="hover:bg-muted/30">
        <td className="px-6 py-4">
          <div>
            <div className="font-medium text-foreground">{company.name}</div>
            <div className="text-sm text-muted-foreground">{company.domain}</div>
          </div>
        </td>
        <td className="px-6 py-4 text-sm">
          {company.career_page_url ? (
            <a
              href={company.career_page_url}
              target="_blank"
              rel="noopener noreferrer"
              className="text-primary hover:underline flex items-center gap-1"
            >
              View <ExternalLink className="h-3 w-3" />
            </a>
          ) : (
            <span className="text-muted-foreground">None</span>
          )}
        </td>
        <td className="px-6 py-4 text-sm text-muted-foreground">
          {company.job_scrape_attempts}
        </td>
        <td className="px-6 py-4 text-sm text-muted-foreground">
          {formatDate(company.last_job_scrape_at)}
        </td>
        <td className="px-6 py-4 text-right">
          {company.job_scrape_error && (
            <Button
              variant="ghost"
              size="sm"
              onClick={() => setExpanded(!expanded)}
              className="gap-1"
            >
              Error
              {expanded ? <ChevronUp className="h-4 w-4" /> : <ChevronDown className="h-4 w-4" />}
            </Button>
          )}
        </td>
      </tr>
      {expanded && company.job_scrape_error && (
        <tr className="bg-muted/20">
          <td colSpan={5} className="px-6 py-4">
            <div className="text-sm text-destructive font-mono bg-destructive/10 p-3 rounded">
              {company.job_scrape_error}
            </div>
          </td>
        </tr>
      )}
    </>
  );
}

export function ScrapingProblemsSection() {
  const [activeTab, setActiveTab] = useState<TabType>('failed');
  const [data, setData] = useState<ScrapingProblemsData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const authenticatedFetch = useAuthenticatedFetch();

  const fetchData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const response = await authenticatedFetch(API_ENDPOINTS.ADMIN.SCRAPING_PROBLEMS);
      const result = await response.json();
      if (result.status === 'success') {
        setData(result.data);
      } else {
        setError(result.message || 'Failed to fetch scraping problems');
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to fetch scraping problems');
    } finally {
      setLoading(false);
    }
  }, [authenticatedFetch]);

  useEffect(() => {
    fetchData();
  }, [fetchData]);

  const companies = data ? data[activeTab].companies : [];
  const failedCount = data?.failed.total ?? 0;
  const noJobsCount = data?.no_jobs.total ?? 0;

  return (
    <div className="bg-card rounded-lg border border-border overflow-hidden">
      <div className="px-6 py-4 border-b border-border flex items-center justify-between">
        <div>
          <h2 className="text-lg font-semibold flex items-center gap-2">
            Scraping Problems
            {(failedCount > 0 || noJobsCount > 0) && (
              <span className="text-xs bg-yellow-100 text-yellow-800 dark:bg-yellow-900/30 dark:text-yellow-400 px-2 py-0.5 rounded-full">
                {failedCount + noJobsCount} total
              </span>
            )}
          </h2>
          <p className="text-sm text-muted-foreground">
            Companies with failed scrapes or no jobs found
          </p>
        </div>
        <div className="flex gap-1">
          <Button
            variant={activeTab === 'failed' ? 'secondary' : 'ghost'}
            size="sm"
            onClick={() => setActiveTab('failed')}
            className="gap-1"
          >
            <AlertTriangle className="h-4 w-4" />
            Failed ({failedCount})
          </Button>
          <Button
            variant={activeTab === 'no_jobs' ? 'secondary' : 'ghost'}
            size="sm"
            onClick={() => setActiveTab('no_jobs')}
            className="gap-1"
          >
            <FileX className="h-4 w-4" />
            No Jobs ({noJobsCount})
          </Button>
        </div>
      </div>

      {loading && (
        <div className="flex justify-center py-12">
          <Spinner size="lg" />
        </div>
      )}

      {error && (
        <div className="bg-destructive/10 text-destructive px-6 py-4">{error}</div>
      )}

      {!loading && !error && companies.length === 0 && (
        <div className="text-center py-12 text-muted-foreground">
          No companies with {activeTab === 'failed' ? 'failed scrapes' : 'no jobs found'}
        </div>
      )}

      {!loading && !error && companies.length > 0 && (
        <div className="overflow-x-auto">
          <table className="w-full">
            <thead className="bg-muted/50">
              <tr>
                <th className="px-6 py-3 text-left text-xs font-medium text-muted-foreground uppercase tracking-wider">
                  Company
                </th>
                <th className="px-6 py-3 text-left text-xs font-medium text-muted-foreground uppercase tracking-wider">
                  Career Page
                </th>
                <th className="px-6 py-3 text-left text-xs font-medium text-muted-foreground uppercase tracking-wider">
                  Attempts
                </th>
                <th className="px-6 py-3 text-left text-xs font-medium text-muted-foreground uppercase tracking-wider">
                  Last Attempt
                </th>
                <th className="px-6 py-3 text-right text-xs font-medium text-muted-foreground uppercase tracking-wider">
                  Details
                </th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {companies.map((company) => (
                <CompanyRow key={company.id} company={company} />
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
