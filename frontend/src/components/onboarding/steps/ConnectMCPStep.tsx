/**
 * ConnectMCPStep
 *
 * Step 4 in the onboarding flow. Shows platform tab selector (Claude/ChatGPT),
 * tutorial video embed for the selected platform, written setup steps as fallback,
 * copyable MCP Name + URL, and "set up later" messaging.
 */

import { useState } from 'react';
import { Check, Copy, Sparkles } from 'lucide-react';
import { CopyableURL, PlatformCard, MCP_URL, MCP_NAME, PLATFORMS } from '@/components/connect-mcp';
import type { Platform } from '@/components/connect-mcp';
import { VideoEmbed } from '@/components/ui/video-embed';
import { copyToClipboard, cn } from '@/lib/utils';

const VIDEO_IDS: Record<Platform, string> = {
  claude: 'EE8FblfZxCe',
  chatgpt: 'Pux5xYUYQk8',
};

function CopyableNameRow({ name }: { name: string }) {
  const [copied, setCopied] = useState(false);

  const handleCopy = async () => {
    await copyToClipboard(name);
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
  const [platform, setPlatform] = useState<Platform>('claude');

  return (
    <div data-step="connect_mcp" className="space-y-6">
      {/* Heading */}
      <div>
        <h2 className="text-lg font-semibold text-foreground mb-1">
          Connect Your AI Assistant
        </h2>
        <p className="text-sm text-muted-foreground">
          Melting works best with an AI assistant. Connect to get job matching,
          outreach, and auto-apply.
        </p>
      </div>

      {/* AI profile fill tip */}
      <div className="flex gap-3 rounded-lg border border-primary/20 bg-primary/10 p-4">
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

      {/* Platform tab selector */}
      <div className="flex gap-2">
        {(['claude', 'chatgpt'] as const).map((p) => (
          <button
            key={p}
            type="button"
            onClick={() => setPlatform(p)}
            className={cn(
              'flex-1 px-4 py-3 rounded-lg border text-sm font-medium transition-colors',
              platform === p
                ? 'border-accent bg-accent/20 text-accent'
                : 'border-border bg-elevated text-muted-foreground hover:text-foreground hover:border-foreground/20'
            )}
          >
            {PLATFORMS[p].label}
          </button>
        ))}
      </div>

      {/* Platform-specific setup card */}
      <PlatformCard platform={platform} />

      {/* Connection details: Name + URL */}
      <div className="bg-elevated border border-border rounded-lg overflow-hidden">
        <div className="px-4 py-3 border-b border-border">
          <p className="text-sm font-medium text-foreground">Your connector details</p>
          <p className="text-xs text-muted-foreground">Copy and paste these when prompted</p>
        </div>
        <CopyableNameRow name={MCP_NAME} />
        <div className="border-t border-border" />
        <CopyableURL url={MCP_URL} inlineLabel="URL" />
      </div>

      {/* Tutorial video */}
      <div className="space-y-2">
        <p className="text-sm text-muted-foreground font-medium">
          Or watch the video walkthrough:
        </p>
        <VideoEmbed
          videoId={VIDEO_IDS[platform]}
          title={`Setting up Melting with ${PLATFORMS[platform].label}`}
        />
      </div>

      {/* Set up later messaging */}
      <p className="text-center text-xs text-muted-foreground">
        You can also set this up later from{' '}
        <span className="text-foreground">Settings → Integrations</span>.
      </p>
    </div>
  );
}
