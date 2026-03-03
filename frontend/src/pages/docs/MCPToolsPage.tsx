import { useState } from 'react';
import { motion } from 'framer-motion';
import {
  Building2,
  Briefcase,
  Users,
  Mail,
  User,
  ListOrdered,
  TrendingUp,
  ChevronDown,
  Zap,
  FileText,
  FileCheck,
  Shield,
} from 'lucide-react';
import { MCP_TOOLS, TOOL_CATEGORIES, type McpTool } from '@/lib/mcp-content';
import { Badge } from '@/components/ui/badge';
import { cn } from '@/lib/utils';

const fade = {
  hidden: { opacity: 0, y: 12 },
  show: (i: number) => ({ opacity: 1, y: 0, transition: { delay: i * 0.08, duration: 0.4 } }),
};

const CATEGORY_ICONS = {
  companies: Building2,
  jobs: Briefcase,
  contacts: Users,
  outreach: Mail,
  sequences: ListOrdered,
  signals: TrendingUp,
  profile: User,
  application: Zap,
  cover_letter: FileText,
  resume: FileCheck,
};

type CategoryKey = keyof typeof TOOL_CATEGORIES;

export function MCPToolsPage() {
  const [activeCategory, setActiveCategory] = useState<CategoryKey | 'all'>('all');

  const filteredTools =
    activeCategory === 'all'
      ? MCP_TOOLS
      : MCP_TOOLS.filter((tool) => tool.category === activeCategory);

  const toolsByCategory = MCP_TOOLS.reduce<Record<string, McpTool[]>>(
    (acc, tool) => {
      if (!acc[tool.category]) {
        acc[tool.category] = [];
      }
      acc[tool.category]!.push(tool);
      return acc;
    },
    {}
  );

  return (
    <div className="space-y-12">
      <motion.div variants={fade} initial="hidden" animate="show" custom={0} className="space-y-4">
        <h1 className="text-4xl font-bold tracking-tight text-foreground" style={{ fontFamily: "'Syne', sans-serif" }}>
          Tools Reference
        </h1>
        <p className="text-lg text-muted-foreground leading-relaxed max-w-2xl">
          Complete reference for all MCP tools available when Melting is connected to your AI assistant.
        </p>
      </motion.div>

      {/* Category Filter */}
      <motion.div variants={fade} initial="hidden" animate="show" custom={1}>
        <div className="flex flex-wrap gap-2">
          <CategoryButton active={activeCategory === 'all'} onClick={() => setActiveCategory('all')}>
            All Tools ({MCP_TOOLS.length})
          </CategoryButton>
          {(Object.keys(TOOL_CATEGORIES) as CategoryKey[]).map((key) => {
            const Icon = CATEGORY_ICONS[key];
            const count = toolsByCategory[key]?.length || 0;
            return (
              <CategoryButton key={key} active={activeCategory === key} onClick={() => setActiveCategory(key)} icon={Icon}>
                {TOOL_CATEGORIES[key].name} ({count})
              </CategoryButton>
            );
          })}
        </div>
      </motion.div>

      {/* Tools Grid */}
      {activeCategory === 'all' ? (
        // Grouped by category
        <div className="space-y-10">
          {(Object.keys(TOOL_CATEGORIES) as CategoryKey[]).map((categoryKey) => {
            const category = TOOL_CATEGORIES[categoryKey];
            const tools = toolsByCategory[categoryKey] || [];
            const Icon = CATEGORY_ICONS[categoryKey];

            return (
              <section key={categoryKey}>
                <div className="flex items-center gap-3 mb-4">
                  <div className="p-2 rounded-md bg-accent/10 text-accent">
                    <Icon className="h-5 w-5" />
                  </div>
                  <div>
                    <h2 className="text-xl font-semibold text-foreground">{category.name}</h2>
                    <p className="text-base text-muted-foreground">{category.description}</p>
                  </div>
                </div>
                <div className="space-y-3">
                  {tools.map((tool) => (
                    <ToolCard key={tool.name} tool={tool} />
                  ))}
                </div>
              </section>
            );
          })}
        </div>
      ) : (
        // Single category
        <div className="space-y-3">
          {filteredTools.map((tool) => (
            <ToolCard key={tool.name} tool={tool} />
          ))}
        </div>
      )}

      {/* Usage Note */}
      <section className="mt-12">
        <div className="rounded-lg border border-border bg-surface p-6">
          <h3 className="font-medium text-foreground mb-2">How AI Assistant Uses Tools</h3>
          <p className="text-base text-muted-foreground mb-4">
            You don't need to call these tools directly. Just describe what you want in
            natural language — AI-Assistant figures out which tools to use and chains them together.
          </p>
          <div className="space-y-4">
            <div className="rounded-lg bg-elevated p-4">
              <p className="text-xs text-muted-foreground mb-2">You say:</p>
              <p className="text-sm text-foreground">
                "I just had a great call with Sarah at Stripe. Mark her as warm and draft a thank you email."
              </p>
            </div>
            <div className="rounded-lg bg-elevated p-4">
              <p className="text-xs text-muted-foreground mb-2">Your AI assistant automatically:</p>
              <ol className="text-sm text-muted-foreground space-y-1 list-decimal list-inside">
                <li>Uses <code className="text-accent">update_contact</code> to mark Sarah as warm</li>
                <li>Uses <code className="text-accent">get_contact</code> to get context about your conversation</li>
                <li>Uses <code className="text-accent">draft_email</code> to create a personalized thank you</li>
              </ol>
            </div>
          </div>
        </div>
      </section>
    </div>
  );
}

function CategoryButton({
  active,
  onClick,
  icon: Icon,
  children,
}: {
  active: boolean;
  onClick: () => void;
  icon?: React.ComponentType<{ className?: string }>;
  children: React.ReactNode;
}) {
  return (
    <button
      onClick={onClick}
      className={cn(
        'flex items-center gap-2 px-3 py-1.5 rounded-lg text-sm font-medium transition-colors',
        active
          ? 'bg-accent text-white'
          : 'bg-surface border border-border text-muted-foreground hover:text-foreground hover:border-accent/50'
      )}
    >
      {Icon && <Icon className="h-4 w-4" />}
      {children}
    </button>
  );
}

function ToolCard({ tool }: { tool: McpTool }) {
  const [expanded, setExpanded] = useState(false);

  return (
    <div className="rounded-xl border border-border bg-card/60 overflow-hidden">
      <button onClick={() => setExpanded(!expanded)} className="w-full flex items-center justify-between p-5 text-left cursor-pointer hover:bg-secondary/50 transition-all group">
        <div>
          <div className="flex items-center gap-2">
            <code className="text-primary font-mono font-semibold">{tool.name}</code>
            {tool.adminOnly && (
              <Badge variant="secondary" className="text-[10px] py-0 px-1.5 h-5 gap-1">
                <Shield className="h-3 w-3" />
                Admin
              </Badge>
            )}
          </div>
          {!expanded && <p className="text-sm text-muted-foreground mt-1">{tool.description}</p>}
        </div>
        <ChevronDown className={cn("w-5 h-5 text-muted-foreground group-hover:text-foreground transition-all", expanded && "rotate-180")} />
      </button>

      {expanded && (
        <div className="px-5 pb-5 space-y-5 border-t border-border pt-4">
          <p className="text-muted-foreground">{tool.description}</p>

          {/* Parameters */}
          {tool.parameters && tool.parameters.length > 0 && (
            <div>
              <p className="text-[11px] font-semibold tracking-widest uppercase text-muted-foreground mb-3">Parameters</p>
              <div className="space-y-3">
                {tool.parameters.map((param) => (
                  <div key={param.name} className="flex flex-wrap items-start gap-2">
                    <code className="text-sm font-mono bg-secondary/50 px-2 py-0.5 rounded text-foreground">{param.name}</code>
                    <span className="text-sm text-muted-foreground">{param.type}</span>
                    {param.required && <Badge variant="error" className="text-[10px] py-0 px-1.5 h-5">required</Badge>}
                    <p className="text-sm text-muted-foreground w-full pl-0 mt-0.5">{param.description}</p>
                    {param.validValues && param.validValues.length > 0 && (
                      <div className="flex gap-1.5 flex-wrap pl-0">
                        {param.validValues.map((v) => (
                          <Badge key={v} variant="secondary" className="text-[11px] font-mono">{v}</Badge>
                        ))}
                      </div>
                    )}
                  </div>
                ))}
              </div>
            </div>
          )}

          {(!tool.parameters || tool.parameters.length === 0) && (
            <p className="text-sm text-muted-foreground">No parameters required</p>
          )}

          {tool.returns && (
            <div>
              <p className="text-[11px] font-semibold tracking-widest uppercase text-muted-foreground mb-2">Returns</p>
              <p className="text-sm text-muted-foreground">{tool.returns}</p>
            </div>
          )}

          {tool.example && (
            <div>
              <p className="text-[11px] font-semibold tracking-widest uppercase text-muted-foreground mb-2">Example Prompt</p>
              <div className="rounded-lg border border-border bg-card/80 px-4 py-3">
                <code className="text-sm text-foreground font-mono">{tool.example}</code>
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
