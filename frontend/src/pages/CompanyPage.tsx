import { useParams, Link, useSearchParams } from 'react-router-dom';
import { motion } from 'framer-motion';
import { ArrowLeft, Globe, Linkedin, Loader2, AlertCircle, Briefcase, Users, FileText, Microscope } from 'lucide-react';
import { Tabs, TabsList, TabsTrigger, TabsContent } from '@/components/ui';
import { Button } from '@/components/ui';
import { useCompany, useCompanyJobs, useCompanyContacts, useCompanyOutreach } from '@/hooks';
import { JobsTab, ContactsTab, OutreachTab, ResearchTab, NewsTab } from '@/components/company';

// Generate a consistent color for company avatar based on name
function getAvatarColor(name: string): string {
  const colors = [
    'bg-emerald-500/15 text-emerald-400',
    'bg-orange-500/15 text-orange-400',
    'bg-blue-500/15 text-blue-400',
    'bg-purple-500/15 text-purple-400',
    'bg-pink-500/15 text-pink-400',
    'bg-cyan-500/15 text-cyan-400',
    'bg-amber-500/15 text-amber-400',
    'bg-rose-500/15 text-rose-400',
  ];
  const index = name.charCodeAt(0) % colors.length;
  return colors[index] ?? 'bg-slate-500/15 text-slate-400';
}

export function CompanyPage() {
  const { companyId } = useParams();
  const [searchParams, setSearchParams] = useSearchParams();
  const activeTab = searchParams.get('tab') || 'jobs';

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
      <div className="max-w-5xl mx-auto px-6 py-8 flex items-center justify-center min-h-[400px]">
        <Loader2 className="h-6 w-6 animate-spin text-muted-foreground" />
      </div>
    );
  }

  // Error state
  if (companyError || !company) {
    return (
      <div className="max-w-5xl mx-auto px-6 py-8">
        <div className="flex items-center gap-2 text-destructive mb-4">
          <AlertCircle className="h-5 w-5" />
          <p className="text-muted-foreground-foreground">{companyError || 'Company not found'}</p>
        </div>
        <Link to="/" className="text-foreground hover:underline text-sm mt-2 inline-block">
          Back to Dashboard
        </Link>
      </div>
    );
  }

  const initial = company.name.charAt(0).toUpperCase();
  const avatarColor = getAvatarColor(company.name);

  return (
    <div className="max-w-5xl mx-auto px-6 py-8">
      {/* Breadcrumb */}
      <Link
        to="/"
        className="inline-flex items-center gap-1 text-sm text-muted-foreground hover:text-foreground transition-colors mb-6"
      >
        <ArrowLeft className="h-4 w-4" />
        Dashboard
      </Link>

      {/* Company Header */}
      <motion.div
        initial={{ opacity: 0, y: -8 }}
        animate={{ opacity: 1, y: 0 }}
        className="mb-6"
      >
        {/* Logo + Name + Links row */}
        <div className="flex items-start gap-4 mb-4">
          {/* Avatar/Logo */}
          <div className={`w-14 h-14 rounded-xl flex items-center justify-center text-xl font-bold ${
            company.logo_url ? 'bg-card' : avatarColor
          }`}>
            {company.logo_url ? (
              <img
                src={company.logo_url}
                alt={company.name}
                className="w-10 h-10 rounded object-contain"
              />
            ) : (
              initial
            )}
          </div>

          {/* Company info */}
          <div className="flex-1">
            <h1 className="text-2xl font-bold text-foreground">{company.name}</h1>
            <div className="flex items-center gap-3 mt-1 flex-wrap">
              <a
                href={`https://${company.domain}`}
                target="_blank"
                rel="noopener noreferrer"
                className="text-sm text-accent flex items-center gap-1 hover:underline"
              >
                <Globe className="w-3.5 h-3.5" />
                {company.domain}
              </a>
              {company.linkedin_url && (
                <a
                  href={company.linkedin_url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="text-sm text-accent flex items-center gap-1 hover:underline"
                >
                  <Linkedin className="w-3.5 h-3.5" />
                  LinkedIn
                </a>
              )}
              <span className="text-sm text-muted-foreground">
                {company.industry && company.industry}
                {company.industry && company.location && ' · '}
                {company.location && company.location}
                {(company.industry || company.location) && company.employee_count && ' · '}
                {company.employee_count && `${company.employee_count.toLocaleString()} employees`}
              </span>
            </div>
            {company.funding_stage && (
              <p className="text-muted-foreground text-sm mt-1">
                {company.funding_stage}
                {company.total_funding && ` · $${(company.total_funding / 1e6).toFixed(0)}M total funding`}
                {company.founded_year && ` · Founded ${company.founded_year}`}
              </p>
            )}
          </div>
        </div>

        {/* Summary + Actions card */}
        <div className="glass-card p-5">
          {company.description && (
            <p className="text-sm text-muted-foreground-foreground leading-relaxed mb-4">
              {company.description}
            </p>
          )}
          <div className="flex items-center gap-2 flex-wrap">
            <Link to={`/companies/${companyId}?tab=jobs`}>
              <Button size="sm" variant="outline" className="text-xs h-8">
                <Briefcase className="w-3.5 h-3.5 mr-1.5" />
                Scan for Jobs
              </Button>
            </Link>
            <Link to={`/companies/${companyId}?tab=contacts`}>
              <Button size="sm" variant="outline" className="text-xs h-8">
                <Users className="w-3.5 h-3.5 mr-1.5" />
                Find Contacts
              </Button>
            </Link>
            <Link to={`/companies/${companyId}?tab=news`}>
              <Button size="sm" variant="outline" className="text-xs h-8">
                <FileText className="w-3.5 h-3.5 mr-1.5" />
                Discover News
              </Button>
            </Link>
            <Link to={`/companies/${companyId}?tab=research`}>
              <Button size="sm" variant="outline" className="text-xs h-8">
                <Microscope className="w-3.5 h-3.5 mr-1.5" />
                Research
              </Button>
            </Link>
          </div>
        </div>
      </motion.div>

      {/* Tabs */}
      <Tabs value={activeTab} onValueChange={handleTabChange}>
        <TabsList className="mb-6">
          <TabsTrigger value="jobs">
            Jobs <span className="ml-1 text-muted-foreground">{jobCount}</span>
          </TabsTrigger>
          <TabsTrigger value="contacts">
            Contacts <span className="ml-1 text-muted-foreground">{contactCount}</span>
          </TabsTrigger>
          <TabsTrigger value="outreach">Outreach</TabsTrigger>
          <TabsTrigger value="news">News</TabsTrigger>
          <TabsTrigger value="research">Research</TabsTrigger>
        </TabsList>

        <TabsContent value="jobs">
          <motion.div
            initial={{ opacity: 0, y: 8 }}
            animate={{ opacity: 1, y: 0 }}
          >
            <JobsTab
              companyId={companyId!}
              companyName={company.name}
              jobs={jobs}
              isLoading={jobsLoading}
              onRefresh={refetchJobs}
              lastJobsScrapeAt={company.last_jobs_scrape_at}
            />
          </motion.div>
        </TabsContent>

        <TabsContent value="contacts">
          <motion.div
            initial={{ opacity: 0, y: 8 }}
            animate={{ opacity: 1, y: 0 }}
          >
            <ContactsTab
              companyId={companyId!}
              contacts={contacts}
              isLoading={contactsLoading}
              onRefresh={() => {
                refetchContacts();
                companyOutreach.refetch(); // Also refresh outreach data after enrollment
              }}
              lastSearchedAt={company.last_contacts_search_at}
            />
          </motion.div>
        </TabsContent>

        <TabsContent value="outreach">
          <motion.div
            initial={{ opacity: 0, y: 8 }}
            animate={{ opacity: 1, y: 0 }}
          >
            <OutreachTab companyId={companyId!} companyOutreach={companyOutreach} />
          </motion.div>
        </TabsContent>

        <TabsContent value="news">
          <motion.div
            initial={{ opacity: 0, y: 8 }}
            animate={{ opacity: 1, y: 0 }}
          >
            <NewsTab
              companyId={companyId!}
              companyName={company.name}
              blogUrl={company.blog_url}
            />
          </motion.div>
        </TabsContent>

        <TabsContent value="research">
          <motion.div
            initial={{ opacity: 0, y: 8 }}
            animate={{ opacity: 1, y: 0 }}
          >
            <ResearchTab companyId={companyId!} companyName={company.name} />
          </motion.div>
        </TabsContent>
      </Tabs>
    </div>
  );
}
