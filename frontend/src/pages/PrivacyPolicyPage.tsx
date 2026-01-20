import { Link } from 'react-router-dom';
import { Button } from '@/components/ui';
import { ArrowLeft } from 'lucide-react';

// Discord icon - lucide-react doesn't include it
function DiscordIcon({ className }: { className?: string }) {
  return (
    <svg className={className} viewBox="0 0 24 24" fill="currentColor">
      <path d="M20.317 4.37a19.791 19.791 0 0 0-4.885-1.515.074.074 0 0 0-.079.037c-.21.375-.444.864-.608 1.25a18.27 18.27 0 0 0-5.487 0 12.64 12.64 0 0 0-.617-1.25.077.077 0 0 0-.079-.037A19.736 19.736 0 0 0 3.677 4.37a.07.07 0 0 0-.032.027C.533 9.046-.32 13.58.099 18.057a.082.082 0 0 0 .031.057 19.9 19.9 0 0 0 5.993 3.03.078.078 0 0 0 .084-.028 14.09 14.09 0 0 0 1.226-1.994.076.076 0 0 0-.041-.106 13.107 13.107 0 0 1-1.872-.892.077.077 0 0 1-.008-.128 10.2 10.2 0 0 0 .372-.292.074.074 0 0 1 .077-.01c3.928 1.793 8.18 1.793 12.062 0a.074.074 0 0 1 .078.01c.12.098.246.198.373.292a.077.077 0 0 1-.006.127 12.299 12.299 0 0 1-1.873.892.077.077 0 0 0-.041.107c.36.698.772 1.362 1.225 1.993a.076.076 0 0 0 .084.028 19.839 19.839 0 0 0 6.002-3.03.077.077 0 0 0 .032-.054c.5-5.177-.838-9.674-3.549-13.66a.061.061 0 0 0-.031-.03zM8.02 15.33c-1.183 0-2.157-1.085-2.157-2.419 0-1.333.956-2.419 2.157-2.419 1.21 0 2.176 1.096 2.157 2.42 0 1.333-.956 2.418-2.157 2.418zm7.975 0c-1.183 0-2.157-1.085-2.157-2.419 0-1.333.955-2.419 2.157-2.419 1.21 0 2.176 1.096 2.157 2.42 0 1.333-.946 2.418-2.157 2.418z" />
    </svg>
  );
}

export function PrivacyPolicyPage() {
  return (
    <div className="min-h-screen bg-background">
      {/* Header */}
      <header className="border-b border-border">
        <div className="max-w-4xl mx-auto px-6 py-4 flex items-center justify-between">
          <Link to="/" className="flex items-center">
            <img src="/melting-logo.svg" alt="Melting" className="h-8 w-8" />
            <span className="text-xl font-semibold text-primary -ml-0.5">elting</span>
          </Link>
          <div className="flex items-center gap-6">
            <Link
              to="/blog"
              className="text-sm font-medium text-secondary hover:text-primary transition-colors"
            >
              Blog
            </Link>
            <Link
              to="/docs/mcp"
              className="text-sm font-medium text-secondary hover:text-primary transition-colors"
            >
              Docs
            </Link>
            <Button asChild>
              <Link to="/login">Log In</Link>
            </Button>
          </div>
        </div>
      </header>

      {/* Content */}
      <main className="max-w-4xl mx-auto px-6 py-12">
        <Link
          to="/"
          className="inline-flex items-center gap-2 text-sm text-secondary hover:text-primary transition-colors mb-8"
        >
          <ArrowLeft className="h-4 w-4" />
          Back to Home
        </Link>

        <h1 className="text-3xl font-bold text-primary mb-6">Privacy Policy</h1>
        <p className="text-secondary mb-8">Last updated: January 20, 2026</p>

        <div className="space-y-8 text-primary/80 text-base leading-relaxed">
          <section>
            <h2 className="text-2xl font-semibold text-primary mb-4">1. Introduction</h2>
            <p>
              Melting ("we," "our," or "us") is committed to protecting your privacy. This Privacy Policy explains how we collect, use, disclose, and safeguard your information when you use our job search automation platform at melting.live (the "Service").
            </p>
          </section>

          <section>
            <h2 className="text-2xl font-semibold text-primary mb-4">2. Information We Collect</h2>
            <div className="space-y-4">
              <div>
                <h3 className="font-semibold text-primary mb-2">Account Information</h3>
                <p>When you create an account, we collect your email address and password (stored securely using industry-standard hashing).</p>
              </div>
              <div>
                <h3 className="font-semibold text-primary mb-2">Profile Information</h3>
                <p>You may provide additional information such as your resume, job preferences, target companies, and career goals to personalize your experience.</p>
              </div>
              <div>
                <h3 className="font-semibold text-primary mb-2">Gmail Data (with your permission)</h3>
                <p>
                  If you connect your Gmail account, we access your email solely to:
                </p>
                <ul className="list-disc list-inside mt-2 space-y-1 ml-4">
                  <li>Send outreach emails on your behalf to contacts you specify</li>
                  <li>Read email threads to track responses and conversation history</li>
                </ul>
                <p className="mt-2">
                  We do not access emails unrelated to your job search activities. We do not sell, share, or use your email content for advertising purposes.
                </p>
              </div>
              <div>
                <h3 className="font-semibold text-primary mb-2">Usage Data</h3>
                <p>We collect information about how you interact with our Service, including pages visited, features used, and actions taken.</p>
              </div>
            </div>
          </section>

          <section>
            <h2 className="text-2xl font-semibold text-primary mb-4">3. How We Use Your Information</h2>
            <p>We use the information we collect to:</p>
            <ul className="list-disc list-inside mt-2 space-y-1 ml-4">
              <li>Provide and maintain the Service</li>
              <li>Track your job applications and outreach campaigns</li>
              <li>Send emails on your behalf when you initiate outreach</li>
              <li>Display conversation history and response tracking</li>
              <li>Improve and personalize your experience</li>
              <li>Communicate with you about your account and Service updates</li>
            </ul>
          </section>

          <section>
            <h2 className="text-2xl font-semibold text-primary mb-4">4. Data Storage and Security</h2>
            <p>
              Your data is stored securely using industry-standard encryption and security practices. We use secure cloud infrastructure (Google Cloud Platform) and implement appropriate technical and organizational measures to protect your personal information.
            </p>
            <p className="mt-4">
              Gmail OAuth tokens are encrypted at rest and are only used to perform actions you explicitly authorize within the Service.
            </p>
          </section>

          <section>
            <h2 className="text-2xl font-semibold text-primary mb-4">5. Data Sharing</h2>
            <p>We do not sell your personal information. We may share your information only in the following circumstances:</p>
            <ul className="list-disc list-inside mt-2 space-y-1 ml-4">
              <li><strong>Service Providers:</strong> With third-party vendors who assist in operating our Service (e.g., cloud hosting, analytics)</li>
              <li><strong>Legal Requirements:</strong> When required by law or to protect our rights</li>
              <li><strong>Business Transfers:</strong> In connection with a merger, acquisition, or sale of assets</li>
            </ul>
          </section>

          <section>
            <h2 className="text-2xl font-semibold text-primary mb-4">6. Your Rights and Choices</h2>
            <p>You have the right to:</p>
            <ul className="list-disc list-inside mt-2 space-y-1 ml-4">
              <li>Access, update, or delete your account information</li>
              <li>Disconnect your Gmail account at any time from the Settings page</li>
              <li>Request a copy of your data</li>
              <li>Delete your account and all associated data</li>
            </ul>
            <p className="mt-4">
              To exercise these rights, please contact us at{' '}
              <a href="mailto:davis@melting.live" className="text-accent hover:underline">
                davis@melting.live
              </a>
              .
            </p>
          </section>

          <section>
            <h2 className="text-2xl font-semibold text-primary mb-4">7. Data Retention</h2>
            <p>
              We retain your personal information for as long as your account is active or as needed to provide you the Service. You may request deletion of your account and data at any time.
            </p>
          </section>

          <section>
            <h2 className="text-2xl font-semibold text-primary mb-4">8. Third-Party Services</h2>
            <p>
              Our Service integrates with third-party services including Google (Gmail API) and Apollo.io (for contact enrichment). These services have their own privacy policies, and we encourage you to review them.
            </p>
          </section>

          <section>
            <h2 className="text-2xl font-semibold text-primary mb-4">9. Changes to This Policy</h2>
            <p>
              We may update this Privacy Policy from time to time. We will notify you of any changes by posting the new Privacy Policy on this page and updating the "Last updated" date.
            </p>
          </section>

          <section>
            <h2 className="text-2xl font-semibold text-primary mb-4">10. Contact Us</h2>
            <p>
              If you have questions about this Privacy Policy or our data practices, please contact us at:
            </p>
            <p className="mt-2">
              <a href="mailto:davis@melting.live" className="text-accent hover:underline">
                davis@melting.live
              </a>
            </p>
          </section>
        </div>
      </main>

      {/* Footer */}
      <footer className="py-8 px-6 border-t border-border mt-auto">
        <div className="max-w-4xl mx-auto flex flex-col md:flex-row items-center justify-between gap-4">
          <div className="text-secondary text-sm">
            &copy; {new Date().getFullYear()} Melting
          </div>
          <nav className="flex items-center gap-6 text-sm">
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
