import { useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Copy,
  CheckCircle,
  AlertCircle,
  ExternalLink,
  ChevronDown,
} from 'lucide-react';
import { MCP_CONFIG_TEMPLATE } from '@/lib/mcp-content';
import { cn } from '@/lib/utils';

export function MCPSetupPage() {
  return (
    <div className="max-w-3xl">
      <h1 className="text-3xl font-bold text-primary mb-4">Setup Guide</h1>
      <p className="text-lg text-secondary mb-8">
        Detailed instructions for configuring Claude Desktop to work with Melting,
        including troubleshooting common issues.
      </p>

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
            <a href="#generate-token" className="text-accent hover:underline">
              Generate API Token
            </a>
          </li>
          <li>
            <a href="#configure-claude" className="text-accent hover:underline">
              Configure Claude Desktop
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
          <div className="rounded-lg border border-border bg-surface p-4">
            <h3 className="font-medium text-primary mb-2">Claude Desktop</h3>
            <p className="text-sm text-secondary mb-2">
              Download and install the Claude Desktop application for your operating system.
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
            <h3 className="font-medium text-primary mb-2">Claude Pro or Team</h3>
            <p className="text-sm text-secondary">
              MCP features require a Claude Pro ($20/month) or Claude Team subscription.
              The free tier does not support MCP connections.
            </p>
          </div>

          <div className="rounded-lg border border-border bg-surface p-4">
            <h3 className="font-medium text-primary mb-2">Melting Account</h3>
            <p className="text-sm text-secondary">
              You need an active Melting account.{' '}
              <Link to="/apply" className="text-accent hover:underline">
                Request access
              </Link>{' '}
              if you don't have one yet.
            </p>
          </div>
        </div>
      </section>

      {/* Generate Token */}
      <section id="generate-token" className="mb-12">
        <h2 className="text-xl font-semibold text-primary mb-4">Generate API Token</h2>
        <div className="space-y-4">
          <p className="text-secondary">
            Your MCP token authenticates Claude's requests to Melting. It's tied to your
            account and should be kept private.
          </p>

          <ol className="space-y-4">
            <li className="flex gap-3">
              <span className="flex items-center justify-center w-6 h-6 rounded-full bg-accent/10 text-accent text-sm font-medium shrink-0">
                1
              </span>
              <div>
                <p className="text-primary">
                  Log in to Melting and go to{' '}
                  <Link to="/settings" className="text-accent hover:underline">
                    Settings
                  </Link>
                </p>
              </div>
            </li>
            <li className="flex gap-3">
              <span className="flex items-center justify-center w-6 h-6 rounded-full bg-accent/10 text-accent text-sm font-medium shrink-0">
                2
              </span>
              <div>
                <p className="text-primary">Click the "Connectors" tab</p>
              </div>
            </li>
            <li className="flex gap-3">
              <span className="flex items-center justify-center w-6 h-6 rounded-full bg-accent/10 text-accent text-sm font-medium shrink-0">
                3
              </span>
              <div>
                <p className="text-primary">
                  Find the "Claude (MCP)" section and click "Generate Token"
                </p>
              </div>
            </li>
            <li className="flex gap-3">
              <span className="flex items-center justify-center w-6 h-6 rounded-full bg-accent/10 text-accent text-sm font-medium shrink-0">
                4
              </span>
              <div>
                <p className="text-primary">Copy the token (you'll need it in the next step)</p>
                <p className="text-sm text-muted mt-1">
                  The token is only shown once. If you lose it, you can regenerate a new one.
                </p>
              </div>
            </li>
          </ol>
        </div>
      </section>

      {/* Configure Claude Desktop */}
      <section id="configure-claude" className="mb-12">
        <h2 className="text-xl font-semibold text-primary mb-4">Configure Claude Desktop</h2>

        <div className="space-y-6">
          {/* Config File Location */}
          <div>
            <h3 className="font-medium text-primary mb-3">1. Find your config file</h3>
            <div className="rounded-lg border border-border bg-surface p-4 space-y-3">
              <div>
                <p className="text-sm font-medium text-secondary mb-1">macOS</p>
                <code className="block px-3 py-2 bg-elevated rounded text-sm text-primary">
                  ~/Library/Application Support/Claude/claude_desktop_config.json
                </code>
              </div>
              <div>
                <p className="text-sm font-medium text-secondary mb-1">Windows</p>
                <code className="block px-3 py-2 bg-elevated rounded text-sm text-primary">
                  %APPDATA%\Claude\claude_desktop_config.json
                </code>
              </div>
              <div>
                <p className="text-sm font-medium text-secondary mb-1">Linux</p>
                <code className="block px-3 py-2 bg-elevated rounded text-sm text-primary">
                  ~/.config/Claude/claude_desktop_config.json
                </code>
              </div>
            </div>
            <p className="text-sm text-muted mt-2">
              Create the file if it doesn't exist.
            </p>
          </div>

          {/* Config Content */}
          <div>
            <h3 className="font-medium text-primary mb-3">2. Add the Melting configuration</h3>
            <CodeBlock code={MCP_CONFIG_TEMPLATE} filename="claude_desktop_config.json" />
            <p className="text-sm text-muted mt-3">
              Replace <code className="px-1 py-0.5 bg-elevated rounded">YOUR_TOKEN_HERE</code>{' '}
              with your actual token from Melting.
            </p>
          </div>

          {/* Existing Config */}
          <div>
            <h3 className="font-medium text-primary mb-3">
              3. If you already have MCP servers configured
            </h3>
            <p className="text-secondary mb-3">
              Add the melting entry to your existing <code className="px-1 py-0.5 bg-elevated rounded">mcpServers</code> object:
            </p>
            <CodeBlock
              code={`{
  "mcpServers": {
    "existing-server": { ... },
    "melting": {
      "command": "uvx",
      "args": ["--from", "melting-mcp", "melting-mcp"],
      "env": {
        "MELTING_API_TOKEN": "YOUR_TOKEN_HERE"
      }
    }
  }
}`}
              filename="claude_desktop_config.json"
            />
          </div>

          {/* Restart */}
          <div>
            <h3 className="font-medium text-primary mb-3">4. Restart Claude Desktop</h3>
            <p className="text-secondary">
              Completely quit Claude Desktop (not just close the window) and reopen it.
              On macOS, you can quit from the menu bar or use Cmd+Q.
            </p>
          </div>
        </div>
      </section>

      {/* Verify */}
      <section id="verify" className="mb-12">
        <h2 className="text-xl font-semibold text-primary mb-4">Verify Connection</h2>
        <p className="text-secondary mb-4">
          After restarting Claude Desktop, test the connection by asking Claude about your
          Melting data:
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
          If Claude can access your Melting data (or reports that you don't have any
          tracked items yet), the connection is working correctly.
        </p>
      </section>

      {/* Troubleshooting */}
      <section id="troubleshooting" className="mb-12">
        <h2 className="text-xl font-semibold text-primary mb-4">Troubleshooting</h2>
        <div className="space-y-4">
          <TroubleshootingItem title="Claude doesn't recognize Melting commands">
            <ul className="list-disc list-inside space-y-1 text-sm text-secondary">
              <li>Make sure you completely quit and restarted Claude Desktop</li>
              <li>Verify your config file is valid JSON (no trailing commas, proper quotes)</li>
              <li>Check that the config file is in the correct location for your OS</li>
            </ul>
          </TroubleshootingItem>

          <TroubleshootingItem title="Authentication errors">
            <ul className="list-disc list-inside space-y-1 text-sm text-secondary">
              <li>Regenerate your token in Melting Settings → Connectors</li>
              <li>Make sure there are no extra spaces around the token in your config</li>
              <li>Verify your Melting account is active</li>
            </ul>
          </TroubleshootingItem>

          <TroubleshootingItem title="'uvx' command not found">
            <p className="text-sm text-secondary mb-2">
              You need to have <code className="px-1 py-0.5 bg-elevated rounded">uv</code>{' '}
              installed. Install it with:
            </p>
            <div className="rounded-lg bg-elevated p-3 font-mono text-sm">
              curl -LsSf https://astral.sh/uv/install.sh | sh
            </div>
            <p className="text-sm text-muted mt-2">
              Or see{' '}
              <a
                href="https://github.com/astral-sh/uv"
                target="_blank"
                rel="noopener noreferrer"
                className="text-accent hover:underline"
              >
                uv installation docs
              </a>
              .
            </p>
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
          <p className="text-sm text-secondary mb-4">
            If you've followed all the steps and are still experiencing problems, the
            issue may be with Claude Desktop's MCP support. Check the{' '}
            <a
              href="https://docs.anthropic.com/en/docs/claude-desktop/mcp"
              target="_blank"
              rel="noopener noreferrer"
              className="text-accent hover:underline"
            >
              Claude Desktop MCP documentation
            </a>{' '}
            for additional troubleshooting steps.
          </p>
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

function CodeBlock({ code, filename }: { code: string; filename?: string }) {
  const [copied, setCopied] = useState(false);

  const handleCopy = async () => {
    await navigator.clipboard.writeText(code);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  return (
    <div className="rounded-lg bg-elevated overflow-hidden">
      {filename && (
        <div className="flex items-center justify-between px-4 py-2 border-b border-border">
          <span className="text-xs text-muted">{filename}</span>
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
      )}
      <pre className="p-4 overflow-x-auto">
        <code className="text-sm text-primary font-mono">{code}</code>
      </pre>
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
