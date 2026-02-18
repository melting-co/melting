import { Link } from 'react-router-dom';
import { ArrowLeft } from 'lucide-react';
import { PublicLayout } from '@/components/layout';

export function PrivacyPolicyPage() {
  return (
    <PublicLayout>
      <div className="max-w-4xl mx-auto px-6 py-12">
        <Link
          to="/"
          className="inline-flex items-center gap-2 text-sm text-muted-foreground hover:text-foreground transition-colors mb-8"
        >
          <ArrowLeft className="h-4 w-4" />
          Back to Home
        </Link>

        <h1 className="text-3xl font-bold text-foreground mb-6">Privacy Policy</h1>
        <p className="text-muted-foreground mb-8">Last updated: February 3, 2026</p>

        <div className="space-y-8 text-foreground/80 text-base leading-relaxed">
          <section>
            <h2 className="text-2xl font-semibold text-foreground mb-4">1. Introduction</h2>
            <p>
              Melting ("we," "our," or "us") is committed to protecting your privacy. This Privacy Policy explains how we collect, use, disclose, and safeguard your information when you use our job search automation platform at melting.live (the "Service").
            </p>
          </section>

          <section>
            <h2 className="text-2xl font-semibold text-foreground mb-4">2. Information We Collect</h2>
            <div className="space-y-4">
              <div>
                <h3 className="font-semibold text-foreground mb-2">Account Information</h3>
                <p>When you create an account, we collect your email address and password (stored securely using industry-standard hashing).</p>
              </div>
              <div>
                <h3 className="font-semibold text-foreground mb-2">Profile Information</h3>
                <p>You may provide additional information such as your resume, job preferences, target companies, and career goals to personalize your experience.</p>
              </div>
              <div>
                <h3 className="font-semibold text-foreground mb-2">Gmail Data (with your permission)</h3>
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
                <h3 className="font-semibold text-foreground mb-2">Usage Data</h3>
                <p>We collect information about how you interact with our Service, including pages visited, features used, and actions taken.</p>
              </div>
            </div>
          </section>

          <section>
            <h2 className="text-2xl font-semibold text-foreground mb-4">3. How We Use Your Information</h2>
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
            <h2 className="text-2xl font-semibold text-foreground mb-4">4. Data Storage and Security</h2>
            <p>
              Your data is stored securely using industry-standard encryption and security practices. We use secure cloud infrastructure (Google Cloud Platform) and implement appropriate technical and organizational measures to protect your personal information.
            </p>
            <p className="mt-4">
              Gmail OAuth tokens are encrypted at rest and are only used to perform actions you explicitly authorize within the Service.
            </p>
          </section>

          <section>
            <h2 className="text-2xl font-semibold text-foreground mb-4">5. Data Sharing</h2>
            <p>We do not sell your personal information. We may share your information only in the following circumstances:</p>
            <ul className="list-disc list-inside mt-2 space-y-1 ml-4">
              <li><strong>Service Providers:</strong> With third-party vendors who assist in operating our Service (e.g., cloud hosting, analytics)</li>
              <li><strong>Legal Requirements:</strong> When required by law or to protect our rights</li>
              <li><strong>Business Transfers:</strong> In connection with a merger, acquisition, or sale of assets</li>
            </ul>
          </section>

          <section>
            <h2 className="text-2xl font-semibold text-foreground mb-4">6. Your Rights and Choices</h2>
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
            <h2 className="text-2xl font-semibold text-foreground mb-4">7. Data Retention</h2>
            <p>
              We retain your personal information for as long as your account is active or as needed to provide you the Service. You may request deletion of your account and data at any time.
            </p>
          </section>

          <section>
            <h2 className="text-2xl font-semibold text-foreground mb-4">8. Chrome Extension (Auto-Apply)</h2>
            <p>
              The Melting Auto-Apply Chrome extension enables AI-assisted job application filling. When you install and use the extension:
            </p>
            <div className="space-y-4 mt-4">
              <div>
                <h3 className="font-semibold text-foreground mb-2">What the Extension Accesses</h3>
                <ul className="list-disc list-inside space-y-1 ml-4">
                  <li><strong>Job application forms:</strong> The extension reads form fields on job application pages to enable AI-assisted filling</li>
                  <li><strong>Session authentication:</strong> Uses your Melting session cookie to securely connect to our backend</li>
                  <li><strong>Active tab:</strong> Only interacts with tabs when you explicitly request an application through your AI assistant</li>
                </ul>
              </div>
              <div>
                <h3 className="font-semibold text-foreground mb-2">How Data is Used</h3>
                <ul className="list-disc list-inside space-y-1 ml-4">
                  <li>Form field data is sent to Melting servers to enable AI-assisted filling with your profile information</li>
                  <li>Filled form data may be saved as drafts so you can return to applications later</li>
                  <li>No form data is shared with third parties or used for advertising</li>
                </ul>
              </div>
              <div>
                <h3 className="font-semibold text-foreground mb-2">User Control</h3>
                <p>
                  The extension only activates when you explicitly request an application through your AI assistant. You always review filled forms before submission, and nothing is submitted without your approval.
                </p>
              </div>
            </div>
          </section>

          <section>
            <h2 className="text-2xl font-semibold text-foreground mb-4">9. Third-Party Services</h2>
            <p>
              Our Service integrates with third-party services including Google (Gmail API) and Apollo.io (for contact enrichment). These services have their own privacy policies, and we encourage you to review them.
            </p>
          </section>

          <section>
            <h2 className="text-2xl font-semibold text-foreground mb-4">10. Changes to This Policy</h2>
            <p>
              We may update this Privacy Policy from time to time. We will notify you of any changes by posting the new Privacy Policy on this page and updating the "Last updated" date.
            </p>
          </section>

          <section>
            <h2 className="text-2xl font-semibold text-foreground mb-4">11. Contact Us</h2>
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
      </div>
    </PublicLayout>
  );
}
