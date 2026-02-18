import { motion } from 'framer-motion';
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
import { Badge } from '@/components/ui/badge';

const fade = {
  hidden: { opacity: 0, y: 12 },
  show: (i: number) => ({ opacity: 1, y: 0, transition: { delay: i * 0.08, duration: 0.4 } }),
};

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
    <div className="space-y-12">
      <motion.div variants={fade} initial="hidden" animate="show" custom={0} className="space-y-4">
        <h1 className="text-4xl font-bold tracking-tight text-foreground" style={{ fontFamily: "'Syne', sans-serif" }}>
          AI Workflows
        </h1>
        <p className="text-lg text-muted-foreground leading-relaxed max-w-2xl">
          Ask your AI assistant these prompts to trigger guided workflows.
          Just type naturally — no special commands needed.
        </p>
      </motion.div>

      {/* Available Workflows */}
      <motion.div variants={fade} initial="hidden" animate="show" custom={1}>
        <div className="flex items-center gap-3 mb-6">
          <div className="p-2 rounded-lg bg-primary/10 text-primary">
            <Sparkles className="h-5 w-5" />
          </div>
          <h2 className="text-xl font-semibold text-foreground">Available Now</h2>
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
      </motion.div>

      {/* Coming Soon */}
      {comingSoonWorkflows.length > 0 && (
        <motion.div variants={fade} initial="hidden" animate="show" custom={2}>
          <h2 className="text-xl font-semibold text-foreground mb-6">Coming Soon</h2>
          <div className="space-y-4 opacity-60">
            {comingSoonWorkflows.map((workflow) => {
              const Icon = WORKFLOW_ICONS[workflow.name] || Sparkles;
              return (
                <div
                  key={workflow.prompt}
                  className="rounded-xl border border-border bg-card/60 p-5"
                >
                  <div className="flex items-start gap-4">
                    <div className="w-9 h-9 rounded-lg bg-secondary/50 flex items-center justify-center text-muted-foreground shrink-0">
                      <Icon className="h-5 w-5" />
                    </div>
                    <div className="flex-1 min-w-0">
                      <div className="flex items-center gap-2 mb-1">
                        <span className="font-medium text-foreground">{workflow.name}</span>
                        <Badge variant="secondary" className="text-[10px]">Soon</Badge>
                      </div>
                      <p className="text-muted-foreground text-sm">{workflow.description}</p>
                    </div>
                  </div>
                </div>
              );
            })}
          </div>
        </motion.div>
      )}

      {/* Tips */}
      <motion.div variants={fade} initial="hidden" animate="show" custom={3}>
        <div className="rounded-xl border border-border bg-card/60 p-6">
          <h3 className="font-medium text-foreground mb-4">Tips for Using Workflows</h3>
          <ul className="space-y-3 text-base text-muted-foreground">
            <li className="flex items-start gap-2">
              <span className="text-primary">•</span>
              <span>
                Be specific with context:{' '}
                <code className="px-1.5 py-0.5 bg-secondary/50 rounded font-mono text-sm">
                  "Research Stripe for me — I'm interested in their payments team"
                </code>
              </span>
            </li>
            <li className="flex items-start gap-2">
              <span className="text-primary">•</span>
              <span>
                Combine requests naturally:{' '}
                <code className="px-1.5 py-0.5 bg-secondary/50 rounded font-mono text-sm">
                  "Research Notion and then draft an outreach email to their eng manager"
                </code>
              </span>
            </li>
            <li className="flex items-start gap-2">
              <span className="text-primary">•</span>
              <span>
                If your AI needs more info, it will ask clarifying questions
              </span>
            </li>
            <li className="flex items-start gap-2">
              <span className="text-primary">•</span>
              <span>
                You can phrase requests however feels natural — the AI understands intent
              </span>
            </li>
          </ul>
        </div>
      </motion.div>

      {/* Feedback */}
      <motion.div variants={fade} initial="hidden" animate="show" custom={4}>
        <div className="rounded-xl border border-primary/30 bg-primary/5 p-6 text-center">
          <h3 className="font-semibold text-foreground mb-2">Help us build more workflows</h3>
          <p className="text-sm text-muted-foreground mb-4">
            We're actively developing new guided workflows. Have an idea for one that would help your job search?
          </p>
          <a
            href="https://discord.gg/yDw9PcnGV3"
            target="_blank"
            rel="noopener noreferrer"
            className="inline-flex items-center gap-2 px-4 py-2 bg-primary text-primary-foreground rounded-lg text-sm font-medium hover:bg-primary/90 transition-colors"
          >
            Share feedback on Discord
          </a>
        </div>
      </motion.div>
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
    <div className="rounded-xl border border-border bg-card/60 overflow-hidden">
      <div className="p-5">
        <div className="flex items-start gap-4">
          <div className="w-9 h-9 rounded-lg bg-primary/10 flex items-center justify-center text-primary shrink-0">
            <Icon className="h-5 w-5" />
          </div>
          <div className="flex-1 min-w-0">
            <h3 className="font-medium text-foreground mb-1">{name}</h3>
            <p className="text-muted-foreground text-sm mb-3">{description}</p>
            <p className="text-xs text-muted-foreground mb-3">{details}</p>
            <code className="inline-block px-3 py-2 bg-card/80 border border-border rounded-lg text-sm text-foreground">
              "{prompt}"
            </code>
          </div>
        </div>
      </div>
    </div>
  );
}
