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
import { MCP_SERVER_URL, MCP_WORKFLOWS, FAQ_ITEMS } from '@/lib/mcp-content';
import { cn } from '@/lib/utils';

export function HelpPage() {
  return (
    <div className="max-w-4xl mx-auto px-6 py-8">
      <div className="mb-6">
        <h1 className="text-2xl font-semibold text-primary mb-2">Help & Setup</h1>
        <p className="text-secondary">
          Get started with Claude + Melting and learn how to use the integration effectively.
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
        <p className="text-sm text-secondary mb-3">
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

  const handleCopyUrl = async () => {
    await navigator.clipboard.writeText(MCP_SERVER_URL);
    setUrlCopied(true);
    setTimeout(() => setUrlCopied(false), 2000);
  };

  return (
    <div className="space-y-6">
      {/* Step 1: Open Settings */}
      <section className="rounded-lg border border-border bg-surface p-6">
        <div className="flex items-start gap-4">
          <div className="flex items-center justify-center w-8 h-8 rounded-full bg-accent text-white font-semibold text-sm shrink-0">
            1
          </div>
          <div className="flex-1">
            <h3 className="text-lg font-medium text-primary mb-2">Open Claude Settings</h3>
            <p className="text-sm text-secondary">
              In Claude (Desktop, Web, or Claude Code), go to <strong>Settings</strong> → <strong>Connectors</strong>.
            </p>
          </div>
        </div>
      </section>

      {/* Step 2: Add Melting */}
      <section className="rounded-lg border border-border bg-surface p-6">
        <div className="flex items-start gap-4">
          <div className="flex items-center justify-center w-8 h-8 rounded-full bg-accent text-white font-semibold text-sm shrink-0">
            2
          </div>
          <div className="flex-1">
            <h3 className="text-lg font-medium text-primary mb-2">Add Custom Connector</h3>
            <p className="text-sm text-secondary mb-4">
              Click <strong>"Add custom connector"</strong> and enter the following:
            </p>

            <div className="space-y-3">
              <div className="flex items-center gap-3">
                <span className="text-sm text-muted w-16">Name:</span>
                <code className="px-2 py-1 bg-elevated rounded font-mono text-primary">Melting</code>
              </div>
              <div className="flex items-center gap-3">
                <span className="text-sm text-muted w-16">URL:</span>
                <div className="flex items-center gap-2 flex-1">
                  <code className="px-2 py-1 bg-elevated rounded font-mono text-primary text-sm">
                    {MCP_SERVER_URL}
                  </code>
                  <button
                    onClick={handleCopyUrl}
                    className="flex items-center gap-1 text-xs text-secondary hover:text-primary transition-colors"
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
          </div>
        </div>
      </section>

      {/* Step 3: Authorize */}
      <section className="rounded-lg border border-border bg-surface p-6">
        <div className="flex items-start gap-4">
          <div className="flex items-center justify-center w-8 h-8 rounded-full bg-accent text-white font-semibold text-sm shrink-0">
            3
          </div>
          <div className="flex-1">
            <h3 className="text-lg font-medium text-primary mb-2">Authorize Access</h3>
            <p className="text-sm text-secondary mb-4">
              Your browser will open automatically. Log in to Melting (if needed) and click <strong>"Authorize"</strong> to grant Claude access.
            </p>
            <div className="p-3 rounded-lg bg-accent/5 border border-accent/20">
              <p className="text-xs text-secondary">
                <strong className="text-primary">Secure OAuth 2.1</strong> - Your credentials stay in your browser.
                You can revoke access anytime from Settings → Connectors.
              </p>
            </div>
          </div>
        </div>
      </section>

      {/* Step 4: Try it */}
      <section className="rounded-lg border border-border bg-surface p-6">
        <div className="flex items-start gap-4">
          <div className="flex items-center justify-center w-8 h-8 rounded-full bg-accent text-white font-semibold text-sm shrink-0">
            4
          </div>
          <div className="flex-1">
            <h3 className="text-lg font-medium text-primary mb-2">Start Using Melting</h3>
            <p className="text-sm text-secondary">
              You're connected! Try asking Claude:
              <code className="ml-2 px-2 py-1 bg-elevated rounded font-mono text-primary">
                "Show me my tracked companies"
              </code>
            </p>
          </div>
        </div>
      </section>


      {/* Troubleshooting link */}
      <div className="text-center">
        <Link
          to="/docs/mcp/setup#troubleshooting"
          className="text-sm text-accent hover:underline inline-flex items-center gap-1"
        >
          Having issues? View troubleshooting guide
          <ExternalLink className="h-3 w-3" />
        </Link>
      </div>
    </div>
  );
}

function WorkflowsTab() {
  const availableWorkflows = MCP_WORKFLOWS.filter(w => w.status === 'available');
  const comingSoonWorkflows = MCP_WORKFLOWS.filter(w => w.status === 'coming_soon');

  return (
    <div className="space-y-6">
      <div className="rounded-lg border border-accent/20 bg-accent/5 p-4">
        <p className="text-sm text-secondary">
          Ask your AI assistant these prompts to trigger guided workflows.
          Just type naturally — no special commands needed.
        </p>
      </div>

      {/* Available workflows */}
      <div className="space-y-4">
        {availableWorkflows.map((workflow) => (
          <div
            key={workflow.prompt}
            className="rounded-lg border border-border bg-surface p-4"
          >
            <div className="flex items-start gap-4">
              <div className="flex-1 min-w-0">
                <div className="flex items-center gap-2 mb-1">
                  <h4 className="font-medium text-primary">{workflow.name}</h4>
                </div>
                <p className="text-sm text-secondary">{workflow.description}</p>
                <p className="text-xs text-muted mt-2">{workflow.details}</p>
                <code className="inline-block mt-3 px-2 py-1 bg-elevated rounded text-sm text-primary">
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
            <span className="text-xs text-muted uppercase tracking-wide">Coming Soon</span>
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
                      <h4 className="font-medium text-primary">{workflow.name}</h4>
                      <span className="px-1.5 py-0.5 text-xs bg-elevated rounded text-muted">
                        Soon
                      </span>
                    </div>
                    <p className="text-sm text-secondary">{workflow.description}</p>
                  </div>
                </div>
              </div>
            ))}
          </div>
        </>
      )}

      <div className="text-center pt-4">
        <p className="text-xs text-muted">
          We're actively developing more guided workflows. Have a suggestion?{' '}
          <a
            href="https://discord.gg/yDw9PcnGV3"
            target="_blank"
            rel="noopener noreferrer"
            className="text-accent hover:underline"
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
          className="text-sm text-accent hover:underline inline-flex items-center gap-1"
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
    <div className="rounded-lg border border-border bg-surface overflow-hidden">
      <button
        onClick={() => setIsOpen(!isOpen)}
        className="w-full flex items-start justify-between p-4 text-left"
      >
        <span className="font-medium text-primary pr-4">{question}</span>
        <ChevronDown
          className={cn(
            'h-5 w-5 text-muted transition-transform shrink-0 mt-0.5',
            isOpen && 'rotate-180'
          )}
        />
      </button>
      {isOpen && (
        <div className="px-4 pb-4">
          <p className="text-secondary text-sm leading-relaxed">{answer}</p>
        </div>
      )}
    </div>
  );
}
