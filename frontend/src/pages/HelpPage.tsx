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
import { MCP_CONFIG_TEMPLATE, MCP_SERVER_URL, MCP_WORKFLOWS, FAQ_ITEMS } from '@/lib/mcp-content';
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
  const [configCopied, setConfigCopied] = useState(false);
  const [showConfigOption, setShowConfigOption] = useState(false);

  const handleCopyUrl = async () => {
    await navigator.clipboard.writeText(MCP_SERVER_URL);
    setUrlCopied(true);
    setTimeout(() => setUrlCopied(false), 2000);
  };

  const handleCopyConfig = async () => {
    await navigator.clipboard.writeText(MCP_CONFIG_TEMPLATE);
    setConfigCopied(true);
    setTimeout(() => setConfigCopied(false), 2000);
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
            <h3 className="text-lg font-medium text-primary mb-2">Open Claude Desktop Settings</h3>
            <p className="text-sm text-secondary">
              In Claude Desktop, go to <strong>Settings</strong> → <strong>Connectors</strong> (or <strong>MCP Servers</strong>).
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
            <h3 className="text-lg font-medium text-primary mb-2">Add Melting Connector</h3>
            <p className="text-sm text-secondary mb-4">
              Click <strong>"Add"</strong> or <strong>"Add MCP Server"</strong> and enter the following:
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

      {/* Alternative: Config file option */}
      <div className="border-t border-border pt-4">
        <button
          onClick={() => setShowConfigOption(!showConfigOption)}
          className="flex items-center gap-2 text-sm text-secondary hover:text-primary transition-colors"
        >
          <ChevronDown className={cn('h-4 w-4 transition-transform', showConfigOption && 'rotate-180')} />
          Alternative: Add via config file
        </button>

        {showConfigOption && (
          <div className="mt-4 rounded-lg border border-border bg-surface p-4">
            <p className="text-sm text-secondary mb-3">
              You can also add Melting by editing your Claude Desktop config file:
            </p>
            <div className="mb-2 text-xs text-muted">
              <span className="font-medium">Config location:</span>{' '}
              <code className="px-1.5 py-0.5 bg-elevated rounded">
                ~/Library/Application Support/Claude/claude_desktop_config.json
              </code>
            </div>
            <div className="relative rounded-lg bg-elevated overflow-hidden">
              <div className="flex items-center justify-between px-3 py-2 border-b border-border">
                <span className="text-xs text-muted">claude_desktop_config.json</span>
                <button
                  onClick={handleCopyConfig}
                  className="flex items-center gap-1 text-xs text-secondary hover:text-primary transition-colors"
                >
                  {configCopied ? (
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
              <pre className="p-3 overflow-x-auto">
                <code className="text-xs text-primary font-mono">
                  {MCP_CONFIG_TEMPLATE}
                </code>
              </pre>
            </div>
            <p className="text-xs text-muted mt-2">
              After saving, restart Claude Desktop (Cmd+Q on Mac, then reopen).
            </p>
          </div>
        )}
      </div>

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
  return (
    <div className="space-y-6">
      <p className="text-secondary">
        Use these slash commands in Claude Desktop to quickly accomplish common tasks.
      </p>

      <div className="space-y-4">
        {MCP_WORKFLOWS.map((workflow) => (
          <div
            key={workflow.command}
            className="rounded-lg border border-border bg-surface p-4"
          >
            <div className="flex items-start gap-4">
              <code className="px-2 py-1 bg-accent/10 rounded font-mono text-accent font-medium shrink-0">
                {workflow.command}
              </code>
              <div className="flex-1 min-w-0">
                <h4 className="font-medium text-primary">{workflow.name}</h4>
                <p className="text-sm text-secondary mt-1">{workflow.description}</p>
                {workflow.example && (
                  <p className="text-xs text-muted mt-2 font-mono">
                    Example: {workflow.example}
                  </p>
                )}
              </div>
            </div>
          </div>
        ))}
      </div>

      <div className="text-center pt-4">
        <Link
          to="/docs/mcp/workflows"
          className="text-sm text-accent hover:underline inline-flex items-center gap-1"
        >
          View full workflow documentation
          <ExternalLink className="h-3 w-3" />
        </Link>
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
