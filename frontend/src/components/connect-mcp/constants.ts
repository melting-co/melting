/**
 * Connect MCP - Shared constants and config
 */

export const MCP_URL = 'https://melting.live/mcp';
export const MCP_NAME = 'Melting';

export type Platform = 'claude' | 'chatgpt';

export const PLATFORMS: Record<
  Platform,
  { label: string; planNote: string; steps: string[]; url: string }
> = {
  claude: {
    label: 'Claude',
    planNote: 'All plans (Free: 1 connector · Pro/Max: unlimited)',
    steps: [
      'Go to claude.ai and sign in',
      'Open Settings → Connectors',
      'Click "Add custom connector" at the bottom',
      'Paste the Name and URL above, then click Add',
    ],
    url: 'https://claude.ai',
  },
  chatgpt: {
    label: 'ChatGPT',
    planNote: 'Requires Plus or Pro plan',
    steps: [
      'Go to chatgpt.com and sign in',
      'Open Settings → Apps',
      'Click "Create app" (under Advanced settings)',
      'Paste the Name and URL above, then click Create',
    ],
    url: 'https://chatgpt.com',
  },
};
