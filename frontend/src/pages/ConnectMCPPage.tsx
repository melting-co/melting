/**
 * Connect MCP Page
 *
 * Shown after onboarding. Displays the user's MCP server URL (copyable),
 * then shows Claude and ChatGPT setup cards with steps always visible.
 * Always skippable — "Continue to Dashboard" is never blocked.
 */

import { useNavigate } from 'react-router-dom';
import { ArrowRight } from 'lucide-react';
import { Button } from '@/components/ui';
import { CopyableURL, PlatformCard, MCP_URL } from '@/components/connect-mcp';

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
        <CopyableURL url={MCP_URL} className="mb-10" />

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
