/**
 * ConnectMCPStep
 *
 * Final step in the onboarding flow. Display-only MCP connection page:
 * copyable MCP URL, Claude and ChatGPT setup cards with external links,
 * and "set up later" messaging. Completion is handled by the modal footer's
 * Done button (no Next button on this step). No actual connection required.
 */

import { useState } from 'react';
import { Check, Copy, Sparkles } from 'lucide-react';
import { CopyableURL, PlatformCard, MCP_URL, MCP_NAME } from '@/components/connect-mcp';

function CopyableNameRow({ name }: { name: string }) {
  const [copied, setCopied] = useState(false);

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(name);
    } catch {
      const el = document.createElement('textarea');
      el.value = name;
      document.body.appendChild(el);
      el.select();
      document.execCommand('copy');
      document.body.removeChild(el);
    }
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  return (
    <div className="flex items-center gap-2 px-4 py-3">
      <span className="text-xs text-muted-foreground w-8 shrink-0">Name</span>
      <code className="flex-1 text-sm text-foreground font-mono">{name}</code>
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
  );
}

export function ConnectMCPStep() {
  return (
    <div data-step="connect_mcp" className="space-y-6">
      {/* Heading */}
      <div>
        <h2 className="text-lg font-semibold text-foreground mb-1">
          Connect your AI assistant
        </h2>
        <p className="text-sm text-muted-foreground">
          Use Claude or ChatGPT to search jobs, track companies, and draft
          outreach — all through conversation. Your AI assistant becomes your
          job search copilot.
        </p>
      </div>

      {/* Resume tip */}
      <div className="flex gap-3 rounded-lg border border-primary/20 bg-primary/5 p-4">
        <Sparkles className="w-4 h-4 text-primary mt-0.5 shrink-0" />
        <div className="space-y-1">
          <p className="text-sm font-medium text-foreground">
            Let AI fill your profile for you
          </p>
          <p className="text-xs text-muted-foreground">
            Once connected, just say{' '}
            <span className="font-medium text-foreground">
              "Fill my full profile based on my resume"
            </span>{' '}
            and your AI assistant will populate everything automatically from the resume you uploaded.
          </p>
        </div>
      </div>

      {/* Connection details: Name + URL in a single centered card */}
      <div className="max-w-sm mx-auto bg-elevated border border-border rounded-lg overflow-hidden">
        <CopyableNameRow name={MCP_NAME} />
        <div className="border-t border-border" />
        <CopyableURL url={MCP_URL} inlineLabel="URL" />
      </div>

      {/* Platform cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
        <PlatformCard platform="claude" />
        <PlatformCard platform="chatgpt" />
      </div>

      {/* Set up later messaging */}
      <p className="text-center text-xs text-muted-foreground">
        You can also set this up later from{' '}
        <span className="text-foreground">Settings → Integrations</span>.
      </p>
    </div>
  );
}
