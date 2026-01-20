import { useState } from 'react';
import { Link } from 'react-router-dom';
import { Check, ArrowRight, ExternalLink, CheckCircle } from 'lucide-react';
import { MCP_SERVER_URL, MCP_PLATFORMS, type McpPlatform } from '@/lib/mcp-content';
import { cn } from '@/lib/utils';

export function MCPGettingStartedPage() {
  const [selectedPlatform, setSelectedPlatform] = useState<McpPlatform>('claude');

  return (
    <div className="max-w-3xl">
      <h1 className="text-3xl font-bold text-primary mb-4">Getting Started</h1>
      <p className="text-lg text-secondary mb-8">
        Connect your favorite AI assistant to Melting. Choose a platform below and follow the quick setup guide.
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
      </section>

      {/* Prerequisites */}
      <section className="mb-10">
        <h2 className="text-xl font-semibold text-primary mb-4">Prerequisites</h2>
        <div className="space-y-3">
          <PrerequisiteItem checked>
            A Melting account (<Link to="/apply" className="text-accent hover:underline">request access</Link> if you don't have one)
          </PrerequisiteItem>

          {selectedPlatform === 'claude' && (
            <>
              <PrerequisiteItem checked>
                Claude Desktop,{' '}
                <a
                  href="https://claude.ai"
                  target="_blank"
                  rel="noopener noreferrer"
                  className="text-accent hover:underline inline-flex items-center gap-1"
                >
                  Claude Web
                  <ExternalLink className="h-3 w-3" />
                </a>
                , or Claude Code
              </PrerequisiteItem>
              <PrerequisiteItem checked>
                Claude Pro subscription (~$20/month) - required for MCP
              </PrerequisiteItem>
            </>
          )}

          {selectedPlatform === 'chatgpt' && (
            <>
              <PrerequisiteItem checked>
                <a
                  href="https://chat.openai.com"
                  target="_blank"
                  rel="noopener noreferrer"
                  className="text-accent hover:underline inline-flex items-center gap-1"
                >
                  ChatGPT
                  <ExternalLink className="h-3 w-3" />
                </a>
                {' '}account with Pro or Plus subscription (~$20/month)
              </PrerequisiteItem>
              <PrerequisiteItem checked>
                Developer Mode enabled in ChatGPT settings
              </PrerequisiteItem>
            </>
          )}

          {selectedPlatform === 'gemini' && (
            <>
              <PrerequisiteItem checked>
                <a
                  href="https://gemini.google.com"
                  target="_blank"
                  rel="noopener noreferrer"
                  className="text-accent hover:underline inline-flex items-center gap-1"
                >
                  Gemini
                  <ExternalLink className="h-3 w-3" />
                </a>
                {' '}account
              </PrerequisiteItem>
              <PrerequisiteItem checked>
                Google AI Pro subscription (~$20/month) - required for MCP
              </PrerequisiteItem>
            </>
          )}
        </div>
      </section>

      {/* Steps */}
      <section className="mb-10">
        <h2 className="text-xl font-semibold text-primary mb-6">Quick Setup</h2>

        {/* Claude Steps */}
        {selectedPlatform === 'claude' && (
          <>
            <div className="mb-8">
              <StepHeader number={1} title="Add custom connector" />
              <div className="ml-10 mt-3">
                <p className="text-secondary text-base">
                  Go to <strong>Settings → Connectors</strong> and click <strong>"Add custom connector"</strong>.
                </p>
              </div>
            </div>

            <div className="mb-8">
              <StepHeader number={2} title="Enter connector details" />
              <div className="ml-10 mt-3">
                <p className="text-secondary text-base mb-3">
                  Fill in the following and click "Add":
                </p>
                <div className="rounded-lg border border-border bg-surface p-4 space-y-2">
                  <div className="flex items-center gap-3">
                    <span className="text-sm text-muted w-14">Name:</span>
                    <code className="px-2 py-1 bg-elevated rounded font-mono text-primary">Melting</code>
                  </div>
                  <div className="flex items-center gap-3">
                    <span className="text-sm text-muted w-14">URL:</span>
                    <code className="px-2 py-1 bg-elevated rounded font-mono text-primary text-sm">{MCP_SERVER_URL}</code>
                  </div>
                </div>
              </div>
            </div>

            <div className="mb-8">
              <StepHeader number={3} title="Authorize access" />
              <div className="ml-10 mt-3">
                <p className="text-secondary text-base">
                  When prompted, log in to Melting and grant permission.
                </p>
              </div>
            </div>

            <div className="mb-8">
              <StepHeader number={4} title="Enable and test" />
              <div className="ml-10 mt-3">
                <p className="text-secondary text-base mb-3">
                  In a conversation, click <strong>"+"</strong> → <strong>"Connectors"</strong> → toggle Melting on. Then try:
                </p>
                <div className="rounded-lg bg-elevated p-4 font-mono text-sm text-primary">
                  "Show me my tracked companies"
                </div>
                <p className="text-sm text-muted mt-3">
                  If Claude responds with your Melting data, the connection is working!
                </p>
              </div>
            </div>
          </>
        )}

        {/* ChatGPT Steps */}
        {selectedPlatform === 'chatgpt' && (
          <>
            <div className="mb-8">
              <StepHeader number={1} title="Enable Developer Mode" />
              <div className="ml-10 mt-3">
                <p className="text-secondary text-base mb-3">
                  Go to <strong>Settings → Apps → Advanced settings</strong> and toggle on <strong>Developer mode</strong>.
                </p>
                <p className="text-sm text-muted">
                  Requires ChatGPT Pro or Plus subscription (~$20/month).
                </p>
              </div>
            </div>

            <div className="mb-8">
              <StepHeader number={2} title="Add Melting MCP connector" />
              <div className="ml-10 mt-3">
                <p className="text-secondary text-base mb-3">
                  In ChatGPT's connector settings, add a new MCP server:
                </p>
                <div className="rounded-lg border border-border bg-surface p-4 space-y-2">
                  <div className="flex items-center gap-3">
                    <span className="text-sm text-muted w-14">Name:</span>
                    <code className="px-2 py-1 bg-elevated rounded font-mono text-primary">Melting</code>
                  </div>
                  <div className="flex items-center gap-3">
                    <span className="text-sm text-muted w-14">URL:</span>
                    <code className="px-2 py-1 bg-elevated rounded font-mono text-primary text-sm">{MCP_SERVER_URL}</code>
                  </div>
                </div>
              </div>
            </div>

            <div className="mb-8">
              <StepHeader number={3} title="Authorize access" />
              <div className="ml-10 mt-3">
                <p className="text-secondary text-base">
                  When prompted, log in to Melting and grant permission.
                  You can revoke access anytime from Settings → Connectors.
                </p>
              </div>
            </div>

            <div className="mb-8">
              <StepHeader number={4} title="Test the connection" />
              <div className="ml-10 mt-3">
                <p className="text-secondary text-base mb-3">
                  Start a new conversation and try:
                </p>
                <div className="rounded-lg bg-elevated p-4 font-mono text-sm text-primary">
                  "Show me my tracked companies"
                </div>
                <p className="text-sm text-muted mt-3">
                  If ChatGPT responds with your Melting data, the connection is working!
                </p>
              </div>
            </div>
          </>
        )}

        {/* Gemini Steps */}
        {selectedPlatform === 'gemini' && (
          <>
            <div className="mb-8">
              <StepHeader number={1} title="Subscribe to Google AI Pro" />
              <div className="ml-10 mt-3">
                <p className="text-secondary text-base">
                  MCP requires Google AI Pro (~$20/month).{' '}
                  <a
                    href="https://gemini.google/subscriptions/"
                    target="_blank"
                    rel="noopener noreferrer"
                    className="text-accent hover:underline"
                  >
                    View plans
                  </a>
                </p>
              </div>
            </div>

            <div className="mb-8">
              <StepHeader number={2} title="Add Melting MCP connector" />
              <div className="ml-10 mt-3">
                <p className="text-secondary text-base mb-3">
                  In Gemini settings, add a new MCP connector:
                </p>
                <div className="rounded-lg border border-border bg-surface p-4 space-y-2">
                  <div className="flex items-center gap-3">
                    <span className="text-sm text-muted w-14">Name:</span>
                    <code className="px-2 py-1 bg-elevated rounded font-mono text-primary">Melting</code>
                  </div>
                  <div className="flex items-center gap-3">
                    <span className="text-sm text-muted w-14">URL:</span>
                    <code className="px-2 py-1 bg-elevated rounded font-mono text-primary text-sm">{MCP_SERVER_URL}</code>
                  </div>
                </div>
              </div>
            </div>

            <div className="mb-8">
              <StepHeader number={3} title="Authorize access" />
              <div className="ml-10 mt-3">
                <p className="text-secondary text-base">
                  When prompted, log in to Melting and grant permission.
                  You can revoke access anytime from Settings → Connectors.
                </p>
              </div>
            </div>

            <div className="mb-8">
              <StepHeader number={4} title="Test the connection" />
              <div className="ml-10 mt-3">
                <p className="text-secondary text-base mb-3">
                  Start a new conversation and try:
                </p>
                <div className="rounded-lg bg-elevated p-4 font-mono text-sm text-primary">
                  "Show me my tracked companies"
                </div>
                <p className="text-sm text-muted mt-3">
                  If Gemini responds with your Melting data, the connection is working!
                </p>
              </div>
            </div>
          </>
        )}
      </section>

      {/* Success */}
      <section className="mb-10">
        <div className="rounded-lg border border-success/30 bg-success/5 p-6">
          <div className="flex items-start gap-3">
            <CheckCircle className="h-5 w-5 text-success mt-0.5" />
            <div>
              <h3 className="font-semibold text-primary mb-2">You're all set!</h3>
              <p className="text-secondary text-sm">
                Your AI assistant can now access your Melting data. Try asking it to research a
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
