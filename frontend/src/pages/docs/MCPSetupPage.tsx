import { useState } from 'react';
import { Link } from 'react-router-dom';
import {
  AlertCircle,
  ExternalLink,
  ChevronDown,
} from 'lucide-react';
import { MCP_SERVER_URL, MCP_PLATFORMS, type McpPlatform } from '@/lib/mcp-content';
import { cn } from '@/lib/utils';

export function MCPSetupPage() {
  const [selectedPlatform, setSelectedPlatform] = useState<McpPlatform>('claude');

  return (
    <div className="max-w-3xl">
      <h1 className="text-3xl font-bold text-primary mb-4">Setup Guide</h1>
      <p className="text-lg text-secondary mb-8">
        Detailed instructions for connecting AI assistants to Melting via MCP,
        including troubleshooting common issues.
      </p>

      {/* Platform Selector */}
      <section className="mb-10">
        <h2 className="text-xl font-semibold text-primary mb-4">Choose Your Platform</h2>
        <div className="grid grid-cols-3 gap-3">
          {(Object.entries(MCP_PLATFORMS) as [McpPlatform, typeof MCP_PLATFORMS[McpPlatform]][]).map(([key, platform]) => (
            <button
              key={key}
              onClick={() => setSelectedPlatform(key)}
              className={cn(
                'p-4 rounded-lg border text-left transition-all',
                selectedPlatform === key
                  ? 'border-accent bg-accent/5'
                  : 'border-border bg-surface hover:border-accent/50'
              )}
            >
              <div className="font-medium text-primary">{platform.name}</div>
              <div className="text-sm text-muted mt-1">{platform.cost}</div>
            </button>
          ))}
        </div>
        <p className="text-sm text-muted mt-3">
          {MCP_PLATFORMS[selectedPlatform].description}
        </p>
      </section>

      {/* Table of Contents */}
      <nav className="mb-10 p-4 rounded-lg border border-border bg-surface">
        <p className="text-sm font-medium text-secondary mb-3">On this page</p>
        <ul className="space-y-2 text-sm">
          <li>
            <a href="#requirements" className="text-accent hover:underline">
              Requirements
            </a>
          </li>
          <li>
            <a href="#configure" className="text-accent hover:underline">
              Configure {MCP_PLATFORMS[selectedPlatform].name}
            </a>
          </li>
          <li>
            <a href="#verify" className="text-accent hover:underline">
              Verify Connection
            </a>
          </li>
          <li>
            <a href="#troubleshooting" className="text-accent hover:underline">
              Troubleshooting
            </a>
          </li>
        </ul>
      </nav>

      {/* Requirements */}
      <section id="requirements" className="mb-12">
        <h2 className="text-xl font-semibold text-primary mb-4">Requirements</h2>
        <div className="space-y-4">
          {/* Platform-specific requirements */}
          {selectedPlatform === 'claude' && (
            <>
              <div className="rounded-lg border border-border bg-surface p-4">
                <h3 className="font-medium text-primary mb-2">Claude (Desktop, Web, or Claude Code)</h3>
                <p className="text-base text-secondary mb-2">
                  MCP works with Claude Desktop app, Claude on the web, or Claude Code CLI.
                </p>
                <a
                  href="https://claude.ai/download"
                  target="_blank"
                  rel="noopener noreferrer"
                  className="text-sm text-accent hover:underline inline-flex items-center gap-1"
                >
                  Download Claude Desktop
                  <ExternalLink className="h-3 w-3" />
                </a>
              </div>

              <div className="rounded-lg border border-border bg-surface p-4">
                <h3 className="font-medium text-primary mb-2">Claude Pro Subscription</h3>
                <p className="text-base text-secondary">
                  MCP features require a Claude Pro subscription (~$20/month).
                  The free tier does not support MCP connections.
                </p>
              </div>
            </>
          )}

          {selectedPlatform === 'chatgpt' && (
            <>
              <div className="rounded-lg border border-border bg-surface p-4">
                <h3 className="font-medium text-primary mb-2">ChatGPT Pro or Plus</h3>
                <p className="text-base text-secondary mb-2">
                  MCP support requires a ChatGPT Pro or Plus subscription (~$20/month) to access Developer Mode.
                </p>
                <a
                  href="https://chat.openai.com"
                  target="_blank"
                  rel="noopener noreferrer"
                  className="text-sm text-accent hover:underline inline-flex items-center gap-1"
                >
                  ChatGPT
                  <ExternalLink className="h-3 w-3" />
                </a>
              </div>

              <div className="rounded-lg border border-border bg-surface p-4">
                <h3 className="font-medium text-primary mb-2">Developer Mode Access</h3>
                <p className="text-base text-secondary">
                  Developer Mode must be enabled in your ChatGPT settings. This is available to Pro/Plus subscribers.
                </p>
              </div>
            </>
          )}

          {selectedPlatform === 'gemini' && (
            <>
              <div className="rounded-lg border border-border bg-surface p-4">
                <h3 className="font-medium text-primary mb-2">Gemini</h3>
                <p className="text-base text-secondary mb-2">
                  Access Gemini at gemini.google.com or via the Gemini app.
                </p>
                <a
                  href="https://gemini.google.com"
                  target="_blank"
                  rel="noopener noreferrer"
                  className="text-sm text-accent hover:underline inline-flex items-center gap-1"
                >
                  Open Gemini
                  <ExternalLink className="h-3 w-3" />
                </a>
              </div>

              <div className="rounded-lg border border-border bg-surface p-4">
                <h3 className="font-medium text-primary mb-2">Google AI Pro Subscription</h3>
                <p className="text-base text-secondary">
                  MCP features require a Google AI Pro subscription (~$20/month).
                </p>
              </div>
            </>
          )}

          <div className="rounded-lg border border-border bg-surface p-4">
            <h3 className="font-medium text-primary mb-2">Melting Account</h3>
            <p className="text-base text-secondary">
              You need an active Melting account.{' '}
              <Link to="/apply" className="text-accent hover:underline">
                Request access
              </Link>{' '}
              if you don't have one yet.
            </p>
          </div>
        </div>
      </section>

      {/* Configure - Platform Specific */}
      <section id="configure" className="mb-12">
        <h2 className="text-xl font-semibold text-primary mb-4">
          Configure {MCP_PLATFORMS[selectedPlatform].name}
        </h2>

        {/* Claude Setup */}
        {selectedPlatform === 'claude' && (
          <div className="space-y-6">
            <div>
              <h3 className="font-medium text-primary mb-3">1. Open Connectors settings</h3>
              <p className="text-secondary">
                Go to <strong>Settings → Connectors</strong> in Claude (Desktop, Web, or Claude Code).
              </p>
            </div>

            <div>
              <h3 className="font-medium text-primary mb-3">2. Add custom connector</h3>
              <p className="text-secondary mb-3">
                Click <strong>"Add custom connector"</strong> at the bottom of the Connectors section.
              </p>
            </div>

            <div>
              <h3 className="font-medium text-primary mb-3">3. Enter the connector details</h3>
              <p className="text-secondary mb-3">
                Fill in the following fields:
              </p>
              <div className="rounded-lg border border-border bg-surface p-4 space-y-3">
                <div className="flex items-center gap-3">
                  <span className="text-sm text-muted w-16">Name:</span>
                  <code className="px-2 py-1 bg-elevated rounded font-mono text-primary">Melting</code>
                </div>
                <div className="flex items-center gap-3">
                  <span className="text-sm text-muted w-16">URL:</span>
                  <code className="px-2 py-1 bg-elevated rounded font-mono text-primary text-sm">{MCP_SERVER_URL}</code>
                </div>
              </div>
              <p className="text-sm text-muted mt-3">
                Click <strong>"Add"</strong> to save the connector.
              </p>
            </div>

            <div>
              <h3 className="font-medium text-primary mb-3">4. Authorize access</h3>
              <p className="text-secondary">
                When prompted, log in to your Melting account and grant Claude permission to access your data.
                You can revoke access anytime from Settings → Connectors in Melting.
              </p>
            </div>

            <div>
              <h3 className="font-medium text-primary mb-3">5. Enable in conversations</h3>
              <p className="text-secondary">
                In a new conversation, click the <strong>"+"</strong> button (bottom left), select <strong>"Connectors"</strong>,
                and toggle Melting on to use it in that chat.
              </p>
            </div>
          </div>
        )}

        {/* ChatGPT Setup */}
        {selectedPlatform === 'chatgpt' && (
          <div className="space-y-6">
            <div>
              <h3 className="font-medium text-primary mb-3">1. Enable Developer Mode</h3>
              <p className="text-secondary mb-3">
                Go to <strong>Settings → Apps → Advanced settings</strong> and toggle on <strong>Developer mode</strong>.
              </p>
              <div className="rounded-lg border border-warning/30 bg-warning/5 p-4">
                <p className="text-sm text-secondary">
                  <strong>Note:</strong> Developer Mode requires a ChatGPT Pro or Plus subscription (~$20/month).
                  If you don't see this option, upgrade your account first.
                </p>
              </div>
            </div>

            <div>
              <h3 className="font-medium text-primary mb-3">2. Add Melting as an MCP Connector</h3>
              <p className="text-secondary mb-3">
                In ChatGPT's connector/app settings, add a new MCP server with the following:
              </p>
              <div className="rounded-lg border border-border bg-surface p-4 space-y-3">
                <div className="flex items-center gap-3">
                  <span className="text-sm text-muted w-16">Name:</span>
                  <code className="px-2 py-1 bg-elevated rounded font-mono text-primary">Melting</code>
                </div>
                <div className="flex items-center gap-3">
                  <span className="text-sm text-muted w-16">URL:</span>
                  <code className="px-2 py-1 bg-elevated rounded font-mono text-primary text-sm">{MCP_SERVER_URL}</code>
                </div>
              </div>
              <p className="text-sm text-muted mt-3">
                ChatGPT will automatically discover the OAuth endpoints and prompt you to authenticate.
              </p>
            </div>

            <div>
              <h3 className="font-medium text-primary mb-3">3. Authorize Access</h3>
              <p className="text-secondary">
                When prompted, log in to your Melting account and grant ChatGPT permission to access your data.
                You can revoke access anytime from Settings → Connectors in Melting.
              </p>
            </div>

            <div>
              <h3 className="font-medium text-primary mb-3">4. For Workspace/Team Accounts</h3>
              <p className="text-secondary">
                If you're on a Business, Enterprise, or Edu plan, a workspace admin must first enable Developer Mode
                from <strong>Workspace Settings → Permissions & Roles</strong>.
              </p>
            </div>
          </div>
        )}

        {/* Gemini Setup */}
        {selectedPlatform === 'gemini' && (
          <div className="space-y-6">
            <div>
              <h3 className="font-medium text-primary mb-3">1. Subscribe to Google AI Pro</h3>
              <p className="text-secondary mb-3">
                MCP support requires a Google AI Pro subscription (~$20/month).
              </p>
              <a
                href="https://gemini.google/subscriptions/"
                target="_blank"
                rel="noopener noreferrer"
                className="text-sm text-accent hover:underline inline-flex items-center gap-1"
              >
                View Google AI Pro plans
                <ExternalLink className="h-3 w-3" />
              </a>
            </div>

            <div>
              <h3 className="font-medium text-primary mb-3">2. Enable MCP connectors</h3>
              <p className="text-secondary mb-3">
                In Gemini settings, navigate to the MCP/Extensions section and enable custom connectors.
              </p>
            </div>

            <div>
              <h3 className="font-medium text-primary mb-3">3. Add Melting as an MCP connector</h3>
              <p className="text-secondary mb-3">
                Add a new MCP server with the following:
              </p>
              <div className="rounded-lg border border-border bg-surface p-4 space-y-3">
                <div className="flex items-center gap-3">
                  <span className="text-sm text-muted w-16">Name:</span>
                  <code className="px-2 py-1 bg-elevated rounded font-mono text-primary">Melting</code>
                </div>
                <div className="flex items-center gap-3">
                  <span className="text-sm text-muted w-16">URL:</span>
                  <code className="px-2 py-1 bg-elevated rounded font-mono text-primary text-sm">{MCP_SERVER_URL}</code>
                </div>
              </div>
              <p className="text-sm text-muted mt-3">
                Gemini will use OAuth to authenticate when you first connect.
              </p>
            </div>

            <div>
              <h3 className="font-medium text-primary mb-3">4. Authorize access</h3>
              <p className="text-secondary">
                When prompted, log in to your Melting account and grant Gemini permission to access your data.
                You can revoke access anytime from Settings → Connectors in Melting.
              </p>
            </div>
          </div>
        )}
      </section>

      {/* Verify */}
      <section id="verify" className="mb-12">
        <h2 className="text-xl font-semibold text-primary mb-4">Verify Connection</h2>
        <p className="text-secondary mb-4">
          After completing the setup, test the connection by asking about your Melting data:
        </p>
        <div className="space-y-3">
          <div className="rounded-lg bg-elevated p-4">
            <p className="text-sm text-muted mb-2">Try saying:</p>
            <p className="font-mono text-primary">"Show me my tracked companies"</p>
          </div>
          <div className="rounded-lg bg-elevated p-4">
            <p className="text-sm text-muted mb-2">Or:</p>
            <p className="font-mono text-primary">"What's in my job pipeline?"</p>
          </div>
        </div>
        <p className="text-sm text-muted mt-4">
          If the AI can access your Melting data (or reports that you don't have any
          tracked items yet), the connection is working correctly.
        </p>
      </section>

      {/* Troubleshooting */}
      <section id="troubleshooting" className="mb-12">
        <h2 className="text-xl font-semibold text-primary mb-4">Troubleshooting</h2>
        <div className="space-y-4">
          {selectedPlatform === 'claude' && (
            <>
              <TroubleshootingItem title="Claude doesn't recognize Melting tools">
                <ul className="list-disc list-inside space-y-1 text-sm text-secondary">
                  <li>Make sure you enabled the Melting connector for the conversation (click "+" → Connectors)</li>
                  <li>Verify the connector shows as "Connected" in Settings → Connectors</li>
                  <li>Try disconnecting and reconnecting the connector</li>
                </ul>
              </TroubleshootingItem>

              <TroubleshootingItem title="Can't find 'Add custom connector'">
                <ul className="list-disc list-inside space-y-1 text-sm text-secondary">
                  <li>Verify you have a Claude Pro subscription</li>
                  <li>Custom connectors require Pro, Max, Team, or Enterprise plans</li>
                  <li>For Team/Enterprise, ask your admin to add the connector first</li>
                </ul>
              </TroubleshootingItem>
            </>
          )}

          {selectedPlatform === 'chatgpt' && (
            <>
              <TroubleshootingItem title="Can't find Developer Mode">
                <ul className="list-disc list-inside space-y-1 text-sm text-secondary">
                  <li>Verify you have a ChatGPT Pro or Plus subscription</li>
                  <li>For team accounts, ask your workspace admin to enable Developer Mode</li>
                  <li>Try refreshing the page or logging out and back in</li>
                </ul>
              </TroubleshootingItem>

              <TroubleshootingItem title="MCP connector not connecting">
                <ul className="list-disc list-inside space-y-1 text-sm text-secondary">
                  <li>Verify the URL is exactly: https://melting.live/mcp</li>
                  <li>Check that Developer Mode is enabled in Settings</li>
                  <li>Try removing and re-adding the connector</li>
                </ul>
              </TroubleshootingItem>
            </>
          )}

          {selectedPlatform === 'gemini' && (
            <>
              <TroubleshootingItem title="Can't find MCP settings in Gemini">
                <ul className="list-disc list-inside space-y-1 text-sm text-secondary">
                  <li>Verify you have a Google AI Pro subscription</li>
                  <li>MCP connectors may be in Settings → Extensions or a similar section</li>
                  <li>Try refreshing the page or logging out and back in</li>
                </ul>
              </TroubleshootingItem>

              <TroubleshootingItem title="MCP connector not connecting">
                <ul className="list-disc list-inside space-y-1 text-sm text-secondary">
                  <li>Verify the URL is exactly: https://melting.live/mcp</li>
                  <li>Check that MCP connectors are enabled in Gemini settings</li>
                  <li>Try removing and re-adding the connector</li>
                </ul>
              </TroubleshootingItem>
            </>
          )}

          <TroubleshootingItem title="Authentication errors">
            <ul className="list-disc list-inside space-y-1 text-sm text-secondary">
              <li>Try disconnecting and reconnecting in Settings → Connectors</li>
              <li>Clear your browser cookies for melting.live and try again</li>
              <li>Verify your Melting account is active</li>
            </ul>
          </TroubleshootingItem>

          <TroubleshootingItem title="Connection works but some tools fail">
            <ul className="list-disc list-inside space-y-1 text-sm text-secondary">
              <li>Make sure your Melting account has the necessary data (e.g., tracked companies)</li>
              <li>Check that your Gmail is connected in Melting for email-related tools</li>
              <li>Some tools require specific data to exist before they can be used</li>
            </ul>
          </TroubleshootingItem>
        </div>
      </section>

      {/* Help */}
      <section>
        <div className="rounded-lg border border-border bg-surface p-6">
          <h3 className="font-medium text-primary mb-2">Still having issues?</h3>
          <p className="text-base text-secondary mb-4">
            If you've followed all the steps and are still experiencing problems,
            check the platform-specific documentation:
          </p>
          <div className="flex flex-wrap gap-3 mb-4">
            <a
              href="https://support.claude.com/en/articles/11175166-getting-started-with-custom-connectors-using-remote-mcp"
              target="_blank"
              rel="noopener noreferrer"
              className="text-sm text-accent hover:underline inline-flex items-center gap-1"
            >
              Claude Desktop Docs
              <ExternalLink className="h-3 w-3" />
            </a>
            <a
              href="https://help.openai.com/en/articles/12584461-developer-mode-apps-and-full-mcp-connectors-in-chatgpt-beta"
              target="_blank"
              rel="noopener noreferrer"
              className="text-sm text-accent hover:underline inline-flex items-center gap-1"
            >
              ChatGPT Developer Mode
              <ExternalLink className="h-3 w-3" />
            </a>
            <a
              href="https://geminicli.com/docs/tools/mcp-server/"
              target="_blank"
              rel="noopener noreferrer"
              className="text-sm text-accent hover:underline inline-flex items-center gap-1"
            >
              Gemini CLI Docs
              <ExternalLink className="h-3 w-3" />
            </a>
          </div>
          <Link
            to="/docs/mcp/faq"
            className="text-sm text-accent hover:underline"
          >
            View FAQ →
          </Link>
        </div>
      </section>
    </div>
  );
}


function TroubleshootingItem({
  title,
  children,
}: {
  title: string;
  children: React.ReactNode;
}) {
  const [isOpen, setIsOpen] = useState(false);

  return (
    <div className="rounded-lg border border-border bg-surface overflow-hidden">
      <button
        onClick={() => setIsOpen(!isOpen)}
        className="w-full flex items-center justify-between p-4 text-left"
      >
        <div className="flex items-center gap-3">
          <AlertCircle className="h-4 w-4 text-warning" />
          <span className="font-medium text-primary">{title}</span>
        </div>
        <ChevronDown
          className={cn(
            'h-4 w-4 text-muted transition-transform',
            isOpen && 'rotate-180'
          )}
        />
      </button>
      {isOpen && <div className="px-4 pb-4 pl-11">{children}</div>}
    </div>
  );
}
