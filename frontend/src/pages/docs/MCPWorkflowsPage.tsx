import { MCP_WORKFLOWS } from '@/lib/mcp-content';
import {
  User,
  Building2,
  Mail,
  Briefcase,
  Calendar,
  UserCheck,
  Target,
  Sparkles,
} from 'lucide-react';

const WORKFLOW_ICONS: Record<string, React.ComponentType<{ className?: string }>> = {
  'Profile Builder': User,
  'Company Research': Building2,
  'Job Discovery': Briefcase,
  'Outreach & Sequences': Mail,
  'Daily Review': Calendar,
  'Interview Prep': UserCheck,
  'Target Discovery': Target,
};

export function MCPWorkflowsPage() {
  const availableWorkflows = MCP_WORKFLOWS.filter(w => w.status === 'available');
  const comingSoonWorkflows = MCP_WORKFLOWS.filter(w => w.status === 'coming_soon');

  return (
    <div className="max-w-4xl">
      <h1 className="text-3xl font-bold text-primary mb-4">AI Workflows</h1>
      <p className="text-lg text-secondary mb-8">
        Ask your AI assistant these prompts to trigger guided workflows.
        Just type naturally — no special commands needed.
      </p>

      {/* Available Workflows */}
      <section className="mb-10">
        <div className="flex items-center gap-2 mb-6">
          <Sparkles className="h-5 w-5 text-accent" />
          <h2 className="text-xl font-semibold text-primary">Available Now</h2>
        </div>
        <div className="space-y-4">
          {availableWorkflows.map((workflow) => {
            const Icon = WORKFLOW_ICONS[workflow.name] || Sparkles;
            return (
              <WorkflowCard
                key={workflow.prompt}
                icon={Icon}
                prompt={workflow.prompt}
                name={workflow.name}
                description={workflow.description}
                details={workflow.details}
              />
            );
          })}
        </div>
      </section>

      {/* Coming Soon */}
      {comingSoonWorkflows.length > 0 && (
        <section className="mb-10">
          <h2 className="text-xl font-semibold text-primary mb-6">Coming Soon</h2>
          <div className="space-y-4 opacity-60">
            {comingSoonWorkflows.map((workflow) => {
              const Icon = WORKFLOW_ICONS[workflow.name] || Sparkles;
              return (
                <div
                  key={workflow.prompt}
                  className="rounded-lg border border-border bg-surface p-4"
                >
                  <div className="flex items-start gap-4">
                    <div className="p-2 rounded-md bg-elevated text-muted shrink-0">
                      <Icon className="h-5 w-5" />
                    </div>
                    <div className="flex-1 min-w-0">
                      <div className="flex items-center gap-2 mb-1">
                        <span className="font-medium text-primary">{workflow.name}</span>
                        <span className="px-1.5 py-0.5 text-xs bg-elevated rounded text-muted">
                          Soon
                        </span>
                      </div>
                      <p className="text-secondary text-sm">{workflow.description}</p>
                    </div>
                  </div>
                </div>
              );
            })}
          </div>
        </section>
      )}

      {/* Tips */}
      <section className="mt-12">
        <div className="rounded-lg border border-border bg-surface p-6">
          <h3 className="font-medium text-primary mb-3">Tips for Using Workflows</h3>
          <ul className="space-y-2 text-base text-secondary">
            <li className="flex items-start gap-2">
              <span className="text-accent">•</span>
              <span>
                Be specific with context:{' '}
                <code className="px-1.5 py-0.5 bg-elevated rounded font-mono text-sm">
                  "Research Stripe for me — I'm interested in their payments team"
                </code>
              </span>
            </li>
            <li className="flex items-start gap-2">
              <span className="text-accent">•</span>
              <span>
                Combine requests naturally:{' '}
                <code className="px-1.5 py-0.5 bg-elevated rounded font-mono text-sm">
                  "Research Notion and then draft an outreach email to their eng manager"
                </code>
              </span>
            </li>
            <li className="flex items-start gap-2">
              <span className="text-accent">•</span>
              <span>
                If your AI needs more info, it will ask clarifying questions
              </span>
            </li>
            <li className="flex items-start gap-2">
              <span className="text-accent">•</span>
              <span>
                You can phrase requests however feels natural — the AI understands intent
              </span>
            </li>
          </ul>
        </div>
      </section>

      {/* Feedback */}
      <section className="mt-8">
        <div className="rounded-lg border border-accent/30 bg-accent/5 p-6 text-center">
          <h3 className="font-medium text-primary mb-2">Help us build more workflows</h3>
          <p className="text-sm text-secondary mb-4">
            We're actively developing new guided workflows. Have an idea for one that would help your job search?
          </p>
          <a
            href="https://discord.gg/yDw9PcnGV3"
            target="_blank"
            rel="noopener noreferrer"
            className="inline-flex items-center gap-2 px-4 py-2 bg-accent text-white rounded-lg text-sm font-medium hover:bg-accent/90 transition-colors"
          >
            Share feedback on Discord
          </a>
        </div>
      </section>
    </div>
  );
}

function WorkflowCard({
  icon: Icon,
  prompt,
  name,
  description,
  details,
}: {
  icon: React.ComponentType<{ className?: string }>;
  prompt: string;
  name: string;
  description: string;
  details: string;
}) {
  return (
    <div className="rounded-lg border border-border bg-surface overflow-hidden">
      <div className="p-4">
        <div className="flex items-start gap-4">
          <div className="p-2 rounded-md bg-accent/10 text-accent shrink-0">
            <Icon className="h-5 w-5" />
          </div>
          <div className="flex-1 min-w-0">
            <h3 className="font-medium text-primary mb-1">{name}</h3>
            <p className="text-secondary text-sm mb-3">{description}</p>
            <p className="text-xs text-muted mb-3">{details}</p>
            <code className="inline-block px-3 py-2 bg-elevated rounded text-sm text-primary">
              "{prompt}"
            </code>
          </div>
        </div>
      </div>
    </div>
  );
}
