import { useParams, Link, useSearchParams } from 'react-router-dom';
import { ArrowLeft, Globe, Linkedin, Loader2, AlertCircle, Building2 } from 'lucide-react';
import { Tabs, TabsList, TabsTrigger, TabsContent } from '@/components/ui';
import { useCompany, useCompanyJobs, useCompanyContacts, useCompanyOutreach } from '@/hooks';
import { OverviewTab, JobsTab, ContactsTab, OutreachTab, ResearchTab, NewsTab } from '@/components/company';

export function CompanyPage() {
  const { companyId } = useParams();
  const [searchParams, setSearchParams] = useSearchParams();
  const activeTab = searchParams.get('tab') || 'overview';

  const handleTabChange = (value: string) => {
    setSearchParams({ tab: value });
  };

  // Fetch company data from API
  const { company, isLoading: companyLoading, error: companyError } = useCompany(companyId);
  const { jobs, isLoading: jobsLoading, refetch: refetchJobs } = useCompanyJobs(companyId);
  const { contacts, isLoading: contactsLoading, refetch: refetchContacts } = useCompanyContacts(companyId);
  const companyOutreach = useCompanyOutreach(companyId!);

  // Get counts for tab badges (use fetched data counts)
  const jobCount = jobsLoading ? '...' : jobs.length;
  const contactCount = contactsLoading ? '...' : contacts.length;

  // Loading state
  if (companyLoading) {
    return (
      <div className="max-w-4xl mx-auto px-6 py-8 flex items-center justify-center min-h-[400px]">
        <Loader2 className="h-6 w-6 animate-spin text-muted" />
      </div>
    );
  }

  // Error state
  if (companyError || !company) {
    return (
      <div className="max-w-4xl mx-auto px-6 py-8">
        <div className="flex items-center gap-2 text-error mb-4">
          <AlertCircle className="h-5 w-5" />
          <p className="text-secondary">{companyError || 'Company not found'}</p>
        </div>
        <Link to="/" className="text-accent hover:text-accent-hover text-sm mt-2 inline-block">
          Back to Dashboard
        </Link>
      </div>
    );
  }

  return (
    <div className="max-w-4xl mx-auto px-6 py-8">
      {/* Breadcrumb */}
      <Link
        to="/"
        className="inline-flex items-center gap-1 text-sm text-secondary hover:text-primary transition-colors mb-6"
      >
        <ArrowLeft className="h-4 w-4" />
        Dashboard
      </Link>

      {/* Company Header */}
      <div className="mb-6">
        <div className="flex items-start gap-4">
          {/* Logo */}
          <div className="flex-shrink-0 w-16 h-16 rounded-lg bg-elevated flex items-center justify-center">
            {company.logo_url ? (
              <img
                src={company.logo_url}
                alt={company.name}
                className="w-12 h-12 rounded object-contain"
              />
            ) : (
              <Building2 className="w-8 h-8 text-secondary" />
            )}
          </div>

          {/* Company info */}
          <div className="flex-1">
            <h1 className="text-2xl font-semibold text-primary">{company.name}</h1>
            <div className="flex items-center gap-3 mt-1.5">
              <a
                href={`https://${company.domain}`}
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex items-center gap-1.5 text-sm text-accent hover:text-accent-hover transition-colors"
              >
                <Globe className="h-3.5 w-3.5" />
                {company.domain}
              </a>
              {company.linkedin_url && (
                <a
                  href={company.linkedin_url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="inline-flex items-center gap-1.5 text-sm text-accent hover:text-accent-hover transition-colors"
                >
                  <Linkedin className="h-3.5 w-3.5" />
                  LinkedIn
                </a>
              )}
            </div>
            <p className="text-secondary text-sm mt-1.5">
              {company.industry && company.industry}
              {company.industry && company.location && ' · '}
              {company.location && company.location}
              {(company.industry || company.location) && company.employee_count && ' · '}
              {company.employee_count && `${company.employee_count.toLocaleString()} employees`}
            </p>
            {company.funding_stage && (
              <p className="text-muted text-sm mt-1">
                {company.funding_stage}
                {company.total_funding && ` · $${(company.total_funding / 1e9).toFixed(1)}B total funding`}
                {company.founded_year && ` · Founded ${company.founded_year}`}
              </p>
            )}
          </div>
        </div>
      </div>

      {/* Tabs */}
      <Tabs value={activeTab} onValueChange={handleTabChange}>
        <TabsList>
          <TabsTrigger value="overview">Overview</TabsTrigger>
          <TabsTrigger value="jobs">
            Jobs <span className="ml-1 text-muted">{jobCount}</span>
          </TabsTrigger>
          <TabsTrigger value="contacts">
            Contacts <span className="ml-1 text-muted">{contactCount}</span>
          </TabsTrigger>
          <TabsTrigger value="outreach">Outreach</TabsTrigger>
          <TabsTrigger value="news">News</TabsTrigger>
          <TabsTrigger value="research">Research</TabsTrigger>
        </TabsList>

        <TabsContent value="overview">
          <OverviewTab
            company={company}
            companyId={companyId!}
            jobs={jobs}
            contacts={contacts}
            pendingDrafts={companyOutreach.pendingDrafts}
            onRefreshJobs={refetchJobs}
            onRefreshContacts={refetchContacts}
          />
        </TabsContent>

        <TabsContent value="jobs">
          <JobsTab
            companyId={companyId!}
            jobs={jobs}
            isLoading={jobsLoading}
            onRefresh={refetchJobs}
            lastJobsScrapeAt={company.last_jobs_scrape_at}
          />
        </TabsContent>

        <TabsContent value="contacts">
          <ContactsTab companyId={companyId!} contacts={contacts} isLoading={contactsLoading} onRefresh={refetchContacts} lastSearchedAt={company.last_contacts_search_at} />
        </TabsContent>

        <TabsContent value="outreach">
          <OutreachTab companyId={companyId!} companyOutreach={companyOutreach} />
        </TabsContent>

        <TabsContent value="news">
          <NewsTab
            companyId={companyId!}
            newsStatus={company.news_status}
            blogUrl={company.blog_url}
          />
        </TabsContent>

        <TabsContent value="research">
          <ResearchTab companyId={companyId!} companyName={company.name} />
        </TabsContent>
      </Tabs>
    </div>
  );
}
