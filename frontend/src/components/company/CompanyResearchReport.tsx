import { useState } from 'react';
import {
  Building2,
  Users,
  MapPin,
  Calendar,
  DollarSign,
  TrendingUp,
  Briefcase,
  Lightbulb,
  Trophy,
  Target,
  Heart,
  Compass,
  ExternalLink,
  RefreshCw,
  AlertCircle,
  Clock,
  ChevronDown,
  ChevronUp,
} from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Spinner } from '@/components/ui/spinner';
import { useCompanyResearch } from '@/hooks/useCompanyResearch';
import type { ResearchKeyFacts } from '@/types/company';

interface CompanyResearchReportProps {
  companyId: string;
  companyName: string;
}

export function CompanyResearchReport({ companyId, companyName }: CompanyResearchReportProps) {
  const {
    report,
    generatedAt,
    isStale,
    isLoading,
    isGenerating,
    error,
    generateReport,
  } = useCompanyResearch(companyId);

  if (isLoading) {
    return (
      <Card>
        <CardContent className="py-12">
          <div className="flex flex-col items-center justify-center gap-3">
            <Spinner />
            <p className="text-secondary text-sm">Loading research report...</p>
          </div>
        </CardContent>
      </Card>
    );
  }

  if (error) {
    return (
      <Card>
        <CardContent className="py-12">
          <div className="flex flex-col items-center justify-center gap-3 text-error">
            <AlertCircle className="h-8 w-8" />
            <p className="text-sm">{error}</p>
            <Button variant="outline" size="sm" onClick={generateReport}>
              Try Again
            </Button>
          </div>
        </CardContent>
      </Card>
    );
  }

  if (!report) {
    return (
      <Card>
        <CardContent className="py-12">
          <div className="flex flex-col items-center justify-center gap-4">
            <div className="h-16 w-16 rounded-full bg-elevated flex items-center justify-center">
              <Lightbulb className="h-8 w-8 text-muted" />
            </div>
            <div className="text-center">
              <h3 className="text-lg font-medium text-primary">No Research Report Yet</h3>
              <p className="text-secondary text-sm mt-1 max-w-md">
                Generate a comprehensive research report for {companyName} using AI-powered web search.
                This will gather information about funding, leadership, culture, and more.
              </p>
            </div>
            <Button onClick={generateReport} disabled={isGenerating}>
              {isGenerating ? (
                <>
                  <Spinner className="mr-2 h-4 w-4" />
                  Researching...
                </>
              ) : (
                <>
                  <Lightbulb className="mr-2 h-4 w-4" />
                  Research Company
                </>
              )}
            </Button>
            {isGenerating && (
              <p className="text-muted text-xs">This may take a minute...</p>
            )}
          </div>
        </CardContent>
      </Card>
    );
  }

  const formattedDate = generatedAt
    ? new Date(generatedAt).toLocaleDateString('en-US', {
        year: 'numeric',
        month: 'long',
        day: 'numeric',
      })
    : null;

  return (
    <div className="space-y-4">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2">
          {formattedDate && (
            <span className="text-xs text-muted flex items-center gap-1">
              <Clock className="h-3 w-3" />
              Generated {formattedDate}
            </span>
          )}
          {isStale && (
            <span className="text-xs text-warning flex items-center gap-1">
              <AlertCircle className="h-3 w-3" />
              May be outdated
            </span>
          )}
        </div>
        <Button variant="outline" size="sm" onClick={generateReport} disabled={isGenerating}>
          {isGenerating ? (
            <Spinner className="h-4 w-4" />
          ) : (
            <RefreshCw className="h-4 w-4" />
          )}
          <span className="ml-2">{isGenerating ? 'Researching...' : 'Refresh'}</span>
        </Button>
      </div>

      {/* Executive Summary */}
      {report.executive_summary && (
        <Card>
          <CardHeader className="pb-2">
            <CardTitle className="text-base flex items-center gap-2">
              <Building2 className="h-4 w-4 text-accent" />
              Executive Summary
            </CardTitle>
          </CardHeader>
          <CardContent>
            <p className="text-secondary leading-relaxed">{report.executive_summary}</p>
          </CardContent>
        </Card>
      )}

      {/* Key Facts */}
      {report.key_facts && <KeyFactsCard facts={report.key_facts} />}

      {/* Collapsible Sections */}
      <div className="space-y-3">
        {report.leadership && (
          <ResearchSection
            title="Leadership & Founders"
            icon={<Users className="h-4 w-4" />}
            content={report.leadership}
            defaultExpanded={false}
          />
        )}
        {report.products_technology && (
          <ResearchSection
            title="Products & Technology"
            icon={<Lightbulb className="h-4 w-4" />}
            content={report.products_technology}
            defaultExpanded={false}
          />
        )}
        {report.funding_investors && (
          <ResearchSection
            title="Funding & Investors"
            icon={<DollarSign className="h-4 w-4" />}
            content={report.funding_investors}
            defaultExpanded={false}
          />
        )}
        {report.customers_use_cases && (
          <ResearchSection
            title="Customers & Use Cases"
            icon={<Trophy className="h-4 w-4" />}
            content={report.customers_use_cases}
            defaultExpanded={false}
          />
        )}
        {report.market_competition && (
          <ResearchSection
            title="Market & Competition"
            icon={<Target className="h-4 w-4" />}
            content={report.market_competition}
            defaultExpanded={false}
          />
        )}
        {report.culture && (
          <ResearchSection
            title="Culture & Values"
            icon={<Heart className="h-4 w-4" />}
            content={report.culture}
            defaultExpanded={false}
          />
        )}
        {report.strategic_outlook && (
          <ResearchSection
            title="Strategic Outlook"
            icon={<Compass className="h-4 w-4" />}
            content={report.strategic_outlook}
            defaultExpanded={false}
          />
        )}
      </div>

      {/* Sources */}
      {report.sources && report.sources.length > 0 && (
        <SourcesSection sources={report.sources} />
      )}
    </div>
  );
}

interface KeyFactsCardProps {
  facts: ResearchKeyFacts;
}

function KeyFactsCard({ facts }: KeyFactsCardProps) {
  const hasAnyFacts = facts.founded || facts.headquarters || facts.team_size ||
    facts.funding_total || facts.funding_stage || facts.industry ||
    (facts.key_customers && facts.key_customers.length > 0);

  if (!hasAnyFacts) return null;

  return (
    <Card>
      <CardHeader className="pb-2">
        <CardTitle className="text-base flex items-center gap-2">
          <Briefcase className="h-4 w-4 text-accent" />
          Key Facts
        </CardTitle>
      </CardHeader>
      <CardContent>
        <dl className="grid grid-cols-2 md:grid-cols-3 gap-4">
          {facts.founded && (
            <FactItem icon={<Calendar className="h-3 w-3" />} label="Founded" value={facts.founded} />
          )}
          {facts.headquarters && (
            <FactItem icon={<MapPin className="h-3 w-3" />} label="Headquarters" value={facts.headquarters} />
          )}
          {facts.team_size && (
            <FactItem icon={<Users className="h-3 w-3" />} label="Team Size" value={facts.team_size} />
          )}
          {facts.funding_total && (
            <FactItem icon={<DollarSign className="h-3 w-3" />} label="Total Funding" value={facts.funding_total} />
          )}
          {facts.funding_stage && (
            <FactItem icon={<TrendingUp className="h-3 w-3" />} label="Stage" value={facts.funding_stage} />
          )}
          {facts.industry && (
            <FactItem icon={<Briefcase className="h-3 w-3" />} label="Industry" value={facts.industry} />
          )}
        </dl>
        {facts.key_customers && facts.key_customers.length > 0 && (
          <div className="mt-4 pt-4 border-t border-border">
            <dt className="text-xs text-muted uppercase tracking-wide flex items-center gap-1.5 mb-2">
              <Trophy className="h-3 w-3" />
              Key Customers
            </dt>
            <dd className="flex flex-wrap gap-2">
              {facts.key_customers.map((customer, index) => (
                <span
                  key={index}
                  className="text-xs bg-elevated px-2 py-1 rounded text-primary"
                >
                  {customer}
                </span>
              ))}
            </dd>
          </div>
        )}
      </CardContent>
    </Card>
  );
}

interface FactItemProps {
  icon: React.ReactNode;
  label: string;
  value: string;
}

function FactItem({ icon, label, value }: FactItemProps) {
  return (
    <div>
      <dt className="text-xs text-muted uppercase tracking-wide flex items-center gap-1.5">
        {icon}
        {label}
      </dt>
      <dd className="text-sm text-primary mt-1">{value}</dd>
    </div>
  );
}

interface ResearchSectionProps {
  title: string;
  icon: React.ReactNode;
  content: string;
  defaultExpanded?: boolean;
}

function ResearchSection({ title, icon, content, defaultExpanded = false }: ResearchSectionProps) {
  const [isExpanded, setIsExpanded] = useState(defaultExpanded);

  return (
    <Card className="overflow-hidden">
      <button
        className="w-full flex items-center justify-between p-4 hover:bg-elevated/50 transition-colors cursor-pointer"
        onClick={() => setIsExpanded(!isExpanded)}
      >
        <div className="flex items-center gap-2">
          <span className="text-accent">{icon}</span>
          <h3 className="text-sm font-medium text-primary">{title}</h3>
        </div>
        <div className="text-secondary">
          {isExpanded ? (
            <ChevronUp className="w-4 h-4" />
          ) : (
            <ChevronDown className="w-4 h-4" />
          )}
        </div>
      </button>
      {isExpanded && (
        <CardContent className="pt-0 pb-4">
          <MarkdownContent content={content} />
        </CardContent>
      )}
    </Card>
  );
}

interface SourcesSectionProps {
  sources: string[];
}

function SourcesSection({ sources }: SourcesSectionProps) {
  const [isExpanded, setIsExpanded] = useState(false);

  return (
    <Card className="overflow-hidden">
      <button
        className="w-full flex items-center justify-between p-4 hover:bg-elevated/50 transition-colors cursor-pointer"
        onClick={() => setIsExpanded(!isExpanded)}
      >
        <div className="flex items-center gap-2">
          <span className="text-accent"><ExternalLink className="h-4 w-4" /></span>
          <h3 className="text-sm font-medium text-primary">Sources ({sources.length})</h3>
        </div>
        <div className="text-secondary">
          {isExpanded ? (
            <ChevronUp className="w-4 h-4" />
          ) : (
            <ChevronDown className="w-4 h-4" />
          )}
        </div>
      </button>
      {isExpanded && (
        <CardContent className="pt-0 pb-4">
          <ul className="space-y-1">
            {sources.map((source, index) => (
              <li key={index}>
                <a
                  href={source}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="text-xs text-accent hover:underline truncate block"
                >
                  {source}
                </a>
              </li>
            ))}
          </ul>
        </CardContent>
      )}
    </Card>
  );
}

interface MarkdownContentProps {
  content: string;
}

function MarkdownContent({ content }: MarkdownContentProps) {
  // Simple markdown rendering
  // Handle headers, bold, bullet points, and links
  const lines = content.split('\n');

  return (
    <div className="space-y-2 text-sm text-secondary">
      {lines.map((line, index) => {
        const trimmedLine = line.trim();

        // Skip empty lines
        if (!trimmedLine) return null;

        // Handle headers
        if (trimmedLine.startsWith('### ')) {
          return (
            <h4 key={index} className="text-sm font-semibold text-primary mt-3 mb-1">
              {formatInlineMarkdown(trimmedLine.slice(4))}
            </h4>
          );
        }
        if (trimmedLine.startsWith('## ')) {
          return (
            <h3 key={index} className="text-base font-semibold text-primary mt-4 mb-2">
              {formatInlineMarkdown(trimmedLine.slice(3))}
            </h3>
          );
        }
        if (trimmedLine.startsWith('# ')) {
          return (
            <h2 key={index} className="text-lg font-semibold text-primary mt-4 mb-2">
              {formatInlineMarkdown(trimmedLine.slice(2))}
            </h2>
          );
        }

        // Handle bullet points
        if (trimmedLine.startsWith('- ') || trimmedLine.startsWith('* ')) {
          return (
            <div key={index} className="flex gap-2 ml-2">
              <span className="text-muted">•</span>
              <span>{formatInlineMarkdown(trimmedLine.slice(2))}</span>
            </div>
          );
        }

        // Regular paragraph
        return (
          <p key={index} className="leading-relaxed">
            {formatInlineMarkdown(trimmedLine)}
          </p>
        );
      })}
    </div>
  );
}

function formatInlineMarkdown(text: string): React.ReactNode {
  // Strip <cite> tags but keep their inner content
  const textWithoutCites = text.replace(/<cite[^>]*>([^<]*)<\/cite>/g, '$1');

  // Handle bold (**text**)
  const parts = textWithoutCites.split(/(\*\*[^*]+\*\*)/g);

  return parts.map((part, index) => {
    if (part.startsWith('**') && part.endsWith('**')) {
      return (
        <strong key={index} className="font-semibold text-primary">
          {part.slice(2, -2)}
        </strong>
      );
    }

    // Handle links [text](url)
    const linkRegex = /\[([^\]]+)\]\(([^)]+)\)/g;
    const segments: React.ReactNode[] = [];
    let lastIndex = 0;
    let match;

    while ((match = linkRegex.exec(part)) !== null) {
      if (match.index > lastIndex) {
        segments.push(part.slice(lastIndex, match.index));
      }
      segments.push(
        <a
          key={`${index}-${match.index}`}
          href={match[2]}
          target="_blank"
          rel="noopener noreferrer"
          className="text-accent hover:underline"
        >
          {match[1]}
        </a>
      );
      lastIndex = match.index + match[0].length;
    }

    if (lastIndex < part.length) {
      segments.push(part.slice(lastIndex));
    }

    return segments.length > 0 ? segments : part;
  });
}
