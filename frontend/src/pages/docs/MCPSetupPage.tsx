import { useState } from 'react';
import { motion } from 'framer-motion';
import { Link } from 'react-router-dom';
import {
  AlertCircle,
  ExternalLink,
  ChevronDown,
  CheckCircle2,
} from 'lucide-react';
import { MCP_SERVER_URL, MCP_PLATFORMS, type McpPlatform } from '@/lib/mcp-content';
import { cn } from '@/lib/utils';

const fade = {
  hidden: { opacity: 0, y: 12 },
  show: (i: number) => ({ opacity: 1, y: 0, transition: { delay: i * 0.08, duration: 0.4 } }),
};

export function MCPSetupPage() {
  const [selectedPlatform, setSelectedPlatform] = useState<McpPlatform>('claude');

  return (
    <div className="space-y-12">
      <motion.div variants={fade} initial="hidden" animate="show" custom={0} className="space-y-4">
        <h1 className="text-4xl font-bold tracking-tight text-foreground" style={{ fontFamily: "'Syne', sans-serif" }}>
          Setup Guide
        </h1>
        <p className="text-lg text-muted-foreground leading-relaxed max-w-2xl">
          Step-by-step instructions to configure your AI assistant with Melting MCP.
        </p>
      </motion.div>

      {/* Platform Selector */}
      <motion.div variants={fade} initial="hidden" animate="show" custom={1} className="space-y-4">
        <h2 className="text-xl font-bold text-foreground" style={{ fontFamily: "'Syne', sans-serif" }}>
          Choose Your Platform
        </h2>
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
          {(Object.entries(MCP_PLATFORMS) as [McpPlatform, typeof MCP_PLATFORMS[McpPlatform]][]).map(([key, platform]) => (
            <button
              key={key}
              onClick={() => setSelectedPlatform(key)}
              className={cn(
                'rounded-xl border p-4 text-left transition-all',
                selectedPlatform === key
                  ? 'border-primary bg-primary/10'
                  : 'border-border bg-card/40 hover:border-muted-foreground/30'
              )}
            >
              <p className="font-semibold text-foreground">{platform.name}</p>
              <p className="text-xs text-muted-foreground mt-1">{platform.cost}</p>
            </button>
          ))}
        </div>
        <p className="text-sm text-muted-foreground">{MCP_PLATFORMS[selectedPlatform].description}</p>
      </motion.div>

      {/* Table of Contents */}
      <motion.div variants={fade} initial="hidden" animate="show" custom={2}>
        <div className="rounded-xl border border-border bg-card/40 p-5">
          <p className="text-sm text-muted-foreground mb-3">On this page</p>
          <div className="flex flex-col gap-1.5">
            <a href="#requirements" className="text-sm text-primary hover:underline">Requirements</a>
            <a href="#configure" className="text-sm text-primary hover:underline">Configure {MCP_PLATFORMS[selectedPlatform].name}</a>
            <a href="#verify" className="text-sm text-primary hover:underline">Verify Connection</a>
            <a href="#troubleshooting" className="text-sm text-primary hover:underline">Troubleshooting</a>
          </div>
        </div>
      </motion.div>

      {/* Requirements */}
      <motion.div variants={fade} initial="hidden" animate="show" custom={3} id="requirements" className="space-y-4">
        <h2 className="text-xl font-bold text-foreground" style={{ fontFamily: "'Syne', sans-serif" }}>Requirements</h2>
        <div className="space-y-4">
          {selectedPlatform === 'claude' && (
            <>
              <div className="rounded-xl border border-border bg-card/60 p-5 space-y-2">
                <h3 className="font-semibold text-foreground">Claude (Desktop, Web, or Claude Code)</h3>
                <p className="text-sm text-muted-foreground">MCP works with Claude Desktop app, Claude on the web, or Claude Code CLI.</p>
                <a href="https://claude.ai/download" target="_blank" rel="noopener noreferrer" className="text-sm text-primary hover:underline inline-flex items-center gap-1">
                  Download Claude Desktop <ExternalLink className="w-3 h-3" />
                </a>
              </div>
              <div className="rounded-xl border border-border bg-card/60 p-5 space-y-2">
                <h3 className="font-semibold text-foreground">Claude Pro Subscription</h3>
                <p className="text-sm text-muted-foreground">MCP features require a Claude Pro subscription (~$20/month). The free tier does not support MCP connections.</p>
              </div>
            </>
          )}
          {selectedPlatform === 'chatgpt' && (
            <>
              <div className="rounded-xl border border-border bg-card/60 p-5 space-y-2">
                <h3 className="font-semibold text-foreground">ChatGPT Pro or Plus</h3>
                <p className="text-sm text-muted-foreground">MCP support requires a ChatGPT Pro or Plus subscription (~$20/month) to access Developer Mode.</p>
                <a href="https://chat.openai.com" target="_blank" rel="noopener noreferrer" className="text-sm text-primary hover:underline inline-flex items-center gap-1">
                  ChatGPT <ExternalLink className="w-3 h-3" />
                </a>
              </div>
              <div className="rounded-xl border border-border bg-card/60 p-5 space-y-2">
                <h3 className="font-semibold text-foreground">Developer Mode Access</h3>
                <p className="text-sm text-muted-foreground">Developer Mode must be enabled in your ChatGPT settings. This is available to Pro/Plus subscribers.</p>
              </div>
            </>
          )}
          {selectedPlatform === 'gemini' && (
            <>
              <div className="rounded-xl border border-border bg-card/60 p-5 space-y-2">
                <h3 className="font-semibold text-foreground">Gemini</h3>
                <p className="text-sm text-muted-foreground">Access Gemini at gemini.google.com or via the Gemini app.</p>
                <a href="https://gemini.google.com" target="_blank" rel="noopener noreferrer" className="text-sm text-primary hover:underline inline-flex items-center gap-1">
                  Open Gemini <ExternalLink className="w-3 h-3" />
                </a>
              </div>
              <div className="rounded-xl border border-border bg-card/60 p-5 space-y-2">
                <h3 className="font-semibold text-foreground">Google AI Pro Subscription</h3>
                <p className="text-sm text-muted-foreground">MCP features require a Google AI Pro subscription (~$20/month).</p>
              </div>
            </>
          )}
          <div className="rounded-xl border border-border bg-card/60 p-5 space-y-2">
            <h3 className="font-semibold text-foreground">Melting Account</h3>
            <p className="text-sm text-muted-foreground">
              You need an active Melting account.{' '}
              <Link to="/apply" className="text-primary hover:underline">Request access</Link>{' '}
              if you don't have one yet.
            </p>
          </div>
        </div>
      </motion.div>

      {/* Configure - Platform Specific */}
      <motion.div variants={fade} initial="hidden" animate="show" custom={4} id="configure" className="space-y-6">
        <h2 className="text-xl font-bold text-foreground" style={{ fontFamily: "'Syne', sans-serif" }}>
          Configure {MCP_PLATFORMS[selectedPlatform].name}
        </h2>

        {/* Claude Setup */}
        {selectedPlatform === 'claude' && (
          <div className="space-y-5">
            {[
              { num: 1, title: "Open Settings", desc: <>Go to <span className="text-foreground font-medium">Settings → Connectors</span> in Claude (Desktop, Web, or Claude Code).</> },
              { num: 2, title: "Add custom connector", desc: <>Click <span className="text-foreground font-medium">"Add custom connector"</span> at the bottom of the Connectors section.</> },
            ].map((step) => (
              <div key={step.num} className="flex gap-4">
                <div className="w-8 h-8 rounded-full bg-primary flex items-center justify-center text-primary-foreground text-sm font-bold flex-shrink-0 mt-0.5">{step.num}</div>
                <div className="space-y-3 flex-1">
                  <h3 className="font-semibold text-foreground text-lg">{step.title}</h3>
                  <p className="text-muted-foreground">{step.desc}</p>
                </div>
              </div>
            ))}
            <div className="flex gap-4">
              <div className="w-8 h-8 rounded-full bg-primary flex items-center justify-center text-primary-foreground text-sm font-bold flex-shrink-0 mt-0.5">3</div>
              <div className="space-y-3 flex-1">
                <h3 className="font-semibold text-foreground text-lg">Enter connector details</h3>
                <p className="text-muted-foreground">Fill in the following and click "Add":</p>
                <div className="rounded-lg border border-border bg-card/60 overflow-hidden">
                  <div className="flex items-center border-b border-border px-4 py-2.5">
                    <span className="text-sm text-muted-foreground w-16">Name:</span>
                    <code className="text-sm text-foreground font-mono bg-secondary/50 px-2 py-0.5 rounded">Melting</code>
                  </div>
                  <div className="flex items-center px-4 py-2.5">
                    <span className="text-sm text-muted-foreground w-16">URL:</span>
                    <code className="text-sm text-foreground font-mono bg-secondary/50 px-2 py-0.5 rounded">{MCP_SERVER_URL}</code>
                  </div>
                </div>
              </div>
            </div>
            <div className="flex gap-4">
              <div className="w-8 h-8 rounded-full bg-primary flex items-center justify-center text-primary-foreground text-sm font-bold flex-shrink-0 mt-0.5">4</div>
              <div className="space-y-3 flex-1">
                <h3 className="font-semibold text-foreground text-lg">Authenticate</h3>
                <p className="text-muted-foreground">A browser window will open. Sign in with your Melting account and authorize the connection.</p>
              </div>
            </div>
          </div>
        )}

        {/* ChatGPT Setup */}
        {selectedPlatform === 'chatgpt' && (
          <div className="space-y-6">
            <div>
              <h3 className="font-medium text-foreground mb-3">1. Enable Developer Mode</h3>
              <p className="text-muted-foreground mb-3">
                Go to <strong>Settings → Apps</strong>, then turn on the <strong>Developer mode</strong> toggle.
              </p>
              <div className="rounded-lg border border-warning/30 bg-warning/10 p-4">
                <p className="text-sm text-muted-foreground">
                  <strong>Note:</strong> Developer Mode requires a ChatGPT Pro or Plus subscription (~$20/month).
                  If you don't see this option, upgrade your account first.
                </p>
              </div>
            </div>

            <div>
              <h3 className="font-medium text-foreground mb-3">2. Create Melting App</h3>
              <p className="text-muted-foreground mb-3">
                In <strong>Settings → Apps</strong>, click <strong>"Create app"</strong> and enter:
              </p>
              <div className="rounded-lg border border-border bg-surface p-4 space-y-3">
                <div className="flex items-center gap-3">
                  <span className="text-sm text-muted-foreground w-16">Name:</span>
                  <code className="px-2 py-1 bg-elevated rounded font-mono text-foreground">Melting</code>
                </div>
                <div className="flex items-center gap-3">
                  <span className="text-sm text-muted-foreground w-16">URL:</span>
                  <code className="px-2 py-1 bg-elevated rounded font-mono text-foreground text-sm">{MCP_SERVER_URL}</code>
                </div>
              </div>
              <p className="text-sm text-muted-foreground mt-3">
                ChatGPT will automatically discover the OAuth endpoints and prompt you to authenticate.
              </p>
            </div>

            <div>
              <h3 className="font-medium text-foreground mb-3">3. Authorize Access</h3>
              <p className="text-muted-foreground">
                When prompted, log in to your Melting account and grant ChatGPT permission to access your data.
                You can revoke access anytime from Settings → Connectors in Melting.
              </p>
            </div>

            <div>
              <h3 className="font-medium text-foreground mb-3">4. For Workspace/Team Accounts</h3>
              <p className="text-muted-foreground">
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
              <h3 className="font-medium text-foreground mb-3">1. Subscribe to Google AI Pro</h3>
              <p className="text-muted-foreground mb-3">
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
              <h3 className="font-medium text-foreground mb-3">2. Enable MCP connectors</h3>
              <p className="text-muted-foreground mb-3">
                In Gemini settings, navigate to the MCP/Extensions section and enable custom connectors.
              </p>
            </div>

            <div>
              <h3 className="font-medium text-foreground mb-3">3. Add Melting as an MCP connector</h3>
              <p className="text-muted-foreground mb-3">
                Add a new MCP server with the following:
              </p>
              <div className="rounded-lg border border-border bg-surface p-4 space-y-3">
                <div className="flex items-center gap-3">
                  <span className="text-sm text-muted-foreground w-16">Name:</span>
                  <code className="px-2 py-1 bg-elevated rounded font-mono text-foreground">Melting</code>
                </div>
                <div className="flex items-center gap-3">
                  <span className="text-sm text-muted-foreground w-16">URL:</span>
                  <code className="px-2 py-1 bg-elevated rounded font-mono text-foreground text-sm">{MCP_SERVER_URL}</code>
                </div>
              </div>
              <p className="text-sm text-muted-foreground mt-3">
                Gemini will use OAuth to authenticate when you first connect.
              </p>
            </div>

            <div>
              <h3 className="font-medium text-foreground mb-3">4. Authorize access</h3>
              <p className="text-muted-foreground">
                When prompted, log in to your Melting account and grant Gemini permission to access your data.
                You can revoke access anytime from Settings → Connectors in Melting.
              </p>
            </div>
          </div>
        )}
      </motion.div>

      {/* Verify */}
      <motion.div variants={fade} initial="hidden" animate="show" custom={5} id="verify" className="space-y-4">
        <h2 className="text-xl font-bold text-foreground" style={{ fontFamily: "'Syne', sans-serif" }}>Verify Connection</h2>
        <p className="text-muted-foreground">Try asking Claude one of these prompts:</p>
        <div className="space-y-2">
          {["\"Show me my tracked companies\"", "\"What's in my job pipeline?\"", "\"Research Anthropic for me\""].map((prompt) => (
            <div key={prompt} className="rounded-lg border border-border bg-card/60 px-4 py-3 flex items-center gap-3">
              <CheckCircle2 className="w-4 h-4 text-success flex-shrink-0" />
              <code className="text-sm text-foreground font-mono">{prompt}</code>
            </div>
          ))}
        </div>
      </motion.div>

      {/* Troubleshooting */}
      <motion.div variants={fade} initial="hidden" animate="show" custom={6} id="troubleshooting" className="space-y-4">
        <h2 className="text-xl font-bold text-foreground" style={{ fontFamily: "'Syne', sans-serif" }}>Troubleshooting</h2>
        <div className="space-y-4">
          {selectedPlatform === 'claude' && (
            <>
              <TroubleshootingItem title="Claude doesn't recognize Melting tools">
                <ul className="list-disc list-inside space-y-1 text-sm text-muted-foreground">
                  <li>Make sure you enabled the Melting connector for the conversation (click "+" → Connectors)</li>
                  <li>Verify the connector shows as "Connected" in Settings → Connectors</li>
                  <li>Try disconnecting and reconnecting the connector</li>
                </ul>
              </TroubleshootingItem>

              <TroubleshootingItem title="Can't find 'Add custom connector'">
                <ul className="list-disc list-inside space-y-1 text-sm text-muted-foreground">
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
                <ul className="list-disc list-inside space-y-1 text-sm text-muted-foreground">
                  <li>Verify you have a ChatGPT Pro or Plus subscription</li>
                  <li>For team accounts, ask your workspace admin to enable Developer Mode</li>
                  <li>Try refreshing the page or logging out and back in</li>
                </ul>
              </TroubleshootingItem>

              <TroubleshootingItem title="MCP connector not connecting">
                <ul className="list-disc list-inside space-y-1 text-sm text-muted-foreground">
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
                <ul className="list-disc list-inside space-y-1 text-sm text-muted-foreground">
                  <li>Verify you have a Google AI Pro subscription</li>
                  <li>MCP connectors may be in Settings → Extensions or a similar section</li>
                  <li>Try refreshing the page or logging out and back in</li>
                </ul>
              </TroubleshootingItem>

              <TroubleshootingItem title="MCP connector not connecting">
                <ul className="list-disc list-inside space-y-1 text-sm text-muted-foreground">
                  <li>Verify the URL is exactly: https://melting.live/mcp</li>
                  <li>Check that MCP connectors are enabled in Gemini settings</li>
                  <li>Try removing and re-adding the connector</li>
                </ul>
              </TroubleshootingItem>
            </>
          )}

          <TroubleshootingItem title="Authentication errors">
            <ul className="list-disc list-inside space-y-1 text-sm text-muted-foreground">
              <li>Try disconnecting and reconnecting in Settings → Connectors</li>
              <li>Clear your browser cookies for melting.live and try again</li>
              <li>Verify your Melting account is active</li>
            </ul>
          </TroubleshootingItem>

          <TroubleshootingItem title="Connection works but some tools fail">
            <ul className="list-disc list-inside space-y-1 text-sm text-muted-foreground">
              <li>Make sure your Melting account has the necessary data (e.g., tracked companies)</li>
              <li>Check that your Gmail is connected in Melting for email-related tools</li>
              <li>Some tools require specific data to exist before they can be used</li>
            </ul>
          </TroubleshootingItem>
        </div>
      </motion.div>

      {/* Help */}
      <motion.div variants={fade} initial="hidden" animate="show" custom={7}>
        <div className="rounded-xl border border-border bg-card/60 p-6">
          <h3 className="font-semibold text-foreground mb-2">Still having issues?</h3>
          <p className="text-muted-foreground leading-relaxed mb-4">
            If you've followed all the steps and are still experiencing problems,
            check the platform-specific documentation:
          </p>
          <div className="flex flex-wrap gap-3 mb-4">
            <a href="https://support.claude.com/en/articles/11175166-getting-started-with-custom-connectors-using-remote-mcp" target="_blank" rel="noopener noreferrer" className="text-sm text-primary hover:underline inline-flex items-center gap-1">
              Claude Desktop Docs <ExternalLink className="h-3 w-3" />
            </a>
            <a href="https://help.openai.com/en/articles/12584461-developer-mode-apps-and-full-mcp-connectors-in-chatgpt-beta" target="_blank" rel="noopener noreferrer" className="text-sm text-primary hover:underline inline-flex items-center gap-1">
              ChatGPT Developer Mode <ExternalLink className="h-3 w-3" />
            </a>
            <a href="https://geminicli.com/docs/tools/mcp-server/" target="_blank" rel="noopener noreferrer" className="text-sm text-primary hover:underline inline-flex items-center gap-1">
              Gemini CLI Docs <ExternalLink className="h-3 w-3" />
            </a>
          </div>
          <Link to="/docs/ai-agent/faq" className="text-sm text-primary hover:underline">
            View FAQ →
          </Link>
        </div>
      </motion.div>
    </div>
  );
}


function TroubleshootingItem({ title, children }: { title: string; children: React.ReactNode }) {
  const [isOpen, setIsOpen] = useState(false);

  return (
    <div className="rounded-xl border border-border bg-card/60 overflow-hidden">
      <button onClick={() => setIsOpen(!isOpen)} className="w-full flex items-center justify-between p-5 text-left cursor-pointer hover:bg-secondary/50 transition-all group">
        <div className="flex items-center gap-2">
          <AlertCircle className="w-4 h-4 text-warning flex-shrink-0" />
          <span className="font-semibold text-foreground text-sm group-hover:text-primary transition-colors">{title}</span>
        </div>
        <ChevronDown className={cn("w-5 h-5 text-muted-foreground group-hover:text-foreground transition-all", isOpen && "rotate-180")} />
      </button>
      {isOpen && <div className="px-5 pb-5 pl-11 -mt-1">{children}</div>}
    </div>
  );
}
