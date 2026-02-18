import { useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Rocket,
  Workflow,
  HelpCircle,
  ExternalLink,
  Copy,
  CheckCircle,
  ChevronDown,
} from 'lucide-react';
import { Tabs, TabsList, TabsTrigger, TabsContent } from '@/components/ui';
import { Button } from '@/components/ui';
import { MCP_SERVER_URL, MCP_WORKFLOWS, FAQ_ITEMS, MCP_PLATFORMS, type McpPlatform } from '@/lib/mcp-content';
import { cn } from '@/lib/utils';

export function HelpPage() {
  return (
    <div className="max-w-4xl mx-auto px-6 py-8">
      <div className="mb-6">
        <h1 className="text-2xl font-semibold text-foreground mb-2">Help & Setup</h1>
        <p className="text-muted-foreground">
          Get started with AI + Melting and learn how to use the integration effectively.
        </p>
      </div>

      <Tabs defaultValue="setup">
        <TabsList>
          <TabsTrigger value="setup">
            <Rocket className="h-4 w-4 mr-2" />
            Quick Setup
          </TabsTrigger>
          <TabsTrigger value="workflows">
            <Workflow className="h-4 w-4 mr-2" />
            Workflows
          </TabsTrigger>
          <TabsTrigger value="faq">
            <HelpCircle className="h-4 w-4 mr-2" />
            FAQ
          </TabsTrigger>
        </TabsList>

        <TabsContent value="setup">
          <QuickSetupTab />
        </TabsContent>

        <TabsContent value="workflows">
          <WorkflowsTab />
        </TabsContent>

        <TabsContent value="faq">
          <FAQTab />
        </TabsContent>
      </Tabs>

      {/* Link to full docs */}
      <div className="mt-8 pt-6 border-t border-border">
        <p className="text-sm text-muted-foreground mb-3">
          Need more detailed information?
        </p>
        <Button variant="secondary" asChild>
          <Link to="/docs/mcp" target="_blank">
            View Full Documentation
            <ExternalLink className="h-3 w-3 ml-2" />
          </Link>
        </Button>
      </div>
    </div>
  );
}

function QuickSetupTab() {
  const [urlCopied, setUrlCopied] = useState(false);
  const [selectedPlatform, setSelectedPlatform] = useState<McpPlatform>('claude');

  const handleCopyUrl = async () => {
    await navigator.clipboard.writeText(MCP_SERVER_URL);
    setUrlCopied(true);
    setTimeout(() => setUrlCopied(false), 2000);
  };

  return (
    <div className="space-y-6">
      {/* Platform Selector */}
      <div className="space-y-3">
        <p className="text-sm text-muted-foreground">Select your AI assistant:</p>
        <div className="grid grid-cols-3 gap-2">
          {(Object.entries(MCP_PLATFORMS) as [McpPlatform, typeof MCP_PLATFORMS[McpPlatform]][]).map(([key, platform]) => (
            <button
              key={key}
              onClick={() => setSelectedPlatform(key)}
              className={cn(
                'rounded-lg border p-3 text-left transition-all cursor-pointer',
                selectedPlatform === key
                  ? 'border-primary bg-primary/5'
                  : 'border-border bg-surface hover:border-primary/50 hover:bg-primary/5'
              )}
            >
              <p className="font-medium text-foreground text-sm">{platform.name}</p>
              <p className="text-xs text-muted-foreground mt-0.5">{platform.cost}</p>
            </button>
          ))}
        </div>
      </div>

      {/* Claude Steps */}
      {selectedPlatform === 'claude' && (
        <>
          <SetupStep number={1} title="Open Connector Settings">
            <p className="text-sm text-muted-foreground">
              In Claude (Desktop, Web, or Claude Code), go to <strong>Settings</strong> → <strong>Connectors</strong>.
            </p>
          </SetupStep>

          <SetupStep number={2} title="Add Custom Connector">
            <p className="text-sm text-muted-foreground mb-4">
              Click <strong>"Add custom connector"</strong> and enter:
            </p>
            <ConnectorFields urlCopied={urlCopied} onCopyUrl={handleCopyUrl} />
          </SetupStep>

          <SetupStep number={3} title="Authorize Access">
            <p className="text-sm text-muted-foreground mb-4">
              Your browser will open. Log in to Melting and click <strong>"Authorize"</strong>.
            </p>
            <OAuthNote />
          </SetupStep>

          <VerifyStep />
        </>
      )}

      {/* ChatGPT Steps */}
      {selectedPlatform === 'chatgpt' && (
        <>
          <SetupStep number={1} title="Enable Developer Mode">
            <p className="text-sm text-muted-foreground">
              Go to <strong>Settings</strong> → <strong>Apps</strong>, then turn on the <strong>Developer mode</strong> toggle.
            </p>
            <p className="text-xs text-muted-foreground mt-2">
              Note: Requires ChatGPT Pro or Plus subscription.
            </p>
          </SetupStep>

          <SetupStep number={2} title="Create Melting App">
            <p className="text-sm text-muted-foreground mb-4">
              In <strong>Settings</strong> → <strong>Apps</strong>, click <strong>"Create app"</strong> and enter:
            </p>
            <ConnectorFields urlCopied={urlCopied} onCopyUrl={handleCopyUrl} />
          </SetupStep>

          <SetupStep number={3} title="Authorize Access">
            <p className="text-sm text-muted-foreground mb-4">
              When prompted, log in to Melting and grant permission.
            </p>
            <OAuthNote />
          </SetupStep>

          <VerifyStep />
        </>
      )}

      {/* Gemini Steps */}
      {selectedPlatform === 'gemini' && (
        <>
          <SetupStep number={1} title="Subscribe to Google AI Pro">
            <p className="text-sm text-muted-foreground">
              MCP support requires Google AI Pro (~$20/month).{' '}
              <a href="https://gemini.google/subscriptions/" target="_blank" rel="noopener noreferrer" className="text-primary hover:underline">
                View plans
              </a>
            </p>
          </SetupStep>

          <SetupStep number={2} title="Add MCP Connector">
            <p className="text-sm text-muted-foreground mb-4">
              In Gemini settings, navigate to MCP/Extensions and add a new connector:
            </p>
            <ConnectorFields urlCopied={urlCopied} onCopyUrl={handleCopyUrl} />
          </SetupStep>

          <SetupStep number={3} title="Authorize Access">
            <p className="text-sm text-muted-foreground mb-4">
              When prompted, log in to Melting and grant permission.
            </p>
            <OAuthNote />
          </SetupStep>

          <VerifyStep />
        </>
      )}

      {/* Troubleshooting link */}
      <div className="text-center">
        <Link
          to="/docs/mcp/setup#troubleshooting"
          className="text-sm text-primary hover:underline inline-flex items-center gap-1"
        >
          Having issues? View troubleshooting guide
          <ExternalLink className="h-3 w-3" />
        </Link>
      </div>
    </div>
  );
}

function SetupStep({ number, title, children }: { number: number; title: string; children: React.ReactNode }) {
  return (
    <section className="rounded-lg border border-border bg-surface p-6">
      <div className="flex items-start gap-4">
        <div className="flex items-center justify-center w-8 h-8 rounded-full bg-primary text-primary-foreground font-semibold text-sm shrink-0">
          {number}
        </div>
        <div className="flex-1">
          <h3 className="text-lg font-medium text-foreground mb-2">{title}</h3>
          {children}
        </div>
      </div>
    </section>
  );
}

function ConnectorFields({ urlCopied, onCopyUrl }: { urlCopied: boolean; onCopyUrl: () => void }) {
  return (
    <div className="space-y-3">
      <div className="flex items-center gap-3">
        <span className="text-sm text-muted-foreground w-16">Name:</span>
        <code className="px-2 py-1 bg-elevated rounded font-mono text-foreground">Melting</code>
      </div>
      <div className="flex items-center gap-3">
        <span className="text-sm text-muted-foreground w-16">URL:</span>
        <div className="flex items-center gap-2 flex-1">
          <code className="px-2 py-1 bg-elevated rounded font-mono text-foreground text-sm">
            {MCP_SERVER_URL}
          </code>
          <button
            onClick={onCopyUrl}
            className="flex items-center gap-1 text-xs text-muted-foreground hover:text-primary transition-colors cursor-pointer px-2 py-1 rounded hover:bg-primary/10"
          >
            {urlCopied ? (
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
      </div>
    </div>
  );
}

function OAuthNote() {
  return (
    <div className="p-3 rounded-lg bg-primary/5 border border-primary/20">
      <p className="text-xs text-muted-foreground">
        <strong className="text-foreground">Secure OAuth 2.1</strong> - Your credentials stay in your browser.
        You can revoke access anytime from Settings → Connectors.
      </p>
    </div>
  );
}

function VerifyStep() {
  return (
    <section className="rounded-lg border border-border bg-surface p-6">
      <div className="flex items-start gap-4">
        <div className="flex items-center justify-center w-8 h-8 rounded-full bg-primary text-primary-foreground font-semibold text-sm shrink-0">
          4
        </div>
        <div className="flex-1">
          <h3 className="text-lg font-medium text-foreground mb-2">Start Using Melting</h3>
          <p className="text-sm text-muted-foreground">
            You're connected! Try asking:
            <code className="ml-2 px-2 py-1 bg-elevated rounded font-mono text-foreground">
              "Show me my tracked companies"
            </code>
          </p>
        </div>
      </div>
    </section>
  );
}

function WorkflowsTab() {
  const availableWorkflows = MCP_WORKFLOWS.filter(w => w.status === 'available');
  const comingSoonWorkflows = MCP_WORKFLOWS.filter(w => w.status === 'coming_soon');

  return (
    <div className="space-y-6">
      <div className="rounded-lg border border-primary/20 bg-primary/5 p-4">
        <p className="text-sm text-muted-foreground">
          Ask your AI assistant these prompts to trigger guided workflows.
          Just type naturally — no special commands needed.
        </p>
      </div>

      {/* Available workflows */}
      <div className="space-y-4">
        {availableWorkflows.map((workflow) => (
          <div
            key={workflow.prompt}
            className="rounded-lg border border-border bg-surface p-4 transition-all hover:border-primary/30 hover:bg-primary/5"
          >
            <div className="flex items-start gap-4">
              <div className="flex-1 min-w-0">
                <div className="flex items-center gap-2 mb-1">
                  <h4 className="font-medium text-foreground">{workflow.name}</h4>
                </div>
                <p className="text-sm text-muted-foreground">{workflow.description}</p>
                <p className="text-xs text-muted-foreground mt-2">{workflow.details}</p>
                <code className="inline-block mt-3 px-2 py-1 bg-elevated rounded text-sm text-foreground">
                  "{workflow.prompt}"
                </code>
              </div>
            </div>
          </div>
        ))}
      </div>

      {/* Coming soon */}
      {comingSoonWorkflows.length > 0 && (
        <>
          <div className="flex items-center gap-3">
            <div className="h-px flex-1 bg-border" />
            <span className="text-xs text-muted-foreground uppercase tracking-wide">Coming Soon</span>
            <div className="h-px flex-1 bg-border" />
          </div>

          <div className="space-y-3">
            {comingSoonWorkflows.map((workflow) => (
              <div
                key={workflow.prompt}
                className="rounded-lg border border-border bg-surface/50 p-4 opacity-60"
              >
                <div className="flex items-start gap-4">
                  <div className="flex-1 min-w-0">
                    <div className="flex items-center gap-2 mb-1">
                      <h4 className="font-medium text-foreground">{workflow.name}</h4>
                      <span className="px-1.5 py-0.5 text-xs bg-elevated rounded text-muted-foreground">
                        Soon
                      </span>
                    </div>
                    <p className="text-sm text-muted-foreground">{workflow.description}</p>
                  </div>
                </div>
              </div>
            ))}
          </div>
        </>
      )}

      <div className="text-center pt-4">
        <p className="text-xs text-muted-foreground">
          We're actively developing more guided workflows. Have a suggestion?{' '}
          <a
            href="https://discord.gg/yDw9PcnGV3"
            target="_blank"
            rel="noopener noreferrer"
            className="text-primary hover:underline"
          >
            Let us know on Discord
          </a>
        </p>
      </div>
    </div>
  );
}

function FAQTab() {
  return (
    <div className="space-y-3">
      {FAQ_ITEMS.slice(0, 6).map((item, index) => (
        <FAQItem key={index} question={item.question} answer={item.answer} />
      ))}

      <div className="text-center pt-4">
        <Link
          to="/docs/mcp/faq"
          className="text-sm text-primary hover:underline inline-flex items-center gap-1"
        >
          View all FAQs
          <ExternalLink className="h-3 w-3" />
        </Link>
      </div>
    </div>
  );
}

function FAQItem({ question, answer }: { question: string; answer: string }) {
  const [isOpen, setIsOpen] = useState(false);

  return (
    <div className="rounded-lg border border-border bg-surface overflow-hidden transition-all hover:border-primary/30">
      <button
        onClick={() => setIsOpen(!isOpen)}
        className="w-full flex items-start justify-between p-4 text-left cursor-pointer hover:bg-primary/5 transition-all group"
      >
        <span className="font-medium text-foreground pr-4 group-hover:text-primary transition-colors">{question}</span>
        <ChevronDown
          className={cn(
            'h-5 w-5 text-muted-foreground transition-all shrink-0 mt-0.5 group-hover:text-primary',
            isOpen && 'rotate-180'
          )}
        />
      </button>
      {isOpen && (
        <div className="px-4 pb-4">
          <p className="text-muted-foreground text-sm leading-relaxed">{answer}</p>
        </div>
      )}
    </div>
  );
}
