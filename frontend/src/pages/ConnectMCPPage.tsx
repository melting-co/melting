/**
 * Connect MCP Page
 *
 * Shown after onboarding. Displays the user's MCP server URL (copyable),
 * then shows Claude and ChatGPT setup cards with steps always visible.
 * Always skippable — "Continue to Dashboard" is never blocked.
 */

import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { ArrowRight, Copy, Check, ExternalLink } from 'lucide-react';
import { Button } from '@/components/ui';

// ---------------------------------------------------------------------------
// MCP Server URL
// ---------------------------------------------------------------------------

const MCP_URL = 'https://melting.live/mcp';

// ---------------------------------------------------------------------------
// Platform config
// ---------------------------------------------------------------------------

type Platform = 'claude' | 'chatgpt';

const PLATFORMS: Record<
  Platform,
  { label: string; steps: string[]; url: string }
> = {
  claude: {
    label: 'Claude',
    steps: [
      'Go to claude.ai and sign in to your account',
      'Open Settings → Integrations and add a new MCP server',
      'Paste your MCP URL (copied above) and save',
    ],
    url: 'https://claude.ai',
  },
  chatgpt: {
    label: 'ChatGPT',
    steps: [
      'Open ChatGPT → Settings → Connected Apps',
      'Search for Melting and click Connect',
      'Paste your MCP URL (copied above) and authorize',
    ],
    url: 'https://chatgpt.com',
  },
};

// ---------------------------------------------------------------------------
// Copyable MCP URL
// ---------------------------------------------------------------------------

function CopyableURL({ url }: { url: string }) {
  const [copied, setCopied] = useState(false);

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(url);
    } catch {
      const el = document.createElement('textarea');
      el.value = url;
      document.body.appendChild(el);
      el.select();
      document.execCommand('copy');
      document.body.removeChild(el);
    }
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  return (
    <div className="mb-10">
      <p className="text-sm font-medium text-foreground mb-1">Your MCP Server URL</p>
      <p className="text-xs text-muted-foreground mb-3">
        Copy this — you'll paste it in step 2 of whichever platform you use.
      </p>
      <div className="flex items-center gap-2 bg-elevated border border-border rounded-lg px-4 py-3">
        <code className="flex-1 text-sm text-foreground font-mono truncate">{url}</code>
        <button
          type="button"
          onClick={handleCopy}
          className="flex-shrink-0 flex items-center gap-1.5 text-xs text-muted-foreground hover:text-foreground transition-colors px-2 py-1 rounded-md hover:bg-surface"
        >
          {copied ? (
            <>
              <Check className="h-3.5 w-3.5 text-success" />
              <span className="text-success">Copied</span>
            </>
          ) : (
            <>
              <Copy className="h-3.5 w-3.5" />
              <span>Copy</span>
            </>
          )}
        </button>
      </div>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Platform Card
// ---------------------------------------------------------------------------

function PlatformCard({ platform }: { platform: Platform }) {
  const config = PLATFORMS[platform];

  return (
    <div className="w-full rounded-xl border border-border bg-elevated p-6 flex flex-col gap-5">

      {/* Header — name + redirect arrow */}
      <a
        href={config.url}
        target="_blank"
        rel="noopener noreferrer"
        className="inline-flex items-center gap-2 w-fit group"
      >
        <span className="text-base font-semibold text-foreground group-hover:text-accent transition-colors">
          {config.label}
        </span>
        <ExternalLink className="h-3.5 w-3.5 text-muted-foreground group-hover:text-accent transition-colors" />
      </a>

      {/* Steps */}
      <div className="space-y-3">
        {config.steps.map((step, i) => (
          <div key={i} className="flex gap-3">
            <span className="flex-shrink-0 w-5 h-5 rounded-full text-xs font-semibold flex items-center justify-center mt-0.5 text-accent bg-accent/10">
              {i + 1}
            </span>
            <p className="text-sm text-muted-foreground leading-snug">{step}</p>
          </div>
        ))}
      </div>

    </div>
  );
}

// ---------------------------------------------------------------------------
// Page
// ---------------------------------------------------------------------------

export function ConnectMCPPage() {
  const navigate = useNavigate();

  return (
    <div className="min-h-screen bg-background flex flex-col items-center justify-center px-4 py-12">
      <div className="w-full max-w-2xl">

        {/* Heading */}
        <div className="text-center mb-10">
          <h1 className="text-2xl font-semibold text-foreground mb-2">
            Connect your AI assistant
          </h1>
          <p className="text-sm text-muted-foreground">
            Use Claude or ChatGPT to search jobs, track companies, and draft outreach — all through conversation.
          </p>
        </div>

        {/* Copyable MCP URL */}
        <CopyableURL url={MCP_URL} />

        {/* Platform cards */}
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 mb-6">
          <PlatformCard platform="claude" />
          <PlatformCard platform="chatgpt" />
        </div>

        {/* Skip hint */}
        <p className="text-center text-xs text-muted-foreground mb-8">
          You can also set this up later from{' '}
          <span className="text-foreground">Settings → Integrations</span>.
        </p>

        {/* CTA */}
        <div className="flex justify-center">
          <Button onClick={() => navigate('/checklist')} className="gap-2">
            Continue to Dashboard
            <ArrowRight className="h-4 w-4" />
          </Button>
        </div>

      </div>
    </div>
  );
}
