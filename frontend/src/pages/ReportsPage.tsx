import { useState, useCallback } from 'react';
import {
  Building2,
  Briefcase,
  Calendar,
  ChevronDown,
  ChevronUp,
  Sparkles,
  Search,
  TrendingUp,
} from 'lucide-react';
import { Header } from '@/components/layout/Header';
import { Card, CardContent, CardHeader } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import { Spinner } from '@/components/ui/spinner';
import { useReports, type DailyReport } from '@/hooks/useReports';
import { useTrackedCompanies } from '@/hooks/useTrackedCompanies';
import { CompanyPreviewModal } from '@/components/reports/CompanyPreviewModal';

interface ReportsPageProps {
  onNavigate: (tab: 'dashboard' | 'settings' | 'admin' | 'reports' | 'profile' | 'my-hunt') => void;
  activeTab: 'dashboard' | 'settings' | 'admin' | 'reports' | 'profile' | 'my-hunt';
  isAdmin?: boolean;
}

function formatFullDate(dateStr: string): string {
  // Parse as local date to avoid UTC timezone shift
  // "2025-12-13" should display as Dec 13, not Dec 12
  const [year, month, day] = dateStr.split('-') as [string, string, string];
  const localDate = new Date(parseInt(year, 10), parseInt(month, 10) - 1, parseInt(day, 10));
  return localDate.toLocaleDateString('en-US', {
    weekday: 'long',
    year: 'numeric',
    month: 'long',
    day: 'numeric',
  });
}

interface CompanyRowProps {
  company: {
    company_id?: string;
    name: string;
    domain: string;
    sources: string[];
    logo_url?: string;
    jobs_count?: number;
    funding_amount?: string;
    funding_round?: string;
    event_date?: string;
  };
  onClick: () => void;
  isTracked: boolean;
}

function CompanyRow({ company, onClick, isTracked }: CompanyRowProps) {
  return (
    <button
      onClick={onClick}
      className="w-full flex items-center justify-between p-3 rounded-lg bg-muted/20 hover:bg-muted/40 border border-transparent hover:border-muted-foreground/10 transition-all duration-200 hover:shadow-md hover:shadow-black/20 text-left group cursor-pointer"
    >
      <div className="flex items-center gap-3 min-w-0">
        {company.logo_url ? (
          <img
            src={company.logo_url}
            alt={company.name}
            className="w-8 h-8 rounded-md object-contain bg-white shrink-0"
          />
        ) : (
          <div className="w-8 h-8 rounded-md bg-primary/10 flex items-center justify-center shrink-0">
            <Building2 className="h-4 w-4 text-primary" />
          </div>
        )}
        <div className="min-w-0">
          <div className="font-medium text-sm flex items-center gap-2">
            <span className="truncate">{company.name}</span>
            {isTracked && (
              <Badge variant="success" className="text-[10px] px-1.5 py-0">
                Tracked
              </Badge>
            )}
          </div>
          <div className="text-xs text-muted-foreground truncate">
            {company.domain}
          </div>
        </div>
      </div>
      <div className="flex items-center gap-3 shrink-0">
        {/* Funding info */}
        {company.funding_amount && (
          <span className="flex items-center gap-1 text-xs text-emerald-500">
            <TrendingUp className="h-3 w-3" />
            ${company.funding_amount}
            {company.funding_round && (
              <span className="text-muted-foreground">· {company.funding_round}</span>
            )}
          </span>
        )}
        {/* Jobs count */}
        {company.jobs_count !== undefined && company.jobs_count > 0 && (
          <span className="flex items-center gap-1 text-xs text-muted-foreground">
            <Briefcase className="h-3 w-3" />
            {company.jobs_count} {company.jobs_count === 1 ? 'job' : 'jobs'}
          </span>
        )}
        <ChevronDown className="h-4 w-4 text-muted-foreground opacity-0 group-hover:opacity-100 transition-opacity -rotate-90" />
      </div>
    </button>
  );
}

interface ReportCardProps {
  report: DailyReport;
  isTracked: (companyId: string) => boolean;
  onCompanyClick: (company: {
    company_id?: string;
    name: string;
    domain: string;
    sources: string[];
    logo_url?: string;
    jobs_count?: number;
    funding_amount?: string;
    funding_round?: string;
    event_date?: string;
  }) => void;
}

type FilterType = 'all' | 'has_jobs' | 'funded';

function ReportCard({ report, isTracked, onCompanyClick }: ReportCardProps) {
  const [expanded, setExpanded] = useState(false);
  const [searchQuery, setSearchQuery] = useState('');
  const [filter, setFilter] = useState<FilterType>('all');

  const filteredCompanies = report.companies
    .filter((company) => {
      // Apply filter
      if (filter === 'has_jobs' && (!company.jobs_count || company.jobs_count === 0)) return false;
      if (filter === 'funded' && !company.funding_amount) return false;
      return true;
    })
    .filter(
      (company) =>
        company.name.toLowerCase().includes(searchQuery.toLowerCase()) ||
        company.domain.toLowerCase().includes(searchQuery.toLowerCase())
    )
    .sort((a, b) => {
      // Sort by event_date (most recent first) when funded filter is active
      if (filter === 'funded' && a.event_date && b.event_date) {
        return new Date(b.event_date).getTime() - new Date(a.event_date).getTime();
      }
      return 0;
    });

  // Parse report date as local to avoid UTC shift
  const [year, month, day] = report.report_date.split('-') as [string, string, string];
  const reportDate = new Date(parseInt(year, 10), parseInt(month, 10) - 1, parseInt(day, 10));
  const isToday = reportDate.toDateString() === new Date().toDateString();

  return (
    <Card className="overflow-hidden">
      <CardHeader
        className="cursor-pointer hover:bg-muted/30 transition-colors"
        onClick={() => setExpanded(!expanded)}
      >
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div
              className={`p-2 rounded-lg ${isToday ? 'bg-primary/20' : 'bg-muted'}`}
            >
              <Calendar
                className={`h-5 w-5 ${isToday ? 'text-primary' : 'text-muted-foreground'}`}
              />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <span className="text-lg font-semibold">
                  {formatFullDate(report.report_date)}
                </span>
                {isToday && (
                  <Badge variant="default" className="text-xs">
                    Today
                  </Badge>
                )}
              </div>
            </div>
          </div>
          <div className="flex items-center gap-4">
            <div className="hidden sm:flex items-center gap-4 text-sm">
              <span className="flex items-center gap-1.5">
                <Building2 className="h-4 w-4 text-blue-500" />
                <span className="font-medium">{report.companies_scraped}</span>
                <span className="text-muted-foreground">companies</span>
              </span>
              <span className="flex items-center gap-1.5">
                <Briefcase className="h-4 w-4 text-orange-500" />
                <span className="font-medium">{report.jobs_discovered}</span>
                <span className="text-muted-foreground">jobs</span>
              </span>
            </div>
            {expanded ? (
              <ChevronUp className="h-5 w-5 text-muted-foreground" />
            ) : (
              <ChevronDown className="h-5 w-5 text-muted-foreground" />
            )}
          </div>
        </div>
      </CardHeader>

      {expanded && (
        <CardContent className="border-t border-border pt-4">
          {/* Companies Section */}
          {report.companies.length > 0 && (
            <div>
              <div className="flex items-center justify-between mb-3">
                <div className="flex items-center gap-3">
                  <h4 className="text-sm font-medium">
                    Companies ({filteredCompanies.length})
                  </h4>
                  {/* Filter Pills */}
                  <div className="flex items-center gap-1">
                    <button
                      onClick={(e) => { e.stopPropagation(); setFilter('all'); }}
                      className={`px-2 py-0.5 text-xs rounded-full transition-colors ${
                        filter === 'all'
                          ? 'bg-primary/20 text-primary'
                          : 'text-muted-foreground hover:text-foreground hover:bg-muted/50'
                      }`}
                    >
                      All
                    </button>
                    <button
                      onClick={(e) => { e.stopPropagation(); setFilter('has_jobs'); }}
                      className={`px-2 py-0.5 text-xs rounded-full transition-colors ${
                        filter === 'has_jobs'
                          ? 'bg-orange-500/20 text-orange-500'
                          : 'text-muted-foreground hover:text-foreground hover:bg-muted/50'
                      }`}
                    >
                      Hiring
                    </button>
                    <button
                      onClick={(e) => { e.stopPropagation(); setFilter('funded'); }}
                      className={`px-2 py-0.5 text-xs rounded-full transition-colors ${
                        filter === 'funded'
                          ? 'bg-emerald-500/20 text-emerald-500'
                          : 'text-muted-foreground hover:text-foreground hover:bg-muted/50'
                      }`}
                    >
                      Funded ({report.companies.filter(c => c.funding_amount).length})
                    </button>
                  </div>
                </div>

                {/* Search Input */}
                {report.companies.length > 5 && (
                  <div className="relative">
                    <Search className="absolute left-2.5 top-1/2 -translate-y-1/2 h-3.5 w-3.5 text-muted-foreground" />
                    <input
                      type="text"
                      placeholder="Search..."
                      value={searchQuery}
                      onChange={(e) => setSearchQuery(e.target.value)}
                      onClick={(e) => e.stopPropagation()}
                      className="h-8 pl-8 pr-3 text-sm rounded-md border border-border bg-background focus:outline-none focus:ring-2 focus:ring-primary/50 w-36"
                    />
                  </div>
                )}
              </div>

              <div className="grid gap-2 max-h-[400px] overflow-y-auto scrollbar-hide">
                {filteredCompanies.length > 0 ? (
                  filteredCompanies.map((company, idx) => (
                    <CompanyRow
                      key={company.company_id || idx}
                      company={company}
                      onClick={() => onCompanyClick(company)}
                      isTracked={
                        company.company_id
                          ? isTracked(company.company_id)
                          : false
                      }
                    />
                  ))
                ) : (
                  <div className="text-center py-8 text-muted-foreground text-sm">
                    No companies match your search
                  </div>
                )}
              </div>
            </div>
          )}

          {report.companies.length === 0 && (
            <div className="text-muted-foreground text-sm text-center py-8">
              No company details available for this report.
            </div>
          )}
        </CardContent>
      )}
    </Card>
  );
}

export function ReportsPage({
  onNavigate,
  activeTab,
  isAdmin = false,
}: ReportsPageProps) {
  const { data, isLoading, error, refetch } = useReports(7);
  const { isTracked, refetch: refetchTracked } = useTrackedCompanies();

  const [selectedCompany, setSelectedCompany] = useState<{
    company_id?: string;
    name: string;
    domain: string;
    sources: string[];
    logo_url?: string;
    jobs_count?: number;
    funding_amount?: string;
    funding_round?: string;
    event_date?: string;
  } | null>(null);

  const handleCompanyClick = useCallback(
    (company: {
      company_id?: string;
      name: string;
      domain: string;
      sources: string[];
      logo_url?: string;
      jobs_count?: number;
      funding_amount?: string;
      funding_round?: string;
      event_date?: string;
    }) => {
      setSelectedCompany(company);
    },
    []
  );

  const handleCloseModal = useCallback(() => {
    setSelectedCompany(null);
  }, []);

  const handleTrack = useCallback(() => {
    refetchTracked();
    refetch();
  }, [refetchTracked, refetch]);

  // Calculate totals for summary
  const totals = data?.reports.reduce(
    (acc, report) => ({
      companies: acc.companies + report.companies_scraped,
      jobs: acc.jobs + report.jobs_discovered,
    }),
    { companies: 0, jobs: 0 }
  ) || { companies: 0, jobs: 0 };

  return (
    <div className="min-h-screen bg-background">
      <Header onNavigate={onNavigate} activeTab={activeTab} isAdmin={isAdmin} />

      <main className="container mx-auto px-4 py-8 max-w-6xl">
        {/* Page Header */}
        <div className="mb-8">
          <div className="flex items-center gap-3 mb-2">
            <div className="p-2 rounded-lg bg-primary/10">
              <Sparkles className="h-6 w-6 text-primary" />
            </div>
            <div>
              <h1 className="text-2xl font-bold text-foreground">
                Daily Intelligence
              </h1>
              <p className="text-muted-foreground">
                Companies discovered from funding news and hiring signals
              </p>
            </div>
          </div>

          {/* Summary Stats */}
          {!isLoading && data && data.reports.length > 0 && (
            <div className="flex items-center gap-4 mt-4 text-sm">
              <span className="text-muted-foreground">Last 7 days:</span>
              <span className="flex items-center gap-1.5">
                <Building2 className="h-4 w-4 text-blue-500" />
                <span className="font-medium">{totals.companies}</span>
                <span className="text-muted-foreground">companies</span>
              </span>
              <span className="flex items-center gap-1.5">
                <Briefcase className="h-4 w-4 text-orange-500" />
                <span className="font-medium">{totals.jobs}</span>
                <span className="text-muted-foreground">jobs</span>
              </span>
            </div>
          )}
        </div>

        {/* Loading State */}
        {isLoading && (
          <div className="flex justify-center py-12">
            <Spinner size="lg" />
          </div>
        )}

        {/* Error State */}
        {error && (
          <div className="bg-destructive/10 text-destructive px-4 py-3 rounded-lg mb-6">
            {error}
          </div>
        )}

        {/* Reports List */}
        {!isLoading && data && data.reports.length > 0 && (
          <div className="space-y-4">
            {data.reports.map((report) => (
              <ReportCard
                key={report.id}
                report={report}
                isTracked={isTracked}
                onCompanyClick={handleCompanyClick}
              />
            ))}
          </div>
        )}

        {/* Empty State */}
        {!isLoading && data && data.reports.length === 0 && (
          <Card>
            <CardContent className="py-12 text-center">
              <div className="inline-flex items-center justify-center w-12 h-12 rounded-full bg-muted mb-4">
                <Calendar className="h-6 w-6 text-muted-foreground" />
              </div>
              <h3 className="text-lg font-medium mb-2">No reports yet</h3>
              <p className="text-muted-foreground">
                The daily intelligence pipeline runs at 6:00 AM. Check back
                tomorrow for your first report!
              </p>
            </CardContent>
          </Card>
        )}
      </main>

      {/* Company Preview Modal */}
      {selectedCompany && selectedCompany.company_id && (
        <CompanyPreviewModal
          open={!!selectedCompany}
          onClose={handleCloseModal}
          companyId={selectedCompany.company_id}
          companyName={selectedCompany.name}
          companyDomain={selectedCompany.domain}
          sources={selectedCompany.sources}
          onTrack={handleTrack}
          isTracked={isTracked(selectedCompany.company_id)}
        />
      )}
    </div>
  );
}
