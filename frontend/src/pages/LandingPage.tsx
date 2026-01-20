import { Link } from 'react-router-dom';
import { Button } from '@/components/ui';
import {
  Building2,
  Search,
  Kanban,
  Users,
  Bell,
  Mail,
  Newspaper,
  Zap,
  MessageSquare,
  ArrowRight,
  Send,
  Clock,
} from 'lucide-react';

// Discord icon - lucide-react doesn't include it
function DiscordIcon({ className }: { className?: string }) {
  return (
    <svg className={className} viewBox="0 0 24 24" fill="currentColor">
      <path d="M20.317 4.37a19.791 19.791 0 0 0-4.885-1.515.074.074 0 0 0-.079.037c-.21.375-.444.864-.608 1.25a18.27 18.27 0 0 0-5.487 0 12.64 12.64 0 0 0-.617-1.25.077.077 0 0 0-.079-.037A19.736 19.736 0 0 0 3.677 4.37a.07.07 0 0 0-.032.027C.533 9.046-.32 13.58.099 18.057a.082.082 0 0 0 .031.057 19.9 19.9 0 0 0 5.993 3.03.078.078 0 0 0 .084-.028 14.09 14.09 0 0 0 1.226-1.994.076.076 0 0 0-.041-.106 13.107 13.107 0 0 1-1.872-.892.077.077 0 0 1-.008-.128 10.2 10.2 0 0 0 .372-.292.074.074 0 0 1 .077-.01c3.928 1.793 8.18 1.793 12.062 0a.074.074 0 0 1 .078.01c.12.098.246.198.373.292a.077.077 0 0 1-.006.127 12.299 12.299 0 0 1-1.873.892.077.077 0 0 0-.041.107c.36.698.772 1.362 1.225 1.993a.076.076 0 0 0 .084.028 19.839 19.839 0 0 0 6.002-3.03.077.077 0 0 0 .032-.054c.5-5.177-.838-9.674-3.549-13.66a.061.061 0 0 0-.031-.03zM8.02 15.33c-1.183 0-2.157-1.085-2.157-2.419 0-1.333.956-2.419 2.157-2.419 1.21 0 2.176 1.096 2.157 2.42 0 1.333-.956 2.418-2.157 2.418zm7.975 0c-1.183 0-2.157-1.085-2.157-2.419 0-1.333.955-2.419 2.157-2.419 1.21 0 2.176 1.096 2.157 2.42 0 1.333-.946 2.418-2.157 2.418z" />
    </svg>
  );
}

export function LandingPage() {
  return (
    <div className="min-h-screen bg-background">
      {/* Header */}
      <header className="border-b border-border">
        <div className="max-w-6xl mx-auto px-6 py-4 flex items-center justify-between">
          <div className="flex items-center">
            <img src="/melting-logo.svg" alt="Melting" className="h-8 w-8" />
            <span className="text-xl font-semibold text-primary -ml-0.5">elting</span>
          </div>
          <div className="flex items-center gap-3 md:gap-6">
            <Link
              to="/about"
              className="hidden md:block text-sm font-medium text-secondary hover:text-primary transition-colors"
            >
              About
            </Link>
            <Link
              to="/blog"
              className="hidden md:block text-sm font-medium text-secondary hover:text-primary transition-colors"
            >
              Blog
            </Link>
            <Link
              to="/docs/mcp"
              className="hidden md:block text-sm font-medium text-secondary hover:text-primary transition-colors"
            >
              Docs
            </Link>
            <a
              href="https://discord.gg/yDw9PcnGV3"
              target="_blank"
              rel="noopener noreferrer"
              className="text-secondary hover:text-primary transition-colors"
              title="Join our Discord"
            >
              <DiscordIcon className="h-5 w-5" />
            </a>
            <Button asChild>
              <Link to="/login">Log In</Link>
            </Button>
          </div>
        </div>
      </header>

      {/* Hero Section */}
      <section className="py-20 px-6">
        <div className="max-w-4xl mx-auto text-center">
          {/* New feature badge */}
          <Link
            to="/docs/mcp"
            className="inline-flex items-center gap-2 px-4 py-2 rounded-full bg-accent/10 border border-accent/20 text-accent text-sm font-medium mb-6 hover:bg-accent/20 transition-colors"
          >
            <Zap className="h-4 w-4" />
            Works inside Claude, ChatGPT & Gemini
            <ArrowRight className="h-4 w-4" />
          </Link>

          <h1 className="text-4xl md:text-5xl font-bold text-primary mb-6">
            Your AI Job Search Agent
          </h1>
          <p className="text-xl text-secondary mb-10 max-w-2xl mx-auto">
            Melting organizes your job search, finds opportunities for you, and takes action on your behalf—all through conversation with your favorite AI assistant.
          </p>
          <div className="flex gap-4 justify-center">
            <Button size="lg" asChild>
              <Link to="/apply">Request Access</Link>
            </Button>
            <Button variant="outline" size="lg" asChild>
              <Link to="/login">Log In</Link>
            </Button>
          </div>
        </div>
      </section>

      {/* Core Features Section */}
      <section className="py-16 px-6 bg-surface">
        <div className="max-w-5xl mx-auto">
          <h3 className="text-2xl font-semibold text-primary mb-4 text-center">
            Everything You Need in One Place
          </h3>
          <p className="text-secondary text-base text-center mb-12 max-w-2xl mx-auto">
            No more scattered spreadsheets. Track every company, job, and contact—organized and always up to date.
          </p>
          <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-6">
            <FeatureCard
              icon={Building2}
              title="Track Companies"
              description="Build a curated list of target companies. Know your status at any moment."
            />
            <FeatureCard
              icon={Search}
              title="Discover Jobs"
              description="Melting scans job boards and career pages so opportunities come to you."
            />
            <FeatureCard
              icon={Kanban}
              title="Pipeline View"
              description="Kanban board to track applications from saved to offer."
            />
            <FeatureCard
              icon={Users}
              title="Find Contacts"
              description="Identify the right people to reach out to—turn cold applications into warm introductions."
            />
            <FeatureCard
              icon={Mail}
              title="Personalized Outreach"
              description="Send multi-step email sequences that feel personal, with drafts you review before sending."
            />
            <FeatureCardComingSoon
              icon={Send}
              title="Auto-Apply"
              description="Let Melting apply to jobs on your behalf. Review applications before they're submitted."
            />
          </div>
        </div>
      </section>

      {/* Signals & Intelligence Section */}
      <section className="py-16 px-6">
        <div className="max-w-5xl mx-auto">
          <div className="grid md:grid-cols-2 gap-12 items-center">
            <div>
              <h3 className="text-2xl font-semibold text-primary mb-4">
                Fresh Opportunities, Every Morning
              </h3>
              <p className="text-secondary text-base mb-6">
                Melting scans the web daily—tech news, job boards, funding announcements—so you don't have to. Know when your target companies are hiring, raising funding, or making news.
              </p>
              <ul className="space-y-4">
                <SignalItem
                  icon={Zap}
                  label="Hiring Signals"
                  description="Get alerted when companies post new roles"
                />
                <SignalItem
                  icon={Bell}
                  label="Funding News"
                  description="Track funding rounds and growth signals"
                />
                <SignalItem
                  icon={Newspaper}
                  label="Company News"
                  description="Auto-discover blog posts and press mentions"
                />
              </ul>
            </div>
            <div className="bg-surface rounded-lg border border-border p-6">
              <div className="text-xs font-medium text-secondary uppercase tracking-wide mb-4">
                Example Signals
              </div>
              <div className="space-y-3">
                <SignalExample type="hiring" company="Stripe" text="15 new engineering roles posted" />
                <SignalExample type="funding" company="Notion" text="Series C - $250M raised" />
                <SignalExample type="news" company="Linear" text="New blog: Building the future of project management" />
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Outreach Section */}
      <section className="py-16 px-6 bg-surface">
        <div className="max-w-5xl mx-auto">
          <div className="grid md:grid-cols-2 gap-12 items-center">
            <div className="order-2 md:order-1 bg-background rounded-lg border border-border p-6">
              <div className="text-xs font-medium text-secondary uppercase tracking-wide mb-4">
                Sequence Progress
              </div>
              <div className="space-y-4">
                <SequenceExample
                  name="Sarah Chen"
                  title="Engineering Manager"
                  step={2}
                  total={3}
                  status="Awaiting reply"
                />
                <SequenceExample
                  name="Mike Johnson"
                  title="VP Engineering"
                  step={1}
                  total={3}
                  status="Draft ready"
                />
              </div>
            </div>
            <div className="order-1 md:order-2">
              <h3 className="text-2xl font-semibold text-primary mb-4">
                Automated Outreach Sequences
              </h3>
              <p className="text-secondary text-base mb-6">
                Create multi-step email sequences that feel personal. Review drafts before they send, track responses, and manage conversations—all integrated with Gmail.
              </p>
              <ul className="space-y-3 text-secondary text-base">
                <li className="flex items-start gap-3">
                  <Mail className="h-5 w-5 text-accent mt-0.5" />
                  <span>Multi-step sequences with customizable timing</span>
                </li>
                <li className="flex items-start gap-3">
                  <Mail className="h-5 w-5 text-accent mt-0.5" />
                  <span>Review and edit drafts before sending</span>
                </li>
                <li className="flex items-start gap-3">
                  <Mail className="h-5 w-5 text-accent mt-0.5" />
                  <span>Auto-pause when contacts reply</span>
                </li>
              </ul>
            </div>
          </div>
        </div>
      </section>

      {/* AI Integration Section */}
      <section className="py-16 px-6">
        <div className="max-w-5xl mx-auto">
          <div className="grid md:grid-cols-2 gap-12 items-center">
            {/* Left - Mock Conversation */}
            <div className="bg-surface rounded-lg border border-border overflow-hidden">
              <div className="px-4 py-3 bg-elevated border-b border-border flex items-center gap-2">
                <div className="flex items-center gap-2">
                  <span className="text-sm font-medium text-secondary">Your AI Assistant</span>
                </div>
              </div>
              <div className="p-4 space-y-3">
                <ChatBubble type="user">What should I focus on today?</ChatBubble>
                <ChatBubble type="assistant">
                  Looking at your pipeline...{'\n\n'}
                  <strong>Priority Actions:</strong>{'\n'}
                  1. Follow up with Stripe (5 days){'\n'}
                  2. Linear deadline tomorrow{'\n'}
                  3. New: Notion posted 3 roles{'\n\n'}
                  Want me to help draft that follow-up?
                </ChatBubble>
              </div>
            </div>

            {/* Right - Benefits */}
            <div>
              <h3 className="text-2xl font-semibold text-primary mb-4">
                Works Inside Your Favorite AI
              </h3>
              <p className="text-secondary text-base mb-6">
                Melting connects to Claude, ChatGPT, and Gemini via MCP. Research companies,
                track applications, draft outreach—all through natural conversation without leaving your AI chat.
              </p>

              <div className="space-y-4 mb-6">
                <ClaudeFeatureItem
                  icon={MessageSquare}
                  title="Natural Conversation"
                  description="Just describe what you need"
                />
                <ClaudeFeatureItem
                  icon={Zap}
                  title="Takes Action"
                  description="Apply to jobs, send outreach, track progress"
                />
                <ClaudeFeatureItem
                  icon={Search}
                  title="Full Context"
                  description="Your AI sees your entire pipeline"
                />
                <ClaudeFeatureItem
                  icon={Clock}
                  title="Career Coaching"
                  description="Resume feedback, interview prep, strategy"
                />
              </div>

              <div className="flex flex-wrap gap-2 mb-6">
                <WorkflowBadge command="/review" />
                <WorkflowBadge command="/prep" />
                <WorkflowBadge command="/plan" />
                <WorkflowBadge command="/apply" />
              </div>

              <div className="flex gap-3">
                <Button asChild>
                  <Link to="/docs/mcp">
                    View Documentation
                    <ArrowRight className="h-4 w-4 ml-2" />
                  </Link>
                </Button>
                <Button variant="outline" asChild>
                  <Link to="/docs/mcp/getting-started">
                    Quick Start Guide
                  </Link>
                </Button>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Career Coaching Section */}
      <section className="py-16 px-6 bg-surface">
        <div className="max-w-4xl mx-auto text-center">
          <h3 className="text-2xl font-semibold text-primary mb-4">
            Career Coaching, Without the Price Tag
          </h3>
          <p className="text-secondary text-base mb-8 max-w-2xl mx-auto">
            Traditional career coaches charge hundreds to thousands of dollars. Melting delivers the same services—resume feedback, outreach strategy, interview prep—powered by AI.
          </p>
          <div className="grid md:grid-cols-3 gap-6 text-left">
            <div className="p-5 rounded-lg border border-border bg-background">
              <p className="text-3xl font-bold text-accent mb-2">Minutes</p>
              <p className="text-secondary text-base">
                AI can research a company, find contacts, and draft personalized outreach in minutes. What takes hours happens almost instantly.
              </p>
            </div>
            <div className="p-5 rounded-lg border border-border bg-background">
              <p className="text-3xl font-bold text-accent mb-2">24/7</p>
              <p className="text-secondary text-base">
                Your AI career coach is always available. Get help whenever you need it—late night or early morning.
              </p>
            </div>
            <div className="p-5 rounded-lg border border-border bg-background">
              <p className="text-3xl font-bold text-accent mb-2">Free</p>
              <p className="text-secondary text-base">
                If companies use AI to automate work, job seekers should have access to the same leverage.
              </p>
            </div>
          </div>
        </div>
      </section>

      {/* Why Melting Section */}
      <section className="py-16 px-6">
        <div className="max-w-4xl mx-auto">
          <h3 className="text-2xl font-semibold text-primary mb-8 text-center">
            Why "Melting"?
          </h3>
          <p className="text-secondary text-base text-center mb-6 max-w-2xl mx-auto">
            Most applications get filtered out by automated systems before a human ever sees them.
          </p>
          <p className="text-secondary text-base text-center max-w-2xl mx-auto">
            Melting helps you find and reach the right people at companies—turning cold applications into warm introductions.
          </p>
        </div>
      </section>

      {/* CTA Section */}
      <section className="py-16 px-6 bg-surface">
        <div className="max-w-4xl mx-auto text-center">
          <h3 className="text-2xl font-semibold text-primary mb-6">
            Ready to warm up your job search?
          </h3>
          <div className="flex gap-4 justify-center">
            <Button size="lg" asChild>
              <Link to="/login">Log In</Link>
            </Button>
            <Button variant="outline" size="lg" asChild>
              <Link to="/apply">Request Access</Link>
            </Button>
          </div>
        </div>
      </section>

      {/* Footer */}
      <footer className="py-8 px-6 border-t border-border">
        <div className="max-w-6xl mx-auto flex flex-col md:flex-row items-center justify-between gap-4">
          <div className="text-secondary text-sm">
            &copy; {new Date().getFullYear()} Melting
          </div>
          <nav className="flex flex-wrap justify-center items-center gap-x-4 gap-y-2 md:gap-6 text-sm">
            <Link to="/about" className="text-secondary hover:text-primary transition-colors">
              About
            </Link>
            <Link to="/blog" className="text-secondary hover:text-primary transition-colors">
              Blog
            </Link>
            <Link to="/docs/mcp" className="text-secondary hover:text-primary transition-colors">
              Docs
            </Link>
            <Link to="/privacy" className="text-secondary hover:text-primary transition-colors">
              Privacy
            </Link>
            <Link to="/terms" className="text-secondary hover:text-primary transition-colors">
              Terms
            </Link>
            <a
              href="https://discord.gg/yDw9PcnGV3"
              target="_blank"
              rel="noopener noreferrer"
              className="text-secondary hover:text-primary transition-colors flex items-center gap-1.5"
            >
              <DiscordIcon className="h-4 w-4" />
              Discord
            </a>
          </nav>
        </div>
      </footer>
    </div>
  );
}

function FeatureCard({
  icon: Icon,
  title,
  description,
}: {
  icon: React.ComponentType<{ className?: string }>;
  title: string;
  description: string;
}) {
  return (
    <div className="p-6 rounded-lg border border-border bg-background">
      <Icon className="h-8 w-8 text-accent mb-3" />
      <h4 className="font-medium text-primary mb-2">{title}</h4>
      <p className="text-secondary text-base">{description}</p>
    </div>
  );
}

function FeatureCardComingSoon({
  icon: Icon,
  title,
  description,
}: {
  icon: React.ComponentType<{ className?: string }>;
  title: string;
  description: string;
}) {
  return (
    <div className="p-6 rounded-lg border border-accent/30 bg-accent/5 relative">
      <span className="absolute top-3 right-3 px-2 py-0.5 text-xs font-medium bg-accent/10 text-accent rounded">
        Coming Soon
      </span>
      <Icon className="h-8 w-8 text-accent mb-3" />
      <h4 className="font-medium text-primary mb-2">{title}</h4>
      <p className="text-secondary text-base">{description}</p>
    </div>
  );
}

function SignalItem({
  icon: Icon,
  label,
  description,
}: {
  icon: React.ComponentType<{ className?: string }>;
  label: string;
  description: string;
}) {
  return (
    <li className="flex items-start gap-3">
      <div className="p-2 rounded-md bg-accent/10">
        <Icon className="h-4 w-4 text-accent" />
      </div>
      <div>
        <p className="font-medium text-primary">{label}</p>
        <p className="text-base text-secondary">{description}</p>
      </div>
    </li>
  );
}

function SignalExample({
  type,
  company,
  text,
}: {
  type: 'hiring' | 'funding' | 'news';
  company: string;
  text: string;
}) {
  const colors = {
    hiring: 'bg-success/10 text-success',
    funding: 'bg-warning/10 text-warning',
    news: 'bg-accent/10 text-accent',
  };
  const labels = {
    hiring: 'HIRING',
    funding: 'FUNDING',
    news: 'NEWS',
  };

  return (
    <div className="flex items-start gap-3 p-3 rounded-lg border border-border bg-background">
      <span className={`text-xs font-medium px-2 py-0.5 rounded ${colors[type]}`}>
        {labels[type]}
      </span>
      <div className="flex-1 min-w-0">
        <p className="text-sm font-medium text-primary">{company}</p>
        <p className="text-xs text-secondary">{text}</p>
      </div>
    </div>
  );
}

function SequenceExample({
  name,
  title,
  step,
  total,
  status,
}: {
  name: string;
  title: string;
  step: number;
  total: number;
  status: string;
}) {
  return (
    <div className="p-3 rounded-lg border border-border">
      <div className="flex items-center justify-between mb-2">
        <div>
          <p className="text-sm font-medium text-primary">{name}</p>
          <p className="text-xs text-secondary">{title}</p>
        </div>
        <span className="text-xs text-muted">Step {step}/{total}</span>
      </div>
      <div className="flex items-center gap-1 mb-2">
        {Array.from({ length: total }).map((_, i) => (
          <div
            key={i}
            className={`h-1.5 flex-1 rounded-full ${
              i < step ? 'bg-accent' : 'bg-border'
            }`}
          />
        ))}
      </div>
      <p className="text-xs text-secondary">{status}</p>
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
    <div className={`flex ${type === 'user' ? 'justify-end' : 'justify-start'}`}>
      <div
        className={`max-w-[85%] rounded-lg px-3 py-2 text-sm whitespace-pre-wrap ${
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

function ClaudeFeatureItem({
  icon: Icon,
  title,
  description,
}: {
  icon: React.ComponentType<{ className?: string }>;
  title: string;
  description: string;
}) {
  return (
    <div className="flex items-center gap-3">
      <div className="p-1.5 rounded-md bg-accent/10">
        <Icon className="h-4 w-4 text-accent" />
      </div>
      <div>
        <span className="text-base font-medium text-primary">{title}</span>
        <span className="text-base text-muted ml-2">— {description}</span>
      </div>
    </div>
  );
}

function WorkflowBadge({ command }: { command: string }) {
  return (
    <span className="px-2.5 py-1 rounded-full text-xs font-mono bg-surface border border-border text-secondary">
      {command}
    </span>
  );
}
