import { useState } from 'react';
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
} from 'lucide-react';
import { MCP_TOOLS, TOOL_CATEGORIES, type McpTool } from '@/lib/mcp-content';
import { cn } from '@/lib/utils';

const CATEGORY_ICONS = {
  companies: Building2,
  jobs: Briefcase,
  contacts: Users,
  outreach: Mail,
  sequences: ListOrdered,
  signals: TrendingUp,
  profile: User,
  application: Zap,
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
    <div className="max-w-4xl">
      <h1 className="text-3xl font-bold text-primary mb-4">Tools Reference</h1>
      <p className="text-lg text-secondary mb-8">
        Complete reference for all MCP tools available through the Melting integration.
        These tools allow your AI assistant to interact with your job search data.
      </p>

      {/* Category Filter */}
      <div className="mb-8">
        <div className="flex flex-wrap gap-2">
          <CategoryButton
            active={activeCategory === 'all'}
            onClick={() => setActiveCategory('all')}
          >
            All Tools ({MCP_TOOLS.length})
          </CategoryButton>
          {(Object.keys(TOOL_CATEGORIES) as CategoryKey[]).map((key) => {
            const Icon = CATEGORY_ICONS[key];
            const count = toolsByCategory[key]?.length || 0;
            return (
              <CategoryButton
                key={key}
                active={activeCategory === key}
                onClick={() => setActiveCategory(key)}
                icon={Icon}
              >
                {TOOL_CATEGORIES[key].name} ({count})
              </CategoryButton>
            );
          })}
        </div>
      </div>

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
                    <h2 className="text-xl font-semibold text-primary">{category.name}</h2>
                    <p className="text-base text-secondary">{category.description}</p>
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
          <h3 className="font-medium text-primary mb-2">How AI Assistant Uses Tools</h3>
          <p className="text-base text-secondary mb-4">
            You don't need to call these tools directly. Just describe what you want in
            natural language — AI-Assistant figures out which tools to use and chains them together.
          </p>
          <div className="space-y-4">
            <div className="rounded-lg bg-elevated p-4">
              <p className="text-xs text-muted mb-2">You say:</p>
              <p className="text-sm text-primary">
                "I just had a great call with Sarah at Stripe. Mark her as warm and draft a thank you email."
              </p>
            </div>
            <div className="rounded-lg bg-elevated p-4">
              <p className="text-xs text-muted mb-2">Your AI assistant automatically:</p>
              <ol className="text-sm text-secondary space-y-1 list-decimal list-inside">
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
          : 'bg-surface border border-border text-secondary hover:text-primary hover:border-accent/50'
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
    <div className="rounded-lg border border-border bg-surface overflow-hidden">
      <button
        onClick={() => setExpanded(!expanded)}
        className="w-full flex items-start justify-between p-4 text-left"
      >
        <div className="flex-1 min-w-0">
          <div className="flex items-center gap-2 mb-1">
            <code className="text-sm font-mono font-medium text-accent">
              {tool.name}
            </code>
          </div>
          <p className="text-base text-secondary">{tool.description}</p>
        </div>
        <ChevronDown
          className={cn(
            'h-4 w-4 text-muted transition-transform ml-4 mt-1 shrink-0',
            expanded && 'rotate-180'
          )}
        />
      </button>

      {expanded && (
        <div className="px-4 pb-4 border-t border-border pt-4 space-y-4">
          {/* Parameters */}
          {tool.parameters && tool.parameters.length > 0 && (
            <div>
              <h4 className="text-xs font-medium text-muted uppercase tracking-wide mb-2">
                Parameters
              </h4>
              <div className="space-y-2">
                {tool.parameters.map((param) => (
                  <div
                    key={param.name}
                    className="flex items-start gap-3 text-sm"
                  >
                    <code className="px-1.5 py-0.5 bg-elevated rounded text-primary font-mono shrink-0">
                      {param.name}
                    </code>
                    <div className="flex-1">
                      <div className="flex items-center gap-2 flex-wrap">
                        <span className="text-muted">{param.type}</span>
                        {param.required && (
                          <span className="text-xs text-warning">required</span>
                        )}
                      </div>
                      <p className="text-secondary">{param.description}</p>
                      {param.validValues && param.validValues.length > 0 && (
                        <div className="mt-1 flex flex-wrap gap-1">
                          {param.validValues.map((value) => (
                            <code
                              key={value}
                              className="px-1.5 py-0.5 text-xs bg-accent/10 text-accent rounded"
                            >
                              {value}
                            </code>
                          ))}
                        </div>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* No parameters */}
          {(!tool.parameters || tool.parameters.length === 0) && (
            <p className="text-sm text-muted">No parameters required</p>
          )}

          {/* Returns */}
          {tool.returns && (
            <div>
              <h4 className="text-xs font-medium text-muted uppercase tracking-wide mb-2">
                Returns
              </h4>
              <p className="text-sm text-secondary">{tool.returns}</p>
            </div>
          )}

          {/* Example */}
          {tool.example && (
            <div>
              <h4 className="text-xs font-medium text-muted uppercase tracking-wide mb-2">
                Example Prompt
              </h4>
              <div className="rounded-lg bg-elevated p-3">
                <p className="text-sm text-primary font-mono">{tool.example}</p>
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
