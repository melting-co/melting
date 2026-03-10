import { useState } from 'react';
import { motion } from 'framer-motion';
import { Link } from 'react-router-dom';
import { CheckCircle2, ArrowRight, ExternalLink, Play } from 'lucide-react';
import { MCP_SERVER_URL, MCP_PLATFORMS, type McpPlatform } from '@/lib/mcp-content';
import { VideoEmbed } from '@/components/ui/video-embed';
import { cn } from '@/lib/utils';

// Video IDs for each platform
const SETUP_VIDEOS = {
  claude: {
    web: { id: '8edPFN5ZqQM', title: 'Claude.ai (Web) Setup' },
    desktop: { id: 'EE8FblfZxCe', title: 'Claude Desktop Setup' },
  },
  chatgpt: { id: 'Pux5xYUYQk8', title: 'ChatGPT Setup' },
  gemini: null, // No video yet
} as const;

const fade = {
  hidden: { opacity: 0, y: 12 },
  show: (i: number) => ({ opacity: 1, y: 0, transition: { delay: i * 0.08, duration: 0.4 } }),
};

export function MCPGettingStartedPage() {
  const [selectedPlatform, setSelectedPlatform] = useState<McpPlatform>('claude');

  return (
    <div className="space-y-12">
      <motion.div variants={fade} initial="hidden" animate="show" custom={0} className="space-y-4">
        <h1 className="text-4xl font-bold tracking-tight text-foreground" style={{ fontFamily: "'Syne', sans-serif" }}>
          Getting Started
        </h1>
        <p className="text-lg text-muted-foreground leading-relaxed max-w-2xl">
          Connect Melting to your AI assistant in under 5 minutes. Pick your platform and follow the setup guide.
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
        <p className="text-sm text-muted-foreground">Desktop app, Web, and Claude Code</p>
      </motion.div>

      {/* Video Walkthrough */}
      {selectedPlatform === 'claude' && (
        <motion.div variants={fade} initial="hidden" animate="show" custom={2} className="space-y-4">
          <div className="flex items-center gap-2 text-sm text-muted-foreground">
            <Play className="w-4 h-4" />
            <span>Watch the setup walkthrough</span>
          </div>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div className="space-y-2">
              <p className="text-sm font-medium text-foreground">Claude.ai (Web)</p>
              <VideoEmbed videoId={SETUP_VIDEOS.claude.web.id} title={SETUP_VIDEOS.claude.web.title} />
            </div>
            <div className="space-y-2">
              <p className="text-sm font-medium text-foreground">Claude Desktop</p>
              <VideoEmbed videoId={SETUP_VIDEOS.claude.desktop.id} title={SETUP_VIDEOS.claude.desktop.title} />
            </div>
          </div>
        </motion.div>
      )}

      {selectedPlatform === 'chatgpt' && SETUP_VIDEOS.chatgpt && (
        <motion.div variants={fade} initial="hidden" animate="show" custom={2} className="space-y-4">
          <div className="flex items-center gap-2 text-sm text-muted-foreground">
            <Play className="w-4 h-4" />
            <span>Watch the setup walkthrough</span>
          </div>
          <VideoEmbed videoId={SETUP_VIDEOS.chatgpt.id} title={SETUP_VIDEOS.chatgpt.title} />
        </motion.div>
      )}

      {/* Prerequisites */}
      <motion.div variants={fade} initial="hidden" animate="show" custom={2} className="space-y-4">
        <h2 className="text-xl font-bold text-foreground" style={{ fontFamily: "'Syne', sans-serif" }}>
          Prerequisites
        </h2>
        <div className="space-y-3">
          <div className="flex items-start gap-3">
            <CheckCircle2 className="w-5 h-5 text-success mt-0.5 flex-shrink-0" />
            <span className="text-muted-foreground">
              A Melting account (<Link to="/apply" className="text-primary hover:underline">request access</Link> if you don't have one)
            </span>
          </div>

          {selectedPlatform === 'claude' && (
            <>
              <div className="flex items-start gap-3">
                <CheckCircle2 className="w-5 h-5 text-success mt-0.5 flex-shrink-0" />
                <span className="text-muted-foreground">
                  Claude Desktop,{' '}
                  <a
                    href="https://claude.ai"
                    target="_blank"
                    rel="noopener noreferrer"
                    className="text-primary hover:underline inline-flex items-center gap-1"
                  >
                    Claude Web <ExternalLink className="w-3 h-3" />
                  </a>
                  , or Claude Code
                </span>
              </div>
              <div className="flex items-start gap-3">
                <CheckCircle2 className="w-5 h-5 text-success mt-0.5 flex-shrink-0" />
                <span className="text-muted-foreground">
                  Claude Pro subscription (~$20/month) - required for MCP
                </span>
              </div>
            </>
          )}

          {selectedPlatform === 'chatgpt' && (
            <>
              <div className="flex items-start gap-3">
                <CheckCircle2 className="w-5 h-5 text-success mt-0.5 flex-shrink-0" />
                <span className="text-muted-foreground">
                  <a
                    href="https://chat.openai.com"
                    target="_blank"
                    rel="noopener noreferrer"
                    className="text-primary hover:underline inline-flex items-center gap-1"
                  >
                    ChatGPT <ExternalLink className="w-3 h-3" />
                  </a>
                  {' '}account with Pro or Plus subscription (~$20/month)
                </span>
              </div>
              <div className="flex items-start gap-3">
                <CheckCircle2 className="w-5 h-5 text-success mt-0.5 flex-shrink-0" />
                <span className="text-muted-foreground">
                  Developer Mode enabled in ChatGPT settings
                </span>
              </div>
            </>
          )}

          {selectedPlatform === 'gemini' && (
            <>
              <div className="flex items-start gap-3">
                <CheckCircle2 className="w-5 h-5 text-success mt-0.5 flex-shrink-0" />
                <span className="text-muted-foreground">
                  <a
                    href="https://gemini.google.com"
                    target="_blank"
                    rel="noopener noreferrer"
                    className="text-primary hover:underline inline-flex items-center gap-1"
                  >
                    Gemini <ExternalLink className="w-3 h-3" />
                  </a>
                  {' '}account
                </span>
              </div>
              <div className="flex items-start gap-3">
                <CheckCircle2 className="w-5 h-5 text-success mt-0.5 flex-shrink-0" />
                <span className="text-muted-foreground">
                  Google AI Pro subscription (~$20/month) - required for MCP
                </span>
              </div>
            </>
          )}
        </div>
      </motion.div>

      {/* Steps */}
      <motion.div variants={fade} initial="hidden" animate="show" custom={3} className="space-y-6">
        <h2 className="text-xl font-bold text-foreground" style={{ fontFamily: "'Syne', sans-serif" }}>
          Quick Setup
        </h2>
        <div className="space-y-6">
          {selectedPlatform === 'claude' && (
            <>
              <Step number={1} title="Add custom connector">
                <p className="text-muted-foreground leading-relaxed">
                  Go to <span className="text-foreground font-medium">Settings → Connectors</span> and click <span className="text-foreground font-medium">"Add custom connector"</span>.
                </p>
              </Step>
              <Step number={2} title="Enter connector details">
                <p className="text-muted-foreground leading-relaxed mb-3">Fill in the following and click "Add":</p>
                <div className="rounded-lg border border-border bg-card/60 overflow-hidden">
                  <div className="flex items-center border-b border-border last:border-0 px-4 py-2.5">
                    <span className="text-sm text-muted-foreground w-16">Name:</span>
                    <code className="text-sm text-foreground font-mono bg-secondary/50 px-2 py-0.5 rounded">Melting</code>
                  </div>
                  <div className="flex items-center px-4 py-2.5">
                    <span className="text-sm text-muted-foreground w-16">URL:</span>
                    <code className="text-sm text-foreground font-mono bg-secondary/50 px-2 py-0.5 rounded">{MCP_SERVER_URL}</code>
                  </div>
                </div>
              </Step>
              <Step number={3} title="Authenticate">
                <p className="text-muted-foreground leading-relaxed">
                  A browser window will open. Sign in with your Melting account and authorize the connection.
                </p>
              </Step>
              <Step number={4} title="Verify connection">
                <p className="text-muted-foreground leading-relaxed mb-3">Ask Claude something like:</p>
                <div className="rounded-lg border border-border bg-card/60 px-4 py-3">
                  <code className="text-sm text-foreground font-mono">"Show me my tracked companies"</code>
                </div>
              </Step>
            </>
          )}
          {selectedPlatform === 'chatgpt' && (
            <>
              <Step number={1} title="Enable Developer Mode">
                <p className="text-muted-foreground leading-relaxed">
                  Go to <span className="text-foreground font-medium">Settings → Apps</span>, then turn on the <span className="text-foreground font-medium">Developer mode</span> toggle.
                </p>
              </Step>
              <Step number={2} title="Create Melting app">
                <p className="text-muted-foreground leading-relaxed mb-3">In <span className="text-foreground font-medium">Settings → Apps</span>, click <span className="text-foreground font-medium">"Create app"</span>:</p>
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
              </Step>
              <Step number={3} title="Authorize access">
                <p className="text-muted-foreground leading-relaxed">
                  When prompted, log in to Melting and grant permission.
                </p>
              </Step>
              <Step number={4} title="Test the connection">
                <p className="text-muted-foreground leading-relaxed mb-3">Start a new conversation and try:</p>
                <div className="rounded-lg border border-border bg-card/60 px-4 py-3">
                  <code className="text-sm text-foreground font-mono">"Show me my tracked companies"</code>
                </div>
              </Step>
            </>
          )}
          {selectedPlatform === 'gemini' && (
            <>
              <Step number={1} title="Subscribe to Google AI Pro">
                <p className="text-muted-foreground leading-relaxed">
                  MCP requires Google AI Pro (~$20/month).{' '}
                  <a href="https://gemini.google/subscriptions/" target="_blank" rel="noopener noreferrer" className="text-primary hover:underline">
                    View plans
                  </a>
                </p>
              </Step>
              <Step number={2} title="Add Melting MCP connector">
                <p className="text-muted-foreground leading-relaxed mb-3">In Gemini settings, add a new MCP connector:</p>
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
              </Step>
              <Step number={3} title="Authorize access">
                <p className="text-muted-foreground leading-relaxed">
                  When prompted, log in to Melting and grant permission.
                </p>
              </Step>
              <Step number={4} title="Test the connection">
                <p className="text-muted-foreground leading-relaxed mb-3">Start a new conversation and try:</p>
                <div className="rounded-lg border border-border bg-card/60 px-4 py-3">
                  <code className="text-sm text-foreground font-mono">"Show me my tracked companies"</code>
                </div>
              </Step>
            </>
          )}
        </div>
      </motion.div>

      {/* Success */}
      <motion.div variants={fade} initial="hidden" animate="show" custom={4}>
        <div className="rounded-xl border border-success/30 bg-success/10 p-6">
          <div className="flex items-start gap-3">
            <CheckCircle2 className="h-5 w-5 text-success mt-0.5 flex-shrink-0" />
            <div>
              <h3 className="font-semibold text-foreground mb-2">You're all set!</h3>
              <p className="text-muted-foreground text-sm leading-relaxed">
                Your AI assistant can now access your Melting data. Try asking it to research a
                company, find jobs at your tracked companies, or draft outreach emails.
              </p>
            </div>
          </div>
        </div>
      </motion.div>

      {/* Next Steps */}
      <motion.div variants={fade} initial="hidden" animate="show" custom={5}>
        <h2 className="text-xl font-bold text-foreground mb-4" style={{ fontFamily: "'Syne', sans-serif" }}>Next Steps</h2>
        <div className="grid sm:grid-cols-2 gap-4">
          <NextStepCard to="/docs/ai-agent/workflows" title="Learn Workflows" description="Use slash commands for common tasks" />
          <NextStepCard to="/docs/ai-agent/tools" title="Explore Tools" description="See all available MCP tools" />
          <NextStepCard to="/docs/ai-agent/examples" title="See Examples" description="Example conversations to try" />
          <NextStepCard to="/docs/ai-agent/setup" title="Detailed Setup" description="Troubleshooting and advanced config" />
        </div>
      </motion.div>
    </div>
  );
}

function Step({ number, title, children }: { number: number; title: string; children: React.ReactNode }) {
  return (
    <div className="flex gap-4">
      <div className="w-8 h-8 rounded-full bg-primary flex items-center justify-center text-primary-foreground text-sm font-bold flex-shrink-0 mt-0.5">
        {number}
      </div>
      <div className="space-y-3 flex-1">
        <h3 className="font-semibold text-foreground text-lg">{title}</h3>
        {children}
      </div>
    </div>
  );
}

function NextStepCard({ to, title, description }: { to: string; title: string; description: string }) {
  return (
    <Link
      to={to}
      className="rounded-xl border border-border bg-card/40 p-4 hover:border-primary/30 transition-colors group flex items-center justify-between"
    >
      <div>
        <h3 className="font-medium text-foreground group-hover:text-primary transition-colors">{title}</h3>
        <p className="text-sm text-muted-foreground mt-0.5">{description}</p>
      </div>
      <ArrowRight className="h-4 w-4 text-muted-foreground group-hover:text-primary transition-colors" />
    </Link>
  );
}
