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
} from 'lucide-react';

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
          <Button asChild>
            <Link to="/login">Log In</Link>
          </Button>
        </div>
      </header>

      {/* Hero Section */}
      <section className="py-20 px-6">
        <div className="max-w-4xl mx-auto text-center">
          <h2 className="text-4xl md:text-5xl font-bold text-primary mb-6">
            Turn Cold Companies Into Warm Opportunities
          </h2>
          <p className="text-xl text-secondary mb-10 max-w-2xl mx-auto">
            Track companies, discover jobs, monitor signals, and run personalized outreach—all from one platform.
          </p>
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

      {/* Core Features Section */}
      <section className="py-16 px-6 bg-surface">
        <div className="max-w-5xl mx-auto">
          <h3 className="text-2xl font-semibold text-primary mb-4 text-center">
            Your Command Center for Job Hunting
          </h3>
          <p className="text-secondary text-center mb-12 max-w-2xl mx-auto">
            Everything you need to run a strategic, relationship-first job search.
          </p>
          <div className="grid md:grid-cols-2 lg:grid-cols-4 gap-6">
            <FeatureCard
              icon={Building2}
              title="Track Companies"
              description="Build a curated list of target companies and keep everything organized."
            />
            <FeatureCard
              icon={Search}
              title="Discover Jobs"
              description="Auto-discover relevant openings at your tracked companies."
            />
            <FeatureCard
              icon={Kanban}
              title="Pipeline View"
              description="Kanban board to track applications from saved to offer."
            />
            <FeatureCard
              icon={Users}
              title="Find Contacts"
              description="Identify the right people to reach out to at each company."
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
                Stay Ahead with Real-Time Signals
              </h3>
              <p className="text-secondary mb-6">
                Know when your target companies are hiring, raising funding, or making news—so you can time your outreach perfectly.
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
              <p className="text-secondary mb-6">
                Create multi-step email sequences that feel personal. Review drafts before they send, track responses, and manage conversations—all integrated with Gmail.
              </p>
              <ul className="space-y-3 text-secondary">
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

      {/* Why Melting Section */}
      <section className="py-16 px-6">
        <div className="max-w-4xl mx-auto">
          <h3 className="text-2xl font-semibold text-primary mb-8 text-center">
            Why "Melting"?
          </h3>
          <p className="text-secondary text-center mb-6 max-w-2xl mx-auto">
            The best opportunities come from warm connections, not cold applications.
          </p>
          <p className="text-secondary text-center max-w-2xl mx-auto">
            Melting helps you turn cold companies into warm opportunities—by tracking the right signals, finding the right people, and building real relationships before you ever hit "apply."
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
        <div className="max-w-6xl mx-auto text-center text-secondary text-sm">
          &copy; {new Date().getFullYear()} Melting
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
      <p className="text-secondary text-sm">{description}</p>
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
        <p className="text-sm text-secondary">{description}</p>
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
