import { Link } from 'react-router-dom';
import {
  Building2,
  Briefcase,
  Users,
  Mail,
  User,
  ListOrdered,
  TrendingUp,
  ArrowRight,
  MessageSquare,
  Zap,
  Shield,
  Search,
} from 'lucide-react';
import { Button } from '@/components/ui';
import { TOOL_CATEGORIES, MCP_WORKFLOWS } from '@/lib/mcp-content';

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

export function MCPOverviewPage() {
  return (
    <div className="max-w-4xl">
      {/* Hero */}
      <div className="mb-12">
        <div className="flex items-center gap-2 mb-4">
          <span className="px-2 py-0.5 text-xs font-medium bg-accent/10 text-accent rounded">
            Beta
          </span>
        </div>
        <h1 className="text-3xl sm:text-4xl font-bold text-primary mb-4">
          LLMs + Melting
        </h1>
        <p className="text-lg text-secondary mb-6">
          Connect your LLM of choice (ChatGPT, Claude, Gemini) to your Melting account and supercharge your job search
          with conversational AI. Research companies, track applications, draft outreach,
          and get personalized recommendations—all through natural conversation. Now with{' '}
          <Link to="/docs/mcp/auto-apply" className="text-accent hover:underline">
            Auto-Apply
          </Link>!
        </p>
        <div className="flex flex-wrap gap-3">
          <Button asChild>
            <Link to="/docs/mcp/getting-started">
              Get Started
              <ArrowRight className="h-4 w-4 ml-2" />
            </Link>
          </Button>
          <Button variant="secondary" asChild>
            <Link to="/docs/mcp/setup">View Setup Guide</Link>
          </Button>
        </div>
      </div>

      {/* What is MCP */}
      <section className="mb-12">
        <h2 className="text-xl font-semibold text-primary mb-4">What is MCP?</h2>
        <div className="rounded-lg border border-border bg-surface p-6">
          <p className="text-secondary text-base mb-4">
            <strong className="text-primary">Model Context Protocol (MCP)</strong> is an open
            standard that allows AI assistants to securely connect to external tools and data
            sources. Think of it as giving your LLM superpowers—instead of just chatting, now it
            can actually do things for you!
          </p>
          <p className="text-secondary text-base">
            When you connect Melting via MCP, your LLM can access your job search data, research
            companies, track applications, draft + send personalized emails, and more. It's like having
            a job search assistant that knows your entire pipeline.
          </p>
        </div>
      </section>

      {/* Key Benefits */}
      <section className="mb-12">
        <h2 className="text-xl font-semibold text-primary mb-6">Why Connect to an LLM?</h2>
        <div className="grid sm:grid-cols-2 gap-4">
          <BenefitCard
            icon={MessageSquare}
            title="Natural Conversation"
            description="Just talk to an LLM. No need to navigate menus or remember commands."
          />
          <BenefitCard
            icon={Zap}
            title="Instant Actions"
            description="Your AI assistant can track companies, update your pipeline, and draft emails directly."
          />
          <BenefitCard
            icon={Search}
            title="Full Context"
            description="Your AI assistant sees your entire pipeline, preferences, and history for smarter suggestions."
          />
          <BenefitCard
            icon={Shield}
            title="Your Subscription"
            description="Uses your existing Melting account. No additional fees beyond a pro account with existing LLMs."
          />
        </div>
      </section>

      {/* Tool Categories */}
      <section className="mb-12">
        <div className="flex items-center justify-between mb-6">
          <h2 className="text-xl font-semibold text-primary">Available Tools</h2>
          <Link
            to="/docs/mcp/tools"
            className="text-sm text-accent hover:underline flex items-center gap-1"
          >
            View all tools
            <ArrowRight className="h-3 w-3" />
          </Link>
        </div>
        <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-4">
          {Object.entries(TOOL_CATEGORIES).map(([key, category]) => {
            const Icon = CATEGORY_ICONS[key as keyof typeof CATEGORY_ICONS];
            return (
              <Link
                key={key}
                to="/docs/mcp/tools"
                className="rounded-lg border border-border bg-surface p-4 hover:border-accent/50 transition-colors group"
              >
                <div className="flex items-start gap-3">
                  <div className="p-2 rounded-md bg-accent/10 text-accent">
                    <Icon className="h-4 w-4" />
                  </div>
                  <div>
                    <h3 className="font-medium text-primary group-hover:text-accent transition-colors">
                      {category.name}
                    </h3>
                    <p className="text-base text-secondary mt-1">{category.description}</p>
                  </div>
                </div>
              </Link>
            );
          })}
        </div>
      </section>

      {/* Workflows */}
      <section className="mb-12">
        <div className="flex items-center justify-between mb-6">
          <h2 className="text-xl font-semibold text-primary">Workflow Commands</h2>
          <Link
            to="/docs/mcp/workflows"
            className="text-sm text-accent hover:underline flex items-center gap-1"
          >
            View all workflows
            <ArrowRight className="h-3 w-3" />
          </Link>
        </div>
        <p className="text-secondary text-base mb-4">
          Ask your AI assistant naturally to trigger guided workflows.
        </p>
        <div className="flex flex-wrap gap-2">
          {MCP_WORKFLOWS.filter(w => w.status === 'available').map((workflow) => (
            <Link
              key={workflow.name}
              to="/docs/mcp/workflows"
              className="px-3 py-1.5 rounded-full text-sm bg-surface border border-border hover:border-accent/50 text-secondary hover:text-accent transition-colors"
            >
              {workflow.name}
            </Link>
          ))}
        </div>
      </section>

      {/* Example Conversation */}
      <section className="mb-12">
        <h2 className="text-xl font-semibold text-primary mb-6">Example Conversation</h2>
        <div className="rounded-lg border border-border bg-surface overflow-hidden">
          <div className="px-4 py-3 bg-elevated border-b border-border">
            <span className="text-sm font-medium text-secondary">Claude</span>
          </div>
          <div className="p-4 space-y-4">
            <ChatBubble type="user">
              What should I focus on today for my job search?
            </ChatBubble>
            <ChatBubble type="assistant">
              Looking at your pipeline and recent activity...{'\n\n'}
              <strong>Priority Actions:</strong>{'\n'}
              1. <strong>Follow up with Stripe</strong> - Sarah hasn't replied in 5 days{'\n'}
              2. <strong>Review Linear job</strong> - Deadline tomorrow{'\n'}
              3. <strong>New signal: Notion</strong> - 3 senior eng roles posted{'\n\n'}
              Want me to help draft that follow-up to Sarah?
            </ChatBubble>
            <ChatBubble type="user">
              Yes, draft a friendly follow-up
            </ChatBubble>
            <ChatBubble type="assistant">
              I've drafted a follow-up email for Sarah. Here's what I have...
            </ChatBubble>
          </div>
        </div>
        <div className="mt-4 text-center">
          <Link
            to="/docs/mcp/examples"
            className="text-sm text-accent hover:underline inline-flex items-center gap-1"
          >
            See more examples
            <ArrowRight className="h-3 w-3" />
          </Link>
        </div>
      </section>

      {/* Quick Start */}
      <section>
        <div className="rounded-lg border border-accent/30 bg-accent/5 p-6">
          <h2 className="text-lg font-semibold text-primary mb-2">Ready to get started?</h2>
          <p className="text-secondary text-base mb-4">
            Set up the LLM + Melting integration in about 5 minutes. You'll need Claude Pro, ChatGPT Plus, or Google AI Pro account
            and a Melting account.
          </p>
          <Button asChild>
            <Link to="/docs/mcp/getting-started">
              Start Setup
              <ArrowRight className="h-4 w-4 ml-2" />
            </Link>
          </Button>
        </div>
      </section>
    </div>
  );
}

function BenefitCard({
  icon: Icon,
  title,
  description,
}: {
  icon: React.ComponentType<{ className?: string }>;
  title: string;
  description: string;
}) {
  return (
    <div className="rounded-lg border border-border bg-surface p-4">
      <div className="flex items-start gap-3">
        <div className="p-2 rounded-md bg-accent/10 text-accent">
          <Icon className="h-4 w-4" />
        </div>
        <div>
          <h3 className="font-medium text-primary">{title}</h3>
          <p className="text-base text-secondary mt-1">{description}</p>
        </div>
      </div>
    </div>
  );
}

function ChatBubble({
  type,
  children,
}: {
  type: 'user' | 'assistant';
  children: React.ReactNode;
}) {
  return (
    <div
      className={`flex ${type === 'user' ? 'justify-end' : 'justify-start'}`}
    >
      <div
        className={`max-w-[85%] rounded-lg px-4 py-2 text-sm whitespace-pre-wrap ${
          type === 'user'
            ? 'bg-accent text-white'
            : 'bg-elevated text-primary'
        }`}
      >
        {children}
      </div>
    </div>
  );
}
