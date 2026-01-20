import { useState } from 'react';
import { Link } from 'react-router-dom';
import { Check, ArrowRight, ExternalLink, Copy, CheckCircle } from 'lucide-react';
import { MCP_CONFIG_TEMPLATE } from '@/lib/mcp-content';

export function MCPGettingStartedPage() {
  return (
    <div className="max-w-3xl">
      <h1 className="text-3xl font-bold text-primary mb-4">Getting Started</h1>
      <p className="text-lg text-secondary mb-8">
        Connect Claude Desktop to Melting in about 5 minutes. This guide walks you through
        the essential steps to get up and running.
      </p>

      {/* Prerequisites */}
      <section className="mb-10">
        <h2 className="text-xl font-semibold text-primary mb-4">Prerequisites</h2>
        <div className="space-y-3">
          <PrerequisiteItem checked>
            A Melting account (<Link to="/apply" className="text-accent hover:underline">request access</Link> if you don't have one)
          </PrerequisiteItem>
          <PrerequisiteItem checked>
            <a
              href="https://claude.ai/download"
              target="_blank"
              rel="noopener noreferrer"
              className="text-accent hover:underline inline-flex items-center gap-1"
            >
              Claude Desktop app
              <ExternalLink className="h-3 w-3" />
            </a>
            {' '}installed on your computer
          </PrerequisiteItem>
          <PrerequisiteItem checked>
            Claude Pro or Claude Team subscription (required for MCP)
          </PrerequisiteItem>
        </div>
      </section>

      {/* Steps */}
      <section className="mb-10">
        <h2 className="text-xl font-semibold text-primary mb-6">Quick Setup</h2>

        {/* Step 1 */}
        <div className="mb-8">
          <StepHeader number={1} title="Generate your API token" />
          <div className="ml-10 mt-3">
            <p className="text-secondary text-base mb-3">
              Go to{' '}
              <Link to="/settings?tab=connections" className="text-accent hover:underline">
                Settings → Connectors
              </Link>
              {' '}in Melting and click "Generate Token" in the Claude (MCP) section.
            </p>
            <p className="text-sm text-muted">
              This token gives Claude access to your Melting data. Keep it private like a password.
            </p>
          </div>
        </div>

        {/* Step 2 */}
        <div className="mb-8">
          <StepHeader number={2} title="Configure Claude Desktop" />
          <div className="ml-10 mt-3">
            <p className="text-secondary text-base mb-3">
              Open your Claude Desktop config file and add the Melting server configuration:
            </p>

            <div className="mb-4">
              <ConfigLocations />
            </div>

            <p className="text-secondary text-base mb-3">
              Add this to your config file (create it if it doesn't exist):
            </p>

            <CodeBlock code={MCP_CONFIG_TEMPLATE} />

            <p className="text-sm text-muted mt-3">
              Replace <code className="px-1 py-0.5 bg-elevated rounded">YOUR_TOKEN_HERE</code>{' '}
              with the token you generated in Step 1.
            </p>
          </div>
        </div>

        {/* Step 3 */}
        <div className="mb-8">
          <StepHeader number={3} title="Restart Claude Desktop" />
          <div className="ml-10 mt-3">
            <p className="text-secondary text-base">
              Completely quit Claude Desktop (not just close the window) and reopen it.
              The Melting integration will be active once Claude restarts.
            </p>
          </div>
        </div>

        {/* Step 4 */}
        <div className="mb-8">
          <StepHeader number={4} title="Test the connection" />
          <div className="ml-10 mt-3">
            <p className="text-secondary text-base mb-3">
              Open a new conversation in Claude Desktop and try:
            </p>
            <div className="rounded-lg bg-elevated p-4 font-mono text-sm text-primary">
              "Show me my tracked companies"
            </div>
            <p className="text-sm text-muted mt-3">
              If Claude responds with your Melting data (or says you don't have any tracked
              companies yet), the connection is working!
            </p>
          </div>
        </div>
      </section>

      {/* Success */}
      <section className="mb-10">
        <div className="rounded-lg border border-success/30 bg-success/5 p-6">
          <div className="flex items-start gap-3">
            <CheckCircle className="h-5 w-5 text-success mt-0.5" />
            <div>
              <h3 className="font-semibold text-primary mb-2">You're all set!</h3>
              <p className="text-secondary text-sm">
                Claude can now access your Melting data. Try asking Claude to research a
                company, find jobs at your tracked companies, or draft outreach emails.
              </p>
            </div>
          </div>
        </div>
      </section>

      {/* Next Steps */}
      <section>
        <h2 className="text-xl font-semibold text-primary mb-4">Next Steps</h2>
        <div className="grid sm:grid-cols-2 gap-4">
          <NextStepCard
            to="/docs/mcp/workflows"
            title="Learn Workflows"
            description="Use slash commands for common tasks"
          />
          <NextStepCard
            to="/docs/mcp/tools"
            title="Explore Tools"
            description="See all available MCP tools"
          />
          <NextStepCard
            to="/docs/mcp/examples"
            title="See Examples"
            description="Example conversations to try"
          />
          <NextStepCard
            to="/docs/mcp/setup"
            title="Detailed Setup"
            description="Troubleshooting and advanced config"
          />
        </div>
      </section>
    </div>
  );
}

function PrerequisiteItem({
  checked,
  children,
}: {
  checked?: boolean;
  children: React.ReactNode;
}) {
  return (
    <div className="flex items-start gap-3">
      <div className={`mt-0.5 rounded-full p-0.5 ${checked ? 'bg-success/10' : 'bg-border'}`}>
        <Check className={`h-4 w-4 ${checked ? 'text-success' : 'text-muted'}`} />
      </div>
      <span className="text-secondary">{children}</span>
    </div>
  );
}

function StepHeader({ number, title }: { number: number; title: string }) {
  return (
    <div className="flex items-center gap-3">
      <div className="flex items-center justify-center w-8 h-8 rounded-full bg-accent text-white font-semibold text-sm">
        {number}
      </div>
      <h3 className="text-lg font-medium text-primary">{title}</h3>
    </div>
  );
}

function ConfigLocations() {
  return (
    <div className="rounded-lg border border-border bg-surface p-4">
      <p className="text-sm font-medium text-primary mb-2">Config file location:</p>
      <div className="space-y-2 text-sm">
        <div>
          <span className="text-muted">macOS:</span>{' '}
          <code className="px-1.5 py-0.5 bg-elevated rounded text-secondary">
            ~/Library/Application Support/Claude/claude_desktop_config.json
          </code>
        </div>
        <div>
          <span className="text-muted">Windows:</span>{' '}
          <code className="px-1.5 py-0.5 bg-elevated rounded text-secondary">
            %APPDATA%\Claude\claude_desktop_config.json
          </code>
        </div>
      </div>
    </div>
  );
}

function CodeBlock({ code }: { code: string }) {
  const [copied, setCopied] = useState(false);

  const handleCopy = async () => {
    await navigator.clipboard.writeText(code);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  return (
    <div className="relative rounded-lg bg-elevated overflow-hidden">
      <div className="flex items-center justify-between px-4 py-2 border-b border-border">
        <span className="text-xs text-muted">claude_desktop_config.json</span>
        <button
          onClick={handleCopy}
          className="flex items-center gap-1 text-xs text-secondary hover:text-primary transition-colors"
        >
          {copied ? (
            <>
              <CheckCircle className="h-3 w-3 text-success" />
              Copied!
            </>
          ) : (
            <>
              <Copy className="h-3 w-3" />
              Copy
            </>
          )}
        </button>
      </div>
      <pre className="p-4 overflow-x-auto">
        <code className="text-sm text-primary font-mono">{code}</code>
      </pre>
    </div>
  );
}

function NextStepCard({
  to,
  title,
  description,
}: {
  to: string;
  title: string;
  description: string;
}) {
  return (
    <Link
      to={to}
      className="rounded-lg border border-border bg-surface p-4 hover:border-accent/50 transition-colors group flex items-center justify-between"
    >
      <div>
        <h3 className="font-medium text-primary group-hover:text-accent transition-colors">
          {title}
        </h3>
        <p className="text-base text-secondary mt-0.5">{description}</p>
      </div>
      <ArrowRight className="h-4 w-4 text-muted group-hover:text-accent transition-colors" />
    </Link>
  );
}
