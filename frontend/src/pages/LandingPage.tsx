import { Button } from '@/components/ui/button';

interface LandingPageProps {
  onLoginClick: () => void;
  onApplyClick: () => void;
}

export function LandingPage({ onLoginClick, onApplyClick }: LandingPageProps) {
  return (
    <div className="min-h-screen bg-background">
      {/* Header */}
      <header className="border-b border-border">
        <div className="max-w-6xl mx-auto px-6 py-4 flex items-center justify-between">
          <h1 className="text-xl font-semibold text-primary">melting</h1>
          <Button onClick={onLoginClick}>Log In</Button>
        </div>
      </header>

      {/* Hero Section */}
      <section className="py-20 px-6">
        <div className="max-w-4xl mx-auto text-center">
          <h2 className="text-4xl md:text-5xl font-bold text-primary mb-6">
            Your AI-Powered Job Search Partner
          </h2>
          <p className="text-xl text-secondary mb-10 max-w-2xl mx-auto">
            Melting automates the tedious parts of job hunting so you can focus on landing your dream role.
          </p>
          <div className="flex gap-4 justify-center">
            <Button onClick={onLoginClick} size="lg">
              Log In
            </Button>
            <Button variant="outline" size="lg" onClick={onApplyClick}>
              Apply for Access
            </Button>
          </div>
        </div>
      </section>

      {/* What is Melting Section */}
      <section className="py-16 px-6 bg-surface">
        <div className="max-w-4xl mx-auto">
          <h3 className="text-2xl font-semibold text-primary mb-8 text-center">
            What is Melting?
          </h3>
          <div className="grid md:grid-cols-2 gap-6">
            <FeatureItem
              title="Track Target Companies"
              description="Build a list of companies you're interested in and keep everything organized in one place."
            />
            <FeatureItem
              title="Discover Job Openings"
              description="Automatically find relevant job postings at your tracked companies."
            />
            <FeatureItem
              title="Find the Right Contacts"
              description="Identify decision makers and potential advocates at each company."
            />
            <FeatureItem
              title="Draft Personalized Outreach"
              description="Create tailored messages that stand out from generic applications."
            />
            <FeatureItem
              title="AI Research Assistant"
              description="Deep dive into any company with an AI agent that knows everything about them."
            />
            <FeatureItem
              title="Streamlined Workflow"
              description="From discovery to outreach, manage your entire job search in one platform."
            />
          </div>
        </div>
      </section>

      {/* Why Melting Section */}
      <section className="py-16 px-6">
        <div className="max-w-4xl mx-auto">
          <h3 className="text-2xl font-semibold text-primary mb-8 text-center">
            Why "Melting"?
          </h3>
          <p className="text-secondary text-center mb-8 max-w-2xl mx-auto">
            Melting isn't about clicking "Apply" on job postings. It's about turning cold leads into warm connections.
          </p>
          <p className="text-secondary text-center max-w-2xl mx-auto">
            Instead of being another anonymous applicant, Melting helps you build real relationships at your target companies—researching the right people, crafting personalized outreach, and warming up opportunities before you ever submit an application.
          </p>
        </div>
      </section>

      {/* Who is it for Section */}
      <section className="py-16 px-6 bg-surface">
        <div className="max-w-4xl mx-auto">
          <h3 className="text-2xl font-semibold text-primary mb-8 text-center">
            Who is it for?
          </h3>
          <p className="text-secondary text-center mb-8 max-w-2xl mx-auto">
            Melting is built for job seekers who want to:
          </p>
          <ul className="space-y-4 max-w-xl mx-auto">
            <ListItem>Take a proactive approach to their job search</ListItem>
            <ListItem>Build meaningful relationships at target companies</ListItem>
            <ListItem>Stand out from other applicants</ListItem>
            <ListItem>Save hours on research and outreach</ListItem>
          </ul>
        </div>
      </section>

      {/* How to Get Access Section */}
      <section className="py-16 px-6">
        <div className="max-w-4xl mx-auto text-center">
          <h3 className="text-2xl font-semibold text-primary mb-6">
            How to Get Access
          </h3>
          <p className="text-secondary mb-8 max-w-2xl mx-auto">
            We're currently in private beta. To request access:
          </p>
          <div className="space-y-4 max-w-md mx-auto text-left mb-10">
            <Step number={1}>Click "Apply for Access" below</Step>
            <Step number={2}>Tell us about your job search</Step>
            <Step number={3}>We'll review your application and reach out</Step>
          </div>
          <Button variant="outline" size="lg" onClick={onApplyClick}>
            Apply for Access
          </Button>
        </div>
      </section>

      {/* Footer */}
      <footer className="py-8 px-6 border-t border-border">
        <div className="max-w-6xl mx-auto text-center text-secondary text-sm">
          &copy; 2025 Melting
        </div>
      </footer>
    </div>
  );
}

function FeatureItem({ title, description }: { title: string; description: string }) {
  return (
    <div className="p-6 rounded-lg border border-border bg-background">
      <h4 className="font-medium text-primary mb-2">{title}</h4>
      <p className="text-secondary text-sm">{description}</p>
    </div>
  );
}

function ListItem({ children }: { children: React.ReactNode }) {
  return (
    <li className="flex items-start gap-3 text-secondary">
      <span className="text-accent mt-1">•</span>
      <span>{children}</span>
    </li>
  );
}

function Step({ number, children }: { number: number; children: React.ReactNode }) {
  return (
    <div className="flex items-start gap-4">
      <span className="flex-shrink-0 w-8 h-8 rounded-full bg-accent text-white flex items-center justify-center text-sm font-medium">
        {number}
      </span>
      <span className="text-secondary pt-1">{children}</span>
    </div>
  );
}
