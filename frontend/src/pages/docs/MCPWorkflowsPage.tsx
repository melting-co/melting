import { MCP_WORKFLOWS } from '@/lib/mcp-content';
import {
  Calendar,
  UserCheck,
  ListTodo,
  Flame,
  Mail,
  User,
  Target,
} from 'lucide-react';

const WORKFLOW_ICONS: Record<string, React.ComponentType<{ className?: string }>> = {
  '/review': Calendar,
  '/prep': UserCheck,
  '/plan': ListTodo,
  '/hot': Flame,
  '/outreach': Mail,
  '/profile': User,
  '/targets': Target,
};

export function MCPWorkflowsPage() {
  return (
    <div className="max-w-4xl">
      <h1 className="text-3xl font-bold text-primary mb-4">Workflow Commands</h1>
      <p className="text-lg text-secondary mb-8">
        Use these slash commands to quickly accomplish common job search tasks.
        Just type the command in Claude Desktop to get started.
      </p>

      {/* Quick Reference */}
      <section className="mb-10">
        <h2 className="text-xl font-semibold text-primary mb-4">Quick Reference</h2>
        <div className="rounded-lg border border-border bg-surface overflow-hidden">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-border bg-elevated">
                <th className="text-left px-4 py-3 font-medium text-secondary">Command</th>
                <th className="text-left px-4 py-3 font-medium text-secondary">Description</th>
              </tr>
            </thead>
            <tbody>
              {MCP_WORKFLOWS.map((workflow, index) => (
                <tr
                  key={workflow.command}
                  className={index < MCP_WORKFLOWS.length - 1 ? 'border-b border-border' : ''}
                >
                  <td className="px-4 py-3">
                    <code className="px-2 py-1 bg-elevated rounded font-mono text-accent">
                      {workflow.command}
                    </code>
                  </td>
                  <td className="px-4 py-3 text-secondary">{workflow.description}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      {/* Detailed Workflows */}
      <section>
        <h2 className="text-xl font-semibold text-primary mb-6">Workflow Details</h2>
        <div className="space-y-6">
          {MCP_WORKFLOWS.map((workflow) => {
            const Icon = WORKFLOW_ICONS[workflow.command] || ListTodo;
            return (
              <WorkflowCard
                key={workflow.command}
                icon={Icon}
                command={workflow.command}
                name={workflow.name}
                description={workflow.description}
                details={workflow.details}
                example={workflow.example}
              />
            );
          })}
        </div>
      </section>

      {/* Tips */}
      <section className="mt-12">
        <div className="rounded-lg border border-border bg-surface p-6">
          <h3 className="font-medium text-primary mb-3">Tips for Using Workflows</h3>
          <ul className="space-y-2 text-base text-secondary">
            <li className="flex items-start gap-2">
              <span className="text-accent">•</span>
              <span>
                You can add context after the command:{' '}
                <code className="px-1.5 py-0.5 bg-elevated rounded font-mono">
                  /prep for my Google interview tomorrow at 2pm
                </code>
              </span>
            </li>
            <li className="flex items-start gap-2">
              <span className="text-accent">•</span>
              <span>
                Workflows can be combined:{' '}
                <code className="px-1.5 py-0.5 bg-elevated rounded font-mono">
                  /review and then help me with /outreach
                </code>
              </span>
            </li>
            <li className="flex items-start gap-2">
              <span className="text-accent">•</span>
              <span>
                If a workflow doesn't have enough data, Claude will ask clarifying questions
              </span>
            </li>
            <li className="flex items-start gap-2">
              <span className="text-accent">•</span>
              <span>
                You don't have to use the exact command—describe what you want and Claude
                will figure it out
              </span>
            </li>
          </ul>
        </div>
      </section>

      {/* Best Practices */}
      <section className="mt-8">
        <h2 className="text-xl font-semibold text-primary mb-4">Suggested Daily Workflow</h2>
        <div className="rounded-lg border border-accent/30 bg-accent/5 p-6">
          <ol className="space-y-4">
            <li className="flex gap-3">
              <span className="flex items-center justify-center w-6 h-6 rounded-full bg-accent text-white text-sm font-medium shrink-0">
                1
              </span>
              <div>
                <p className="font-medium text-primary">Morning: /review</p>
                <p className="text-base text-secondary mt-0.5">
                  Start your day by reviewing your pipeline and getting prioritized tasks
                </p>
              </div>
            </li>
            <li className="flex gap-3">
              <span className="flex items-center justify-center w-6 h-6 rounded-full bg-accent text-white text-sm font-medium shrink-0">
                2
              </span>
              <div>
                <p className="font-medium text-primary">Mid-day: /outreach</p>
                <p className="text-base text-secondary mt-0.5">
                  Review and approve pending email drafts
                </p>
              </div>
            </li>
            <li className="flex gap-3">
              <span className="flex items-center justify-center w-6 h-6 rounded-full bg-accent text-white text-sm font-medium shrink-0">
                3
              </span>
              <div>
                <p className="font-medium text-primary">Before interviews: /prep</p>
                <p className="text-base text-secondary mt-0.5">
                  Get a comprehensive prep guide for upcoming interviews
                </p>
              </div>
            </li>
            <li className="flex gap-3">
              <span className="flex items-center justify-center w-6 h-6 rounded-full bg-accent text-white text-sm font-medium shrink-0">
                4
              </span>
              <div>
                <p className="font-medium text-primary">Weekly: /plan + /targets</p>
                <p className="text-base text-secondary mt-0.5">
                  Plan your week and discover new companies to track
                </p>
              </div>
            </li>
          </ol>
        </div>
      </section>
    </div>
  );
}

function WorkflowCard({
  icon: Icon,
  command,
  name,
  description,
  details,
  example,
}: {
  icon: React.ComponentType<{ className?: string }>;
  command: string;
  name: string;
  description: string;
  details: string;
  example?: string;
}) {
  return (
    <div className="rounded-lg border border-border bg-surface overflow-hidden">
      <div className="p-4">
        <div className="flex items-start gap-4">
          <div className="p-2 rounded-md bg-accent/10 text-accent shrink-0">
            <Icon className="h-5 w-5" />
          </div>
          <div className="flex-1 min-w-0">
            <div className="flex items-center gap-3 mb-1">
              <code className="text-lg font-mono font-semibold text-accent">
                {command}
              </code>
              <span className="text-sm text-secondary">—</span>
              <span className="text-sm font-medium text-primary">{name}</span>
            </div>
            <p className="text-secondary text-base mb-3">{description}</p>
            <p className="text-sm text-muted">{details}</p>
          </div>
        </div>
      </div>
      {example && (
        <div className="px-4 pb-4">
          <div className="rounded-lg bg-elevated p-3">
            <p className="text-xs text-muted mb-1">Example:</p>
            <p className="text-sm font-mono text-primary">{example}</p>
          </div>
        </div>
      )}
    </div>
  );
}
