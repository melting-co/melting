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
  Bot,
  FileText,
  Sparkles,
  Building2,
  MapPin,
  Calendar,
  Layers,
} from 'lucide-react';
import { Button, Badge } from '@/components/ui';
import {
  Accordion,
  AccordionContent,
  AccordionItem,
  AccordionTrigger,
} from '@/components/ui/accordion';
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
    const sanitized = DOMPurify.sanitize(text, { ALLOWED_TAGS: [], ALLOWED_ATTR: [] });
    return sanitized
      .replace(/\*\*(.+?)\*\*/g, '<strong class="text-foreground font-medium">$1</strong>')
      .replace(/\*(.+?)\*/g, '<em>$1</em>')
      .replace(/`(.+?)`/g, '<code class="bg-elevated px-1 py-0.5 rounded text-xs">$1</code>');
  };

  const flushList = () => {
    if (currentList.length > 0) {
      elements.push(
        <ul key={`list-${elements.length}`} className="space-y-1 my-2">
          {currentList.map((item, i) => (
            <li key={i} className="flex items-start gap-2 text-sm text-secondary-foreground">
              <span className="text-muted-foreground mt-1">•</span>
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
                  <th key={i} className="text-left py-2 px-3 text-foreground font-medium">
                    {cell}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {rows.map((row, ri) => (
                <tr key={ri} className="border-b border-border/50">
                  {row.map((cell, ci) => (
                    <td key={ci} className="py-2 px-3 text-secondary-foreground">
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

    if (line.startsWith('### ')) {
      flushList();
      elements.push(
        <h5 key={`h3-${i}`} className="text-sm font-medium text-foreground mt-4 mb-2 first:mt-0">
          {line.slice(4)}
        </h5>
      );
      continue;
    }

    if (/^\d+\.\s/.test(line)) {
      currentList.push(line.replace(/^\d+\.\s/, ''));
      continue;
    }

    if (line.startsWith('- ')) {
      currentList.push(line.slice(2));
      continue;
    }

    if (line.startsWith('**') && line.includes('**')) {
      flushList();
      elements.push(
        <p
          key={`bold-${i}`}
          className="text-sm text-secondary-foreground mt-3 first:mt-0"
          dangerouslySetInnerHTML={{ __html: formatInlineMarkdown(line) }}
        />
      );
      continue;
    }

    flushList();
    elements.push(
      <p
        key={`p-${i}`}
        className="text-sm text-secondary-foreground my-1"
        dangerouslySetInnerHTML={{ __html: formatInlineMarkdown(line) }}
      />
    );
  }

  flushList();
  flushTable();

  return <div className="space-y-1">{elements}</div>;
}

// Key fact card component
function KeyFactCard({
  icon: Icon,
  label,
  value,
}: {
  icon: React.ElementType;
  label: string;
  value: string;
}) {
  return (
    <div className="glass-card p-3">
      <div className="flex items-center gap-2 mb-1">
        <Icon className="h-3.5 w-3.5 text-muted-foreground" />
        <span className="text-[10px] font-semibold tracking-widest text-muted-foreground uppercase">
          {label}
        </span>
      </div>
      <p className="text-sm font-medium text-foreground">{value}</p>
    </div>
  );
}

// Section icon mapping
const sectionIcons: Record<string, React.ElementType> = {
  leadership: Users,
  products_technology: Package,
  funding_investors: DollarSign,
  customers_use_cases: Target,
  market_competition: Swords,
  culture: Heart,
  strategic_outlook: TrendingUp,
};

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
      <div className="glass-card p-12 text-center">
        <Loader2 className="h-6 w-6 animate-spin text-muted-foreground mx-auto mb-3" />
        <p className="text-secondary-foreground text-sm">Loading research report...</p>
      </div>
    );
  }

  if (error) {
    return (
      <div className="glass-card p-12 text-center">
        <AlertCircle className="h-6 w-6 text-red-500 mx-auto mb-3" />
        <p className="text-foreground font-medium mb-2">Failed to load research</p>
        <p className="text-secondary-foreground text-sm mb-4">{error}</p>
        <Button variant="secondary" onClick={refetch}>
          <RefreshCw className="h-4 w-4 mr-2" />
          Try Again
        </Button>
      </div>
    );
  }

  if (!research) {
    return (
      <div className="glass-card p-12 text-center">
        <FileText className="h-8 w-8 text-muted-foreground mx-auto mb-3" />
        <p className="text-foreground font-medium mb-2">No research report yet</p>
        <p className="text-secondary-foreground text-sm mb-4">
          Ask your AI assistant to generate a research report. Results will be saved here.
        </p>
        <button
          onClick={handleCopyPrompt}
          className="inline-flex items-center gap-2 px-3 py-2 rounded-md bg-elevated hover:bg-muted border border-border transition-colors text-sm text-secondary-foreground cursor-pointer"
        >
          <Bot className="h-4 w-4 text-muted-foreground" />
          <span>"{suggestedPrompt}"</span>
          {copied ? (
            <Check className="h-4 w-4 text-green-500" />
          ) : (
            <Copy className="h-4 w-4 text-muted-foreground" />
          )}
        </button>
      </div>
    );
  }

  const generatedDate = new Date(research.generated_at);
  const formattedDate = generatedDate.toLocaleDateString('en-US', {
    month: 'short',
    day: 'numeric',
  });

  // Build sections array for accordion
  const sections = [
    { key: 'leadership', title: 'Leadership', content: research.leadership },
    { key: 'products_technology', title: 'Products & Technology', content: research.products_technology },
    { key: 'funding_investors', title: 'Funding & Investors', content: research.funding_investors },
    { key: 'customers_use_cases', title: 'Customers & Use Cases', content: research.customers_use_cases },
    { key: 'market_competition', title: 'Market & Competition', content: research.market_competition },
    { key: 'culture', title: 'Culture', content: research.culture },
    { key: 'strategic_outlook', title: 'Strategic Outlook', content: research.strategic_outlook },
  ].filter((s) => s.content);

  return (
    <div className="space-y-4">
      {/* Header */}
      <div>
        <h3 className="text-[10px] font-semibold tracking-widest text-muted-foreground uppercase">
          Research Report
        </h3>
        <p className="text-xs text-muted-foreground mt-1">Generated {formattedDate}</p>
      </div>

      {/* Executive Summary */}
      <section className="glass-card p-5">
        <div className="flex items-center gap-2 mb-3">
          <Sparkles className="h-4 w-4 text-primary" />
          <h4 className="text-[10px] font-semibold tracking-widest text-muted-foreground uppercase">
            Executive Summary
          </h4>
        </div>
        <p className="text-sm text-secondary-foreground leading-relaxed">{research.executive_summary}</p>
      </section>

      {/* Key Facts Grid */}
      {research.key_facts && (
        <section className="glass-card p-5">
          <h4 className="text-[10px] font-semibold tracking-widest text-muted-foreground uppercase mb-4">
            Key Facts
          </h4>
          <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-4 gap-3">
            {research.key_facts.founded && (
              <KeyFactCard icon={Calendar} label="Founded" value={research.key_facts.founded} />
            )}
            {research.key_facts.headquarters && (
              <KeyFactCard icon={MapPin} label="Headquarters" value={research.key_facts.headquarters} />
            )}
            {(research.key_facts.team_size || research.key_facts.employees) && (
              <KeyFactCard
                icon={Users}
                label="Team Size"
                value={research.key_facts.team_size || research.key_facts.employees || ''}
              />
            )}
            {research.key_facts.industry && (
              <KeyFactCard icon={Building2} label="Industry" value={research.key_facts.industry} />
            )}
            {research.key_facts.funding_stage && (
              <KeyFactCard icon={Layers} label="Stage" value={research.key_facts.funding_stage} />
            )}
            {research.key_facts.funding_total && (
              <KeyFactCard icon={DollarSign} label="Total Funding" value={research.key_facts.funding_total} />
            )}
          </div>
          {research.key_facts.key_customers && research.key_facts.key_customers.length > 0 && (
            <div className="mt-4 pt-4 border-t border-border/50">
              <p className="text-[10px] font-semibold tracking-widest text-muted-foreground uppercase mb-2">
                Key Customers
              </p>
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

      {/* Accordion Sections */}
      {sections.length > 0 && (
        <Accordion type="multiple" defaultValue={sections.map((s) => s.key)} className="space-y-3">
          {sections.map((section) => {
            const Icon = sectionIcons[section.key] || FileText;
            return (
              <AccordionItem key={section.key} value={section.key} className="glass-card overflow-hidden">
                <AccordionTrigger className="px-5 hover:bg-elevated/50 transition-colors">
                  <div className="flex items-center gap-3">
                    <Icon className="h-4 w-4 text-muted-foreground" />
                    <span className="text-sm font-medium text-foreground">{section.title}</span>
                  </div>
                </AccordionTrigger>
                <AccordionContent className="px-5">
                  <MarkdownContent content={section.content!} />
                </AccordionContent>
              </AccordionItem>
            );
          })}
        </Accordion>
      )}

      {/* Sources */}
      {research.sources && research.sources.length > 0 && (
        <section className="glass-card p-5">
          <div className="flex items-center gap-2 mb-3">
            <Link2 className="h-4 w-4 text-muted-foreground" />
            <h4 className="text-[10px] font-semibold tracking-widest text-muted-foreground uppercase">
              Sources
            </h4>
          </div>
          <ul className="space-y-2">
            {research.sources.map((source, i) => (
              <li key={i}>
                <a
                  href={source}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="text-xs text-accent hover:text-accent/80 inline-flex items-center gap-2 group"
                >
                  <ExternalLink className="h-3 w-3 shrink-0 opacity-60 group-hover:opacity-100 transition-opacity" />
                  <span className="truncate max-w-[400px]">{source}</span>
                </a>
              </li>
            ))}
          </ul>
        </section>
      )}

      {/* AI Tip Card */}
      <div className="rounded-lg border border-primary/20 bg-primary/10 p-5 flex items-start gap-3">
        <Sparkles className="w-5 h-5 text-primary shrink-0 mt-0.5" />
        <div>
          <p className="text-base font-medium text-foreground">Keep your research fresh</p>
          <p className="text-sm text-muted-foreground mt-1">
            Tell your AI assistant: "Regenerate the research report for {companyName || 'this company'}" to get the latest information.
          </p>
        </div>
      </div>
    </div>
  );
}
