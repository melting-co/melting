import React, { useState } from 'react';
import DOMPurify from 'dompurify';
import {
  RefreshCw,
  ExternalLink,
  Users,
  Package,
  DollarSign,
  Target,
  Swords,
  Heart,
  TrendingUp,
  Link2,
  Loader2,
  AlertCircle,
  Copy,
  Check,
} from 'lucide-react';
import { Button, Badge } from '@/components/ui';
import { useCompanyResearch } from '@/hooks/useCompanyResearch';

interface ResearchTabProps {
  companyId: string;
  companyName?: string;
}

// Simple markdown renderer for section content
function MarkdownContent({ content }: { content: string }) {
  const lines = content.split('\n');
  const elements: React.ReactNode[] = [];
  let currentList: string[] = [];
  let currentTable: string[][] = [];
  let inTable = false;

  const formatInlineMarkdown = (text: string): string => {
    // First sanitize the input to prevent XSS
    const sanitized = DOMPurify.sanitize(text, { ALLOWED_TAGS: [], ALLOWED_ATTR: [] });
    // Then apply markdown formatting to the sanitized text
    return sanitized
      .replace(/\*\*(.+?)\*\*/g, '<strong class="text-primary font-medium">$1</strong>')
      .replace(/\*(.+?)\*/g, '<em>$1</em>')
      .replace(/`(.+?)`/g, '<code class="bg-elevated px-1 py-0.5 rounded text-xs">$1</code>');
  };

  const flushList = () => {
    if (currentList.length > 0) {
      elements.push(
        <ul key={`list-${elements.length}`} className="space-y-1 my-2">
          {currentList.map((item, i) => (
            <li key={i} className="flex items-start gap-2 text-sm text-secondary">
              <span className="text-muted mt-1">•</span>
              <span dangerouslySetInnerHTML={{ __html: formatInlineMarkdown(item) }} />
            </li>
          ))}
        </ul>
      );
      currentList = [];
    }
  };

  const flushTable = () => {
    if (currentTable.length > 1 && currentTable[0]) {
      const header = currentTable[0];
      const rows = currentTable.slice(1);
      elements.push(
        <div key={`table-${elements.length}`} className="overflow-x-auto my-3">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-border">
                {header.map((cell, i) => (
                  <th key={i} className="text-left py-2 px-3 text-secondary font-medium">
                    {cell}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {rows.map((row, ri) => (
                <tr key={ri} className="border-b border-border/50">
                  {row.map((cell, ci) => (
                    <td key={ci} className="py-2 px-3 text-secondary">
                      {cell}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      );
      currentTable = [];
    }
    inTable = false;
  };

  for (let i = 0; i < lines.length; i++) {
    const line = lines[i]?.trim() ?? '';

    if (!line) {
      flushList();
      flushTable();
      continue;
    }

    // Table row
    if (line.startsWith('|') && line.endsWith('|')) {
      flushList();
      const cells = line.split('|').slice(1, -1).map((c) => c.trim());
      if (cells.every((c) => /^[-:]+$/.test(c))) continue;
      currentTable.push(cells);
      inTable = true;
      continue;
    } else if (inTable) {
      flushTable();
    }

    // H3 heading
    if (line.startsWith('### ')) {
      flushList();
      elements.push(
        <h5 key={`h3-${i}`} className="text-sm font-medium text-primary mt-4 mb-2 first:mt-0">
          {line.slice(4)}
        </h5>
      );
      continue;
    }

    // Numbered list
    if (/^\d+\.\s/.test(line)) {
      currentList.push(line.replace(/^\d+\.\s/, ''));
      continue;
    }

    // Bullet list
    if (line.startsWith('- ')) {
      currentList.push(line.slice(2));
      continue;
    }

    // Bold line (leader/person)
    if (line.startsWith('**') && line.includes('**')) {
      flushList();
      elements.push(
        <p
          key={`bold-${i}`}
          className="text-sm text-secondary mt-3 first:mt-0"
          dangerouslySetInnerHTML={{ __html: formatInlineMarkdown(line) }}
        />
      );
      continue;
    }

    // Regular paragraph
    flushList();
    elements.push(
      <p
        key={`p-${i}`}
        className="text-sm text-secondary my-1"
        dangerouslySetInnerHTML={{ __html: formatInlineMarkdown(line) }}
      />
    );
  }

  flushList();
  flushTable();

  return <div className="space-y-1">{elements}</div>;
}

// Collapsible section component
function ResearchSection({
  title,
  icon: Icon,
  content,
  defaultExpanded = true,
}: {
  title: string;
  icon: React.ElementType;
  content: string;
  defaultExpanded?: boolean;
}) {
  return (
    <details open={defaultExpanded} className="group rounded-lg border border-border bg-surface">
      <summary className="flex items-center gap-3 p-4 cursor-pointer list-none hover:bg-elevated/50 transition-colors">
        <Icon className="h-4 w-4 text-muted shrink-0" />
        <span className="text-sm font-medium text-primary">{title}</span>
        <span className="ml-auto text-muted text-xs group-open:rotate-90 transition-transform">
          ▶
        </span>
      </summary>
      <div className="px-4 pb-4 pt-0">
        <MarkdownContent content={content} />
      </div>
    </details>
  );
}

export function ResearchTab({ companyId, companyName }: ResearchTabProps) {
  const { research, isLoading, error, refetch } = useCompanyResearch(companyId);
  const [copied, setCopied] = useState(false);

  const suggestedPrompt = companyName
    ? `Generate a research report on ${companyName}`
    : 'Generate a research report on this company';

  const handleCopyPrompt = async () => {
    await navigator.clipboard.writeText(suggestedPrompt);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  if (isLoading) {
    return (
      <div className="rounded-lg border border-border bg-surface p-12 text-center">
        <Loader2 className="h-6 w-6 animate-spin text-muted mx-auto mb-3" />
        <p className="text-secondary text-sm">Loading research report...</p>
      </div>
    );
  }

  if (error) {
    return (
      <div className="rounded-lg border border-border bg-surface p-12 text-center">
        <AlertCircle className="h-6 w-6 text-red-500 mx-auto mb-3" />
        <p className="text-primary font-medium mb-2">Failed to load research</p>
        <p className="text-secondary text-sm mb-4">{error}</p>
        <Button variant="secondary" onClick={refetch}>
          <RefreshCw className="h-4 w-4 mr-2" />
          Try Again
        </Button>
      </div>
    );
  }

  if (!research) {
    return (
      <div className="rounded-lg border border-border bg-surface p-8 text-center">
        <p className="text-primary font-medium mb-2">No research report yet</p>
        <p className="text-secondary text-sm mb-4">
          Copy the prompt below and paste it into your AI assistant to generate a report.
          <br />
          When the report is generated and saved, you can read it here!
        </p>
        <div className="inline-flex items-center gap-2 bg-elevated rounded-lg px-4 py-3 max-w-md">
          <code className="text-sm text-accent">{suggestedPrompt}</code>
          <button
            onClick={handleCopyPrompt}
            className="p-1 hover:bg-surface rounded transition-colors"
            title="Copy prompt"
          >
            {copied ? (
              <Check className="h-4 w-4 text-green-500" />
            ) : (
              <Copy className="h-4 w-4 text-muted hover:text-secondary" />
            )}
          </button>
        </div>
      </div>
    );
  }

  const generatedDate = new Date(research.generated_at);
  const formattedDate = generatedDate.toLocaleDateString('en-US', {
    month: 'short',
    day: 'numeric',
  });

  return (
    <div className="space-y-4">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h3 className="text-sm font-medium text-secondary uppercase tracking-wide">
            Research Report
          </h3>
          <p className="text-xs text-muted mt-1">Generated {formattedDate}</p>
        </div>
        <Button variant="secondary" size="sm" onClick={refetch}>
          <RefreshCw className="h-4 w-4 mr-2" />
          Refresh
        </Button>
      </div>

      {/* Executive Summary */}
      <section className="rounded-lg border border-border bg-surface p-5">
        <h4 className="text-sm font-medium text-secondary uppercase tracking-wide mb-3">
          Executive Summary
        </h4>
        <p className="text-sm text-secondary leading-relaxed">{research.executive_summary}</p>
      </section>

      {/* Key Facts */}
      {research.key_facts && (
        <section className="rounded-lg border border-border bg-surface p-5">
          <h4 className="text-sm font-medium text-secondary uppercase tracking-wide mb-4">
            Key Facts
          </h4>
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
            {research.key_facts.founded && (
              <div>
                <p className="text-xs text-muted uppercase tracking-wide">Founded</p>
                <p className="text-sm text-primary font-medium">{research.key_facts.founded}</p>
              </div>
            )}
            {research.key_facts.headquarters && (
              <div>
                <p className="text-xs text-muted uppercase tracking-wide">Headquarters</p>
                <p className="text-sm text-primary font-medium">{research.key_facts.headquarters}</p>
              </div>
            )}
            {(research.key_facts.team_size || research.key_facts.employees) && (
              <div>
                <p className="text-xs text-muted uppercase tracking-wide">Team Size</p>
                <p className="text-sm text-primary font-medium">
                  {research.key_facts.team_size || research.key_facts.employees}
                </p>
              </div>
            )}
            {research.key_facts.industry && (
              <div>
                <p className="text-xs text-muted uppercase tracking-wide">Industry</p>
                <p className="text-sm text-primary font-medium">{research.key_facts.industry}</p>
              </div>
            )}
            {research.key_facts.funding_stage && (
              <div>
                <p className="text-xs text-muted uppercase tracking-wide">Stage</p>
                <p className="text-sm text-primary font-medium">{research.key_facts.funding_stage}</p>
              </div>
            )}
            {research.key_facts.funding_total && (
              <div>
                <p className="text-xs text-muted uppercase tracking-wide">Total Funding</p>
                <p className="text-sm text-primary font-medium">{research.key_facts.funding_total}</p>
              </div>
            )}
          </div>
          {research.key_facts.key_customers && research.key_facts.key_customers.length > 0 && (
            <div className="mt-4 pt-4 border-t border-border">
              <p className="text-xs text-muted uppercase tracking-wide mb-2">Key Customers</p>
              <div className="flex flex-wrap gap-2">
                {research.key_facts.key_customers.map((customer, i) => (
                  <Badge key={i} variant="secondary">
                    {customer}
                  </Badge>
                ))}
              </div>
            </div>
          )}
        </section>
      )}

      {/* Collapsible Sections */}
      <div className="space-y-3">
        {research.leadership && (
          <ResearchSection title="Leadership" icon={Users} content={research.leadership} />
        )}
        {research.products_technology && (
          <ResearchSection
            title="Products & Technology"
            icon={Package}
            content={research.products_technology}
          />
        )}
        {research.funding_investors && (
          <ResearchSection
            title="Funding & Investors"
            icon={DollarSign}
            content={research.funding_investors}
          />
        )}
        {research.customers_use_cases && (
          <ResearchSection
            title="Customers & Use Cases"
            icon={Target}
            content={research.customers_use_cases}
          />
        )}
        {research.market_competition && (
          <ResearchSection
            title="Market & Competition"
            icon={Swords}
            content={research.market_competition}
          />
        )}
        {research.culture && (
          <ResearchSection title="Culture" icon={Heart} content={research.culture} />
        )}
        {research.strategic_outlook && (
          <ResearchSection
            title="Strategic Outlook"
            icon={TrendingUp}
            content={research.strategic_outlook}
          />
        )}
      </div>

      {/* Sources */}
      {research.sources && research.sources.length > 0 && (
        <section className="rounded-lg border border-border bg-surface p-5">
          <div className="flex items-center gap-2 mb-3">
            <Link2 className="h-4 w-4 text-muted" />
            <h4 className="text-sm font-medium text-secondary uppercase tracking-wide">Sources</h4>
          </div>
          <ul className="space-y-1">
            {research.sources.map((source, i) => (
              <li key={i}>
                <a
                  href={source}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="text-xs text-accent hover:text-accent-hover inline-flex items-center gap-1 truncate max-w-full"
                >
                  <span className="truncate">{source}</span>
                  <ExternalLink className="h-3 w-3 shrink-0" />
                </a>
              </li>
            ))}
          </ul>
        </section>
      )}
    </div>
  );
}
