import { useParams, Link, useSearchParams } from 'react-router-dom';
import { ArrowLeft, Globe, Linkedin } from 'lucide-react';
import { Tabs, TabsList, TabsTrigger, TabsContent } from '@/components/ui';
import { mockTrackedCompanies } from '@/mocks';
import { mockTrackedJobs } from '@/mocks/jobs';
import { mockTrackedContacts } from '@/mocks/contacts';
import { OverviewTab, JobsTab, ContactsTab, OutreachTab, ResearchTab } from '@/components/company';

export function CompanyPage() {
  const { companyId } = useParams();
  const [searchParams] = useSearchParams();
  const defaultTab = searchParams.get('tab') || 'overview';

  const company = mockTrackedCompanies.find((c) => c.id === companyId);

  // Get counts for tab badges
  const jobCount = mockTrackedJobs.filter((j) => j.company_id === companyId).length + 20; // +20 for demo "all jobs"
  const contactCount = mockTrackedContacts.filter((c) => c.company_id === companyId).length + 150; // +150 for demo "all contacts"

  if (!company) {
    return (
      <div className="max-w-4xl mx-auto px-6 py-8">
        <p className="text-secondary">Company not found</p>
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
        <div className="flex items-center gap-3">
          <h1 className="text-2xl font-semibold text-primary">{company.name}</h1>
          <div className="flex items-center gap-2">
            <a
              href={`https://${company.domain}`}
              target="_blank"
              rel="noopener noreferrer"
              className="p-1.5 rounded-md text-muted hover:text-primary hover:bg-elevated transition-colors"
              title="Website"
            >
              <Globe className="h-4 w-4" />
            </a>
            {company.linkedin_url && (
              <a
                href={company.linkedin_url}
                target="_blank"
                rel="noopener noreferrer"
                className="p-1.5 rounded-md text-muted hover:text-primary hover:bg-elevated transition-colors"
                title="LinkedIn"
              >
                <Linkedin className="h-4 w-4" />
              </a>
            )}
          </div>
        </div>
        <p className="text-secondary mt-1">
          {company.domain}
          {company.industry && ` · ${company.industry}`}
          {company.location && ` · ${company.location}`}
          {company.employee_count && ` · ${company.employee_count.toLocaleString()} employees`}
        </p>
        {company.funding_stage && (
          <p className="text-muted text-sm mt-1">
            {company.funding_stage}
            {company.total_funding && ` · $${(company.total_funding / 1e9).toFixed(1)}B total funding`}
            {company.founded_year && ` · Founded ${company.founded_year}`}
          </p>
        )}
      </div>

      {/* Tabs */}
      <Tabs defaultValue={defaultTab}>
        <TabsList>
          <TabsTrigger value="overview">Overview</TabsTrigger>
          <TabsTrigger value="jobs">
            Jobs <span className="ml-1 text-muted">{jobCount}</span>
          </TabsTrigger>
          <TabsTrigger value="contacts">
            Contacts <span className="ml-1 text-muted">{contactCount}</span>
          </TabsTrigger>
          <TabsTrigger value="outreach">Outreach</TabsTrigger>
          <TabsTrigger value="research">Research</TabsTrigger>
        </TabsList>

        <TabsContent value="overview">
          <OverviewTab company={company} companyId={companyId!} />
        </TabsContent>

        <TabsContent value="jobs">
          <JobsTab companyId={companyId!} />
        </TabsContent>

        <TabsContent value="contacts">
          <ContactsTab companyId={companyId!} />
        </TabsContent>

        <TabsContent value="outreach">
          <OutreachTab companyId={companyId!} />
        </TabsContent>

        <TabsContent value="research">
          <ResearchTab companyId={companyId!} />
        </TabsContent>
      </Tabs>
    </div>
  );
}
