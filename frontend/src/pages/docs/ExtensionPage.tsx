import { Link } from 'react-router-dom';
import {
  Download,
  Chrome,
  Settings,
  FolderOpen,
  CheckCircle,
  AlertCircle,
  RefreshCw,
  ArrowRight,
  ExternalLink,
  Puzzle,
} from 'lucide-react';
import { Button } from '@/components/ui';

export function ExtensionPage() {
  return (
    <div className="max-w-4xl">
      {/* Header */}
      <div className="mb-8">
        <div className="flex items-center gap-2 mb-4">
          <span className="px-2 py-0.5 text-xs font-medium bg-accent/10 text-accent rounded">
            Required for Auto-Apply
          </span>
        </div>
        <h1 className="text-3xl font-bold text-primary mb-4">
          Chrome Extension Setup
        </h1>
        <p className="text-lg text-secondary">
          The Melting Chrome extension enables your AI assistant to fill and submit job applications on your behalf.
          Follow these steps to install and connect the extension.
        </p>
      </div>

      {/* Why You Need It */}
      <section className="mb-10">
        <h2 className="text-xl font-semibold text-primary mb-4">Why You Need the Extension</h2>
        <div className="rounded-lg border border-border bg-surface p-6">
          <p className="text-secondary mb-4">
            The extension acts as a bridge between your AI assistant and job application forms.
            When you ask your AI to apply to a job, the extension:
          </p>
          <ul className="space-y-2 text-secondary">
            <li className="flex items-start gap-2">
              <CheckCircle className="h-5 w-5 text-success shrink-0 mt-0.5" />
              <span>Opens the application page in a new Chrome tab</span>
            </li>
            <li className="flex items-start gap-2">
              <CheckCircle className="h-5 w-5 text-success shrink-0 mt-0.5" />
              <span>Extracts all form fields (name, email, resume upload, etc.)</span>
            </li>
            <li className="flex items-start gap-2">
              <CheckCircle className="h-5 w-5 text-success shrink-0 mt-0.5" />
              <span>Fills the form with your information from your Melting profile</span>
            </li>
            <li className="flex items-start gap-2">
              <CheckCircle className="h-5 w-5 text-success shrink-0 mt-0.5" />
              <span>Submits the application when you give the final approval</span>
            </li>
          </ul>
        </div>
      </section>

      {/* Installation Steps */}
      <section className="mb-10">
        <h2 className="text-xl font-semibold text-primary mb-6">Installation Steps</h2>

        <div className="space-y-6">
          {/* Step 1: Download */}
          <div className="rounded-lg border border-border bg-surface p-6">
            <div className="flex items-start gap-4">
              <div className="flex items-center justify-center w-8 h-8 rounded-full bg-accent text-white font-semibold text-sm shrink-0">
                1
              </div>
              <div className="flex-1">
                <h3 className="text-lg font-medium text-primary mb-2 flex items-center gap-2">
                  <Download className="h-5 w-5" />
                  Download the Extension
                </h3>
                <p className="text-sm text-secondary mb-4">
                  Download the Melting extension package. The extension is currently in beta while we await
                  Chrome Web Store approval.
                </p>
                <div className="p-4 rounded-lg bg-elevated">
                  <p className="text-sm text-secondary mb-3">
                    Contact us to get access to the extension package:
                  </p>
                  <div className="flex flex-wrap gap-3">
                    <a
                      href="https://discord.gg/yDw9PcnGV3"
                      target="_blank"
                      rel="noopener noreferrer"
                      className="inline-flex items-center gap-2 px-3 py-2 rounded-md bg-surface border border-border text-sm text-primary hover:border-accent/50 transition-colors"
                    >
                      Join Discord
                      <ExternalLink className="h-3 w-3" />
                    </a>
                    <a
                      href="mailto:davis@melting.co"
                      className="inline-flex items-center gap-2 px-3 py-2 rounded-md bg-surface border border-border text-sm text-primary hover:border-accent/50 transition-colors"
                    >
                      Email Us
                      <ExternalLink className="h-3 w-3" />
                    </a>
                  </div>
                </div>
              </div>
            </div>
          </div>

          {/* Step 2: Open Extensions */}
          <div className="rounded-lg border border-border bg-surface p-6">
            <div className="flex items-start gap-4">
              <div className="flex items-center justify-center w-8 h-8 rounded-full bg-accent text-white font-semibold text-sm shrink-0">
                2
              </div>
              <div className="flex-1">
                <h3 className="text-lg font-medium text-primary mb-2 flex items-center gap-2">
                  <Chrome className="h-5 w-5" />
                  Open Chrome Extensions Page
                </h3>
                <p className="text-sm text-secondary mb-4">
                  In Chrome, go to the extensions management page.
                </p>
                <div className="space-y-3">
                  <div className="p-3 rounded-lg bg-elevated">
                    <p className="text-sm text-secondary mb-2">Option A: Type in address bar</p>
                    <code className="px-2 py-1 bg-surface rounded text-sm text-primary font-mono">
                      chrome://extensions
                    </code>
                  </div>
                  <div className="p-3 rounded-lg bg-elevated">
                    <p className="text-sm text-secondary mb-2">Option B: Navigate via menu</p>
                    <p className="text-sm text-muted">
                      Chrome menu (three dots) → Extensions → Manage Extensions
                    </p>
                  </div>
                </div>
              </div>
            </div>
          </div>

          {/* Step 3: Enable Developer Mode */}
          <div className="rounded-lg border border-border bg-surface p-6">
            <div className="flex items-start gap-4">
              <div className="flex items-center justify-center w-8 h-8 rounded-full bg-accent text-white font-semibold text-sm shrink-0">
                3
              </div>
              <div className="flex-1">
                <h3 className="text-lg font-medium text-primary mb-2 flex items-center gap-2">
                  <Settings className="h-5 w-5" />
                  Enable Developer Mode
                </h3>
                <p className="text-sm text-secondary mb-4">
                  Toggle on "Developer mode" in the top right corner of the extensions page.
                  This allows you to load unpacked extensions.
                </p>
                <div className="p-3 rounded-lg bg-amber-500/10 border border-amber-500/20">
                  <p className="text-sm text-secondary">
                    <strong className="text-primary">Note:</strong> Developer mode is safe to enable.
                    It's required for loading extensions not yet in the Chrome Web Store.
                  </p>
                </div>
              </div>
            </div>
          </div>

          {/* Step 4: Load Unpacked */}
          <div className="rounded-lg border border-border bg-surface p-6">
            <div className="flex items-start gap-4">
              <div className="flex items-center justify-center w-8 h-8 rounded-full bg-accent text-white font-semibold text-sm shrink-0">
                4
              </div>
              <div className="flex-1">
                <h3 className="text-lg font-medium text-primary mb-2 flex items-center gap-2">
                  <FolderOpen className="h-5 w-5" />
                  Load the Extension
                </h3>
                <p className="text-sm text-secondary mb-4">
                  Click "Load unpacked" and select the extension folder you downloaded.
                </p>
                <ol className="text-sm text-secondary space-y-2 list-decimal list-inside">
                  <li>Click the "Load unpacked" button (visible after enabling Developer mode)</li>
                  <li>Navigate to where you extracted the extension</li>
                  <li>Select the <code className="px-1.5 py-0.5 bg-elevated rounded">extension</code> folder</li>
                  <li>Click "Select" or "Open"</li>
                </ol>
              </div>
            </div>
          </div>

          {/* Step 5: Verify Installation */}
          <div className="rounded-lg border border-border bg-surface p-6">
            <div className="flex items-start gap-4">
              <div className="flex items-center justify-center w-8 h-8 rounded-full bg-accent text-white font-semibold text-sm shrink-0">
                5
              </div>
              <div className="flex-1">
                <h3 className="text-lg font-medium text-primary mb-2 flex items-center gap-2">
                  <Puzzle className="h-5 w-5" />
                  Verify Installation
                </h3>
                <p className="text-sm text-secondary mb-4">
                  You should see "Melting Auto-Apply" in your extensions list.
                  Pin it to your toolbar for easy access.
                </p>
                <div className="space-y-3">
                  <div className="flex items-center gap-3 p-3 rounded-lg bg-success/10 border border-success/20">
                    <CheckCircle className="h-5 w-5 text-success shrink-0" />
                    <p className="text-sm text-primary">
                      Extension should show as "Melting Auto-Apply" with an orange icon
                    </p>
                  </div>
                  <p className="text-sm text-muted">
                    Click the puzzle piece icon in Chrome's toolbar, then click the pin icon next to Melting
                    to keep it visible.
                  </p>
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Connecting to Melting */}
      <section className="mb-10">
        <h2 className="text-xl font-semibold text-primary mb-6">Connecting to Melting</h2>

        <div className="rounded-lg border border-border bg-surface p-6">
          <p className="text-secondary mb-4">
            The extension automatically connects using your Melting login session.
            No additional credentials needed.
          </p>

          <div className="space-y-4">
            <div className="flex items-start gap-3">
              <div className="flex items-center justify-center w-6 h-6 rounded-full bg-accent text-white font-semibold text-xs shrink-0">
                1
              </div>
              <div>
                <p className="text-sm font-medium text-primary">Log into Melting</p>
                <p className="text-sm text-muted">
                  Make sure you're logged into{' '}
                  <a href="https://melting.live" className="text-accent hover:underline">
                    melting.live
                  </a>
                </p>
              </div>
            </div>

            <div className="flex items-start gap-3">
              <div className="flex items-center justify-center w-6 h-6 rounded-full bg-accent text-white font-semibold text-xs shrink-0">
                2
              </div>
              <div>
                <p className="text-sm font-medium text-primary">Click the extension icon</p>
                <p className="text-sm text-muted">
                  Click the Melting icon in your Chrome toolbar
                </p>
              </div>
            </div>

            <div className="flex items-start gap-3">
              <div className="flex items-center justify-center w-6 h-6 rounded-full bg-accent text-white font-semibold text-xs shrink-0">
                3
              </div>
              <div>
                <p className="text-sm font-medium text-primary">Verify connection</p>
                <p className="text-sm text-muted">
                  The popup should show "Connected" with your email address
                </p>
              </div>
            </div>
          </div>

          <div className="mt-6 p-4 rounded-lg bg-success/10 border border-success/20">
            <div className="flex items-center gap-3">
              <CheckCircle className="h-5 w-5 text-success shrink-0" />
              <div>
                <p className="text-sm font-medium text-primary">You're ready to auto-apply!</p>
                <p className="text-sm text-muted">
                  The extension will now work with your AI assistant to fill job applications.
                </p>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Troubleshooting */}
      <section className="mb-10">
        <h2 className="text-xl font-semibold text-primary mb-6">Troubleshooting</h2>

        <div className="space-y-4">
          {/* Not logged in */}
          <div className="rounded-lg border border-border bg-surface p-5">
            <div className="flex items-start gap-3">
              <AlertCircle className="h-5 w-5 text-amber-500 shrink-0 mt-0.5" />
              <div>
                <h4 className="font-medium text-primary mb-1">"Not logged in" message</h4>
                <p className="text-sm text-secondary mb-2">
                  The extension can't find your Melting session.
                </p>
                <ul className="text-sm text-muted space-y-1 list-disc list-inside">
                  <li>Go to <a href="https://melting.live" className="text-accent hover:underline">melting.live</a> and log in</li>
                  <li>Make sure you're using the same Chrome profile</li>
                  <li>Try refreshing the page, then click the extension again</li>
                </ul>
              </div>
            </div>
          </div>

          {/* Disconnected */}
          <div className="rounded-lg border border-border bg-surface p-5">
            <div className="flex items-start gap-3">
              <AlertCircle className="h-5 w-5 text-amber-500 shrink-0 mt-0.5" />
              <div>
                <h4 className="font-medium text-primary mb-1">"Disconnected" status</h4>
                <p className="text-sm text-secondary mb-2">
                  The WebSocket connection to Melting was interrupted.
                </p>
                <ul className="text-sm text-muted space-y-1 list-disc list-inside">
                  <li>Refresh any Melting page to re-establish the connection</li>
                  <li>Check your internet connection</li>
                  <li>Try restarting Chrome</li>
                </ul>
              </div>
            </div>
          </div>

          {/* Extension not working */}
          <div className="rounded-lg border border-border bg-surface p-5">
            <div className="flex items-start gap-3">
              <RefreshCw className="h-5 w-5 text-amber-500 shrink-0 mt-0.5" />
              <div>
                <h4 className="font-medium text-primary mb-1">Extension not responding</h4>
                <p className="text-sm text-secondary mb-2">
                  If the extension seems frozen or unresponsive:
                </p>
                <ul className="text-sm text-muted space-y-1 list-disc list-inside">
                  <li>Go to chrome://extensions</li>
                  <li>Find "Melting Auto-Apply" and click the refresh icon</li>
                  <li>Or toggle it off and on again</li>
                </ul>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Coming Soon */}
      <section className="mb-10">
        <div className="rounded-lg border border-accent/30 bg-accent/5 p-6">
          <h3 className="text-lg font-semibold text-primary mb-2">
            Chrome Web Store Coming Soon
          </h3>
          <p className="text-secondary mb-4">
            We're working on getting the extension approved for the Chrome Web Store.
            Once approved, installation will be a single click - no Developer mode needed.
          </p>
          <p className="text-sm text-muted">
            Want to be notified when it's available? Join our{' '}
            <a
              href="https://discord.gg/yDw9PcnGV3"
              target="_blank"
              rel="noopener noreferrer"
              className="text-accent hover:underline"
            >
              Discord community
            </a>
            .
          </p>
        </div>
      </section>

      {/* Next Steps */}
      <section>
        <h2 className="text-xl font-semibold text-primary mb-4">Next Steps</h2>
        <div className="flex flex-wrap gap-3">
          <Button asChild>
            <Link to="/docs/mcp/auto-apply">
              Learn Auto-Apply
              <ArrowRight className="h-4 w-4 ml-2" />
            </Link>
          </Button>
          <Button variant="secondary" asChild>
            <Link to="/docs/mcp/setup">MCP Setup Guide</Link>
          </Button>
        </div>
      </section>
    </div>
  );
}
