import { useParams, Link, useSearchParams, useNavigate } from 'react-router-dom';
import { motion } from 'framer-motion';
import { ArrowLeft, Globe, Linkedin, Loader2, AlertCircle, Briefcase, Users, FileText, Microscope, Send, ExternalLink } from 'lucide-react';
import { Tabs, TabsContent } from '@/components/ui';
import { Button } from '@/components/ui';
import { useCompany, useCompanyJobs, useCompanyContacts, useCompanyOutreach } from '@/hooks';
import { JobsTab, ContactsTab, OutreachTab, ResearchTab, NewsTab } from '@/components/company';

// Generate a consistent color for company avatar based on name
function getAvatarColor(name: string): string {
  const colors = [
    'bg-emerald-500/25 text-emerald-600',
    'bg-orange-500/25 text-orange-600',
    'bg-blue-500/25 text-blue-600',
    'bg-purple-500/25 text-purple-600',
    'bg-pink-500/25 text-pink-600',
    'bg-cyan-500/25 text-cyan-600',
    'bg-amber-500/25 text-amber-600',
    'bg-rose-500/25 text-rose-600',
  ];
  const index = name.charCodeAt(0) % colors.length;
  return colors[index] ?? 'bg-slate-500/25 text-slate-500';
}

export function CompanyPage() {
  const { companyId } = useParams();
  const navigate = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();
  const activeTab = searchParams.get('tab') || 'jobs';

  const handleTabChange = (value: string) => {
    setSearchParams({ tab: value });
  };

  // Fetch company data from API
  const { company, isLoading: companyLoading, error: companyError, refetch: refetchCompany } = useCompany(companyId);
  const { jobs, isLoading: jobsLoading, refetch: refetchJobs } = useCompanyJobs(companyId);
  const { contacts, isLoading: contactsLoading, refetch: refetchContacts } = useCompanyContacts(companyId);
  const companyOutreach = useCompanyOutreach(companyId!);

  // Loading state
  if (companyLoading) {
    return (
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8 flex items-center justify-center min-h-[400px]">
        <Loader2 className="h-6 w-6 animate-spin text-muted-foreground" />
      </div>
    );
  }

  // Error state
  if (companyError || !company) {
    return (
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
        <div className="flex items-center gap-2 text-destructive mb-4">
          <AlertCircle className="h-5 w-5" />
          <p className="text-muted-foreground-foreground">{companyError || 'Company not found'}</p>
        </div>
        <button onClick={() => navigate(-1)} className="text-foreground hover:underline text-sm mt-2 inline-block">
          Go back
        </button>
      </div>
    );
  }

  const initial = company.name.charAt(0).toUpperCase();
  const avatarColor = getAvatarColor(company.name);

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-6 sm:py-8">
      {/* Breadcrumb */}
      <button
        onClick={() => navigate(-1)}
        className="inline-flex items-center gap-1 text-sm text-muted-foreground hover:text-foreground transition-colors mb-6"
      >
        <ArrowLeft className="h-4 w-4" />
        Back
      </button>

      {/* Company Header */}
      <motion.div
        initial={{ opacity: 0, y: -8 }}
        animate={{ opacity: 1, y: 0 }}
        className="mb-6"
      >
        {/* Logo + Name + Links row */}
        <div className="flex items-start gap-4 mb-6">
          {/* Avatar/Logo */}
          <div className={`w-16 h-16 rounded-xl flex-shrink-0 flex items-center justify-center text-2xl font-bold ${
            company.logo_url ? 'bg-card' : avatarColor
          }`}>
            {company.logo_url ? (
              <img
                src={company.logo_url}
                alt={company.name}
                className="w-12 h-12 rounded object-contain"
              />
            ) : (
              initial
            )}
          </div>

          {/* Company info */}
          <div className="flex-1">
            <h1 className="text-3xl sm:text-4xl font-bold text-foreground mb-2">{company.name}</h1>
            <div className="flex items-center gap-3 mt-2 flex-wrap">
              <a
                href={`https://${company.domain}`}
                target="_blank"
                rel="noopener noreferrer"
                className="text-sm sm:text-base text-accent flex items-center gap-1 hover:underline"
              >
                <Globe className="w-4 h-4" />
                {company.domain}
              </a>
              {company.careers_page_url && (
                <a
                  href={company.careers_page_url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="text-sm sm:text-base text-accent flex items-center gap-1 hover:underline"
                >
                  <ExternalLink className="w-4 h-4" />
                  Careers
                </a>
              )}
              {company.linkedin_url && (
                <a
                  href={company.linkedin_url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="text-sm sm:text-base text-accent flex items-center gap-1 hover:underline"
                >
                  <Linkedin className="w-4 h-4" />
                  LinkedIn
                </a>
              )}
              <span className="text-sm sm:text-base text-foreground">
                {company.industry && company.industry}
                {company.industry && company.location && ' · '}
                {company.location && company.location}
                {(company.industry || company.location) && company.employee_count && ' · '}
                {company.employee_count && `${company.employee_count.toLocaleString()} employees`}
              </span>
            </div>
            {company.funding_stage && (
              <p className="text-foreground text-sm sm:text-base mt-2">
                {company.funding_stage}
                {company.total_funding && ` · $${(company.total_funding / 1e6).toFixed(0)}M total funding`}
                {company.founded_year && ` · Founded ${company.founded_year}`}
              </p>
            )}
          </div>
        </div>

        {/* Summary + Actions card */}
        <div className="glass-card p-6 sm:p-8">
          {company.description && (
            <p className="text-base sm:text-lg text-foreground leading-relaxed mb-6">
              {company.description}
            </p>
          )}
          <div className="flex items-center gap-2 flex-wrap">
            <Link to={`/companies/${companyId}?tab=jobs`}>
              <Button size="sm" variant={activeTab === 'jobs' ? 'default' : 'outline'} className="text-sm h-9">
                <Briefcase className="w-4 h-4 mr-2" />
                Jobs
              </Button>
            </Link>
            <Link to={`/companies/${companyId}?tab=contacts`}>
              <Button size="sm" variant={activeTab === 'contacts' ? 'default' : 'outline'} className="text-sm h-9">
                <Users className="w-4 h-4 mr-2" />
                Contacts
              </Button>
            </Link>
            <Link to={`/companies/${companyId}?tab=outreach`}>
              <Button size="sm" variant={activeTab === 'outreach' ? 'default' : 'outline'} className="text-sm h-9">
                <Send className="w-4 h-4 mr-2" />
                Outreach
              </Button>
            </Link>
            <Link to={`/companies/${companyId}?tab=news`}>
              <Button size="sm" variant={activeTab === 'news' ? 'default' : 'outline'} className="text-sm h-9">
                <FileText className="w-4 h-4 mr-2" />
                News
              </Button>
            </Link>
            <Link to={`/companies/${companyId}?tab=research`}>
              <Button size="sm" variant={activeTab === 'research' ? 'default' : 'outline'} className="text-sm h-9">
                <Microscope className="w-4 h-4 mr-2" />
                Research
              </Button>
            </Link>
          </div>
        </div>
      </motion.div>

      {/* Tabs */}
      <Tabs value={activeTab} onValueChange={handleTabChange}>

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
              careersPageUrl={company.careers_page_url}
              onCareerPageUpdated={refetchCompany}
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
