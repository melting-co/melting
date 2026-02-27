/**
 * Connect MCP - Shared constants and config
 */

export const MCP_URL = 'https://melting.live/mcp';
export const MCP_NAME = 'Melting';

export type Platform = 'claude' | 'chatgpt';

export const PLATFORMS: Record<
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
