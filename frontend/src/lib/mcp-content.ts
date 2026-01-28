/**
 * Shared content constants for MCP documentation
 */

// MCP Server URL (mounted in main API)
export const MCP_SERVER_URL = 'https://melting.live/mcp';

// Supported platforms
export type McpPlatform = 'claude' | 'chatgpt' | 'gemini';

export interface PlatformInfo {
  name: string;
  description: string;
  requiresPro: boolean;
  cost: string;
  supported: boolean;
}

export const MCP_PLATFORMS: Record<McpPlatform, PlatformInfo> = {
  claude: {
    name: 'Claude',
    description: 'Desktop app, Web, and Claude Code',
    requiresPro: true,
    cost: '~$20/month (Pro)',
    supported: true,
  },
  chatgpt: {
    name: 'ChatGPT',
    description: 'Developer Mode with MCP connectors',
    requiresPro: true,
    cost: '~$20/month (Pro/Plus)',
    supported: true,
  },
  gemini: {
    name: 'Gemini',
    description: 'Google AI with MCP support',
    requiresPro: true,
    cost: '~$20/month (Google AI Pro)',
    supported: true,
  },
};

// Claude Desktop configuration template
// Uses mcp-remote package to connect to remote MCP server
// OAuth 2.1 handles authentication automatically
export const MCP_CONFIG_TEMPLATE = `{
  "mcpServers": {
    "melting": {
      "command": "npx",
      "args": ["mcp-remote", "${MCP_SERVER_URL}"]
    }
  }
}`;

// Gemini CLI configuration template
// Add to ~/.gemini/settings.json
export const GEMINI_CONFIG_TEMPLATE = `{
  "mcpServers": {
    "melting": {
      "command": "npx",
      "args": ["mcp-remote", "${MCP_SERVER_URL}"]
    }
  }
}`;

// MCP Tool definitions
export interface McpTool {
  name: string;
  description: string;
  category: 'companies' | 'jobs' | 'contacts' | 'outreach' | 'sequences' | 'profile';
  parameters?: { name: string; type: string; required: boolean; description: string }[];
  example?: string;
}

export const MCP_TOOLS: McpTool[] = [
  // =========================================================================
  // COMPANY TOOLS (9)
  // =========================================================================
  {
    name: 'search_companies',
    description: 'Search for companies by name. Optionally search Apollo for companies not in local DB.',
    category: 'companies',
    parameters: [
      { name: 'query', type: 'string', required: true, description: 'Search query (company name or keywords)' },
      { name: 'include_apollo', type: 'boolean', required: false, description: 'Also search Apollo for external companies' },
    ],
    example: '"Find AI startups" or "Search for Stripe"',
  },
  {
    name: 'get_company',
    description: 'Get detailed information about a company including enrichment data (funding, tech stack, etc.)',
    category: 'companies',
    parameters: [
      { name: 'company_id', type: 'string', required: true, description: 'UUID of the company' },
    ],
  },
  {
    name: 'create_company',
    description: 'Create a company by domain. Returns existing record if already exists. New companies are auto-enriched via Apollo.',
    category: 'companies',
    parameters: [
      { name: 'domain', type: 'string', required: true, description: 'Company domain (e.g., "stripe.com")' },
    ],
    example: '"Add linear.app to the database"',
  },
  {
    name: 'update_company',
    description: 'Track, update, or untrack a company. Use action parameter to specify operation.',
    category: 'companies',
    parameters: [
      { name: 'company_id', type: 'string', required: true, description: 'UUID of the company' },
      { name: 'action', type: 'string', required: true, description: 'One of: track, update, untrack' },
      { name: 'interest_level', type: 'string', required: false, description: 'One of: interested, priority, paused, not_interested' },
      { name: 'notes', type: 'string', required: false, description: 'Notes about this company' },
    ],
    example: '"Track Stripe as a priority company" or "Untrack Linear"',
  },
  {
    name: 'get_tracked_companies',
    description: 'List your tracked companies with optional filtering',
    category: 'companies',
    parameters: [
      { name: 'interest_level', type: 'string', required: false, description: 'Filter by interest level' },
      { name: 'limit', type: 'number', required: false, description: 'Max number to return (default 100)' },
    ],
    example: '"Show my priority companies" or "List all tracked companies"',
  },
  {
    name: 'get_pursuit_status',
    description: 'Get your full pursuit status at a company. Aggregates data from tracked jobs and contacts.',
    category: 'companies',
    parameters: [
      { name: 'company_id', type: 'string', required: true, description: 'UUID of the tracked company' },
    ],
    example: '"What\'s my status at Stripe?"',
  },
  {
    name: 'get_company_report',
    description: 'Get an existing research report for a company. Check this BEFORE generating a new report.',
    category: 'companies',
    parameters: [
      { name: 'company_id', type: 'string', required: true, description: 'UUID of the company' },
    ],
    example: '"Show me the research report for Stripe"',
  },
  {
    name: 'get_company_report_prompt',
    description: 'Get the prompt template for generating a NEW company research report. Only use if no report exists.',
    category: 'companies',
    parameters: [
      { name: 'company_id', type: 'string', required: false, description: 'UUID of an existing company' },
      { name: 'domain', type: 'string', required: false, description: 'Company domain to look up (e.g., "stripe.com")' },
    ],
  },
  {
    name: 'save_company_report',
    description: 'Save a generated research report for a company.',
    category: 'companies',
    parameters: [
      { name: 'company_id', type: 'string', required: true, description: 'UUID of the company' },
      { name: 'report', type: 'object', required: true, description: 'The generated report matching the expected schema' },
    ],
  },

  // =========================================================================
  // JOB TOOLS (7)
  // =========================================================================
  {
    name: 'get_tracked_jobs',
    description: 'List your tracked jobs with optional filtering by company or status',
    category: 'jobs',
    parameters: [
      { name: 'company_id', type: 'string', required: false, description: 'Filter by company UUID' },
      { name: 'status', type: 'string', required: false, description: 'Filter by status: saved, applied, interviewing, offer, rejected, withdrawn' },
      { name: 'limit', type: 'number', required: false, description: 'Max number to return (default 50)' },
    ],
    example: '"Show my jobs in interviewing stage" or "What jobs am I tracking at Stripe?"',
  },
  {
    name: 'get_job',
    description: 'Get detailed information about a tracked job including company info and activity timeline',
    category: 'jobs',
    parameters: [
      { name: 'job_id', type: 'string', required: true, description: 'UUID of the job' },
    ],
  },
  {
    name: 'update_job',
    description: 'Track, update, or untrack a job. Use the action parameter to specify the operation.',
    category: 'jobs',
    parameters: [
      { name: 'job_id', type: 'string', required: true, description: 'UUID of the job' },
      { name: 'action', type: 'string', required: true, description: 'One of: track, update, untrack' },
      { name: 'status', type: 'string', required: false, description: 'New status: saved, applied, interviewing, offer, rejected, withdrawn' },
      { name: 'notes', type: 'string', required: false, description: 'Notes about this job' },
    ],
    example: '"Track this job" or "Move my Stripe job to interviewing"',
  },
  {
    name: 'get_company_jobs',
    description: 'Get all discovered jobs at a company from career page scraping',
    category: 'jobs',
    parameters: [
      { name: 'company_id', type: 'string', required: true, description: 'UUID of the company' },
      { name: 'department', type: 'string', required: false, description: 'Filter by department name' },
      { name: 'active_only', type: 'boolean', required: false, description: 'Only return active listings (default true)' },
      { name: 'limit', type: 'number', required: false, description: 'Max number to return (default 100)' },
    ],
    example: '"What engineering jobs does Linear have?"',
  },
  {
    name: 'discover_jobs',
    description: 'Trigger job discovery for a company. Scrapes their career page to find listings.',
    category: 'jobs',
    parameters: [
      { name: 'company_id', type: 'string', required: true, description: 'UUID of the company to discover jobs for' },
    ],
    example: '"Find jobs at Notion"',
  },
  {
    name: 'fetch_job_posting',
    description: 'Fetch a job posting URL and return its content for extraction. Use with update_job_details to enrich jobs.',
    category: 'jobs',
    parameters: [
      { name: 'url', type: 'string', required: true, description: 'URL of the job posting to fetch' },
    ],
    example: '"Fetch the job details from this Greenhouse link"',
  },
  {
    name: 'update_job_details',
    description: 'Save extracted job details (salary, requirements, skills, etc.) to enrich a job after fetching.',
    category: 'jobs',
    parameters: [
      { name: 'job_id', type: 'string', required: true, description: 'UUID of the job to update' },
      { name: 'description', type: 'string', required: true, description: 'Full job description text' },
      { name: 'requirements', type: 'string[]', required: false, description: 'List of requirements' },
      { name: 'salary_min', type: 'number', required: false, description: 'Minimum salary' },
      { name: 'salary_max', type: 'number', required: false, description: 'Maximum salary' },
      { name: 'skills', type: 'string[]', required: false, description: 'Required skills' },
      { name: 'remote_policy', type: 'string', required: false, description: 'Remote, Hybrid, or On-site' },
    ],
    example: '"Save the job details I just extracted"',
  },

  // =========================================================================
  // CONTACT TOOLS (6)
  // =========================================================================
  {
    name: 'get_tracked_contacts',
    description: 'List your tracked contacts with optional filtering',
    category: 'contacts',
    parameters: [
      { name: 'company_id', type: 'string', required: false, description: 'Filter by company UUID' },
      { name: 'temperature', type: 'string', required: false, description: 'Filter by relationship: cold, warm, hot' },
      { name: 'is_enrolled', type: 'boolean', required: false, description: 'Filter by sequence enrollment status' },
      { name: 'is_starred', type: 'boolean', required: false, description: 'Filter by starred status' },
      { name: 'limit', type: 'number', required: false, description: 'Max number to return (default 50)' },
    ],
    example: '"Show my warm contacts at Stripe" or "Who\'s enrolled in sequences?"',
  },
  {
    name: 'get_contact',
    description: 'Get detailed information about a tracked contact including company info and tracking status',
    category: 'contacts',
    parameters: [
      { name: 'contact_id', type: 'string', required: true, description: 'UUID of the contact' },
    ],
  },
  {
    name: 'update_contact',
    description: 'Track, update, or untrack a contact. Use action parameter to specify operation.',
    category: 'contacts',
    parameters: [
      { name: 'contact_id', type: 'string', required: true, description: 'UUID of the contact' },
      { name: 'action', type: 'string', required: true, description: 'One of: track, update, untrack' },
      { name: 'temperature', type: 'string', required: false, description: 'Relationship warmth: cold, warm, or hot' },
      { name: 'notes', type: 'string', required: false, description: 'Notes about this contact' },
      { name: 'tags', type: 'string[]', required: false, description: 'Tags list' },
      { name: 'is_starred', type: 'boolean', required: false, description: 'Whether to star this contact' },
      { name: 'how_we_met', type: 'string', required: false, description: 'How you met this person' },
      { name: 'can_refer_me', type: 'boolean', required: false, description: 'Whether they can refer you' },
    ],
    example: '"Track Sarah at Stripe" or "Mark Sarah as a warm contact"',
  },
  {
    name: 'enrich_contact',
    description: 'Enrich a contact with Apollo data (email, phone, LinkedIn, employment history). Uses Apollo credits.',
    category: 'contacts',
    parameters: [
      { name: 'contact_id', type: 'string', required: true, description: 'UUID of the contact to enrich' },
    ],
  },
  {
    name: 'get_company_contacts',
    description: 'Get all discovered contacts at a company from Apollo enrichment or manual entry',
    category: 'contacts',
    parameters: [
      { name: 'company_id', type: 'string', required: true, description: 'UUID of the company' },
      { name: 'title_filter', type: 'string', required: false, description: 'Filter by job title keyword' },
      { name: 'limit', type: 'number', required: false, description: 'Max number to return (default 100)' },
    ],
    example: '"Find engineering managers at Notion"',
  },
  {
    name: 'discover_contacts',
    description: 'Trigger contact discovery for a company via Apollo. Optionally filter by title keywords.',
    category: 'contacts',
    parameters: [
      { name: 'company_id', type: 'string', required: true, description: 'UUID of the company' },
      { name: 'title_keywords', type: 'string[]', required: false, description: 'Title keywords to filter (e.g., ["engineering", "cto"])' },
    ],
    example: '"Find engineering leaders at Stripe"',
  },

  // =========================================================================
  // OUTREACH TOOLS (5)
  // =========================================================================
  {
    name: 'get_templates',
    description: 'List your email templates. Templates contain {{variable}} placeholders for personalization.',
    category: 'outreach',
    parameters: [
      { name: 'channel', type: 'string', required: false, description: 'Filter by channel: email, linkedin' },
      { name: 'category', type: 'string', required: false, description: 'Filter by category: initial, follow_up, final, custom' },
      { name: 'search', type: 'string', required: false, description: 'Search by template name' },
      { name: 'limit', type: 'number', required: false, description: 'Max number to return (default 50)' },
    ],
  },
  {
    name: 'save_message_draft',
    description: 'Save an email draft for a contact. Works for both sequence and one-off emails - the system routes automatically.',
    category: 'outreach',
    parameters: [
      { name: 'contact_id', type: 'string', required: true, description: 'UUID of the contact' },
      { name: 'subject', type: 'string', required: true, description: 'Email subject' },
      { name: 'body', type: 'string', required: true, description: 'Email body (fully written, not a template)' },
      { name: 'template_id', type: 'string', required: false, description: 'Optional template ID this draft was based on' },
    ],
    example: '"Draft an intro email to Sarah at Stripe"',
  },
  {
    name: 'send_email',
    description: 'Send an email to a contact. If they have a pending draft, sends that; otherwise sends new email with provided content.',
    category: 'outreach',
    parameters: [
      { name: 'contact_id', type: 'string', required: true, description: 'UUID of the contact' },
      { name: 'subject', type: 'string', required: false, description: 'Email subject (optional if pending draft exists)' },
      { name: 'body', type: 'string', required: false, description: 'Email body (optional if pending draft exists)' },
      { name: 'template_id', type: 'string', required: false, description: 'Optional template ID' },
      { name: 'attach_resume', type: 'boolean', required: false, description: 'Whether to attach your resume' },
      { name: 'gmail_thread_id', type: 'string', required: false, description: 'Thread ID to reply in existing conversation' },
    ],
    example: '"Send the email to Sarah" or "Approve Mike\'s draft"',
  },
  {
    name: 'get_outreach_inbox',
    description: 'Get your outreach inbox - pending drafts needing review and contacts who replied.',
    category: 'outreach',
    example: '"Show my pending drafts" or "Who replied to my emails?"',
  },
  {
    name: 'get_contact_conversation',
    description: 'Get full email conversation history with a contact, grouped by thread. Returns thread IDs for replying.',
    category: 'outreach',
    parameters: [
      { name: 'contact_id', type: 'string', required: true, description: 'UUID of the contact' },
    ],
  },

  // =========================================================================
  // SEQUENCE TOOLS (4)
  // =========================================================================
  {
    name: 'get_sequence',
    description: 'Get an outreach sequence by ID or by company. Provide either sequence_id or company_id.',
    category: 'sequences',
    parameters: [
      { name: 'sequence_id', type: 'string', required: false, description: 'UUID of the sequence (use this OR company_id)' },
      { name: 'company_id', type: 'string', required: false, description: 'UUID of the company (use this OR sequence_id)' },
    ],
  },
  {
    name: 'create_sequence',
    description: 'Create an outreach sequence for a company with defined email steps and timing.',
    category: 'sequences',
    parameters: [
      { name: 'company_id', type: 'string', required: true, description: 'UUID of the company' },
      { name: 'name', type: 'string', required: true, description: 'Sequence name (e.g., "Engineering Outreach")' },
      { name: 'steps', type: 'array', required: true, description: 'List of step configs with step_number, delay_days, description' },
      { name: 'status', type: 'string', required: false, description: 'draft, active, or paused (default: draft)' },
    ],
    example: '"Create a 3-step sequence for Stripe outreach"',
  },
  {
    name: 'get_enrolled_contacts',
    description: 'Get all contacts enrolled in a sequence with their enrollment status and current step',
    category: 'sequences',
    parameters: [
      { name: 'sequence_id', type: 'string', required: true, description: 'UUID of the sequence' },
    ],
    example: '"Who is enrolled in my Stripe sequence?"',
  },
  {
    name: 'update_enrollment',
    description: 'Enroll, unenroll, pause, or resume a contact in a sequence. Use action parameter to specify operation.',
    category: 'sequences',
    parameters: [
      { name: 'contact_id', type: 'string', required: true, description: 'UUID of the contact' },
      { name: 'action', type: 'string', required: true, description: 'One of: enroll, unenroll, pause, resume' },
      { name: 'sequence_id', type: 'string', required: false, description: 'UUID of the sequence (required for enroll action)' },
    ],
    example: '"Add Sarah to the Stripe sequence" or "Pause Mike\'s outreach"',
  },

  // =========================================================================
  // PROFILE / USER TOOLS (3)
  // =========================================================================
  {
    name: 'get_user_profile',
    description: 'Get your structured profile (~500 tokens). Used frequently for job matching, outreach personalization, and company fit evaluation. Does NOT include resume text.',
    category: 'profile',
    example: '"What\'s my Melting profile?" or "Show my preferences"',
  },
  {
    name: 'get_resume_text',
    description: 'Get your raw resume text (2-5K tokens). Used during profile building/onboarding to extract skills and work history. Only needed when specifically working with resume content.',
    category: 'profile',
    example: '"Read my resume" (used internally during profile building)',
  },
  {
    name: 'update_user_profile',
    description: 'Update your profile fields (background, skills, preferences, pitch, differentiators, etc.). Supports partial updates - only fields you provide will be changed.',
    category: 'profile',
    parameters: [
      { name: 'updates', type: 'object', required: true, description: 'Dict of profile fields to update' },
    ],
    example: '"Update my target salary to $180k" or "Add Python to my skills"',
  },
];

// Workflow prompts (natural language requests)
export interface McpWorkflow {
  prompt: string;
  name: string;
  description: string;
  details: string;
  status: 'available' | 'coming_soon';
}

export const MCP_WORKFLOWS: McpWorkflow[] = [
  {
    prompt: 'Help me build my Melting profile',
    name: 'Profile Builder',
    description: 'Have your AI interview you to build your complete profile',
    details: 'Your AI reads your resume, then interviews you about your background, goals, preferences, and pitch. It saves each section to your Melting profile as you go.',
    status: 'available',
  },
  {
    prompt: 'Research [company] for me',
    name: 'Company Research',
    description: 'Deep dive into a target company',
    details: 'Researches the company\'s culture, tech stack, funding, recent news, and generates a comprehensive report saved to your Melting dashboard.',
    status: 'available',
  },
  {
    prompt: 'Find engineering jobs at [company]',
    name: 'Job Discovery',
    description: 'Find and save open positions at target companies',
    details: 'Discovers jobs from company career pages, lets you filter by department or role, and saves interesting ones to your pipeline for tracking.',
    status: 'available',
  },
  {
    prompt: 'Help me reach out to [contact] at [company]',
    name: 'Outreach & Sequences',
    description: 'Draft, send, and manage your email outreach',
    details: 'Draft personalized emails, set up multi-step sequences, review your inbox for replies, and send via Gmail. You always approve before anything sends.',
    status: 'available',
  },
  {
    prompt: 'What should I focus on today?',
    name: 'Daily Review',
    description: 'Review your pipeline and get prioritized action items',
    details: 'Analyzes your tracked jobs, pending outreach, and new signals to create a prioritized task list for the day.',
    status: 'coming_soon',
  },
  {
    prompt: 'Help me prep for my interview at [company]',
    name: 'Interview Prep',
    description: 'Prepare for an upcoming interview',
    details: 'Researches the company, role, and interviewers to create a comprehensive prep guide with talking points and questions to ask.',
    status: 'coming_soon',
  },
  {
    prompt: 'Find companies that match my preferences',
    name: 'Target Discovery',
    description: 'Discover new companies matching your criteria',
    details: 'Searches for companies that match your target roles, company size preferences, and industry interests.',
    status: 'coming_soon',
  },
];

// Tool categories for grouping
export const TOOL_CATEGORIES = {
  companies: {
    name: 'Companies',
    description: 'Search, track, and manage target companies',
    icon: 'Building2',
  },
  jobs: {
    name: 'Jobs',
    description: 'Find, track, and manage job opportunities',
    icon: 'Briefcase',
  },
  contacts: {
    name: 'Contacts',
    description: 'Find, track, and manage contacts at target companies',
    icon: 'Users',
  },
  outreach: {
    name: 'Outreach',
    description: 'Draft emails, manage templates, and send messages',
    icon: 'Mail',
  },
  sequences: {
    name: 'Sequences',
    description: 'Create and manage multi-step outreach sequences',
    icon: 'ListOrdered',
  },
  profile: {
    name: 'Profile & Stats',
    description: 'View your profile, pipeline stats, and activity',
    icon: 'User',
  },
} as const;

// FAQ items
export interface FaqItem {
  question: string;
  answer: string;
}

export const FAQ_ITEMS: FaqItem[] = [
  {
    question: 'What is MCP?',
    answer: 'MCP (Model Context Protocol) is an open standard that allows AI assistants to securely connect to external tools and data sources. When you connect Melting via MCP, AI assistants like Claude, ChatGPT, or Gemini can directly access your job search data, track applications, draft emails, and more.',
  },
  {
    question: 'Is my data secure?',
    answer: 'Yes. Melting uses OAuth 2.1 for authentication - the same secure protocol used by Google, GitHub, and other major platforms. Your credentials stay in your browser, and you can revoke access at any time from Settings. All communication happens over HTTPS.',
  },
  {
    question: 'Which AI assistants are supported?',
    answer: 'Melting works with Claude (Desktop, Web, and Claude Code), ChatGPT (Developer Mode), and Gemini (Google AI Pro). All three platforms require a Pro subscription (~$20/month each).',
  },
  {
    question: 'Do I need a paid subscription?',
    answer: 'Yes. All supported platforms require a paid subscription: Claude Pro (~$20/month), ChatGPT Pro/Plus (~$20/month), or Google AI Pro (~$20/month) for Gemini.',
  },
  {
    question: 'What can AI assistants do with Melting?',
    answer: 'They can: search and research companies, find matching jobs, track applications in your pipeline, find contacts at companies, draft personalized outreach emails, manage email sequences, analyze your profile, and create action plans. Think of it as having an AI job search assistant.',
  },
  {
    question: 'Will AI assistants send emails automatically?',
    answer: 'No. AI assistants can draft emails, but all emails require your explicit approval before sending. You can review, edit, and approve drafts in the Melting web app or ask your AI assistant to show you pending drafts.',
  },
  {
    question: 'How do I disconnect an AI assistant?',
    answer: 'Go to Settings > Connectors in Melting and click "Disconnect" next to the authorized application. This immediately revokes access - the AI assistant will need to re-authorize if you want to connect again.',
  },
  {
    question: 'What if the AI makes a mistake?',
    answer: 'Operations that modify data (like tracking a job or enrolling in a sequence) can be undone in the Melting web app. For emails, nothing sends without your explicit approval. Always review AI suggestions before taking action.',
  },
  {
    question: 'How do I set up my profile with AI?',
    answer: 'Upload your resume in Settings > Profile, then ask your AI assistant: "Help me build my Melting profile." The AI will interview you about your background, goals, and preferences, extracting information from your resume and saving everything to your profile as you go.',
  },
];

// Example conversations for documentation
export interface ConversationExample {
  title: string;
  description: string;
  messages: { role: 'user' | 'assistant'; content: string }[];
}

export const CONVERSATION_EXAMPLES: ConversationExample[] = [
  {
    title: 'Morning Review',
    description: 'Start your day with a prioritized task list',
    messages: [
      { role: 'user', content: 'What should I focus on today?' },
      { role: 'assistant', content: 'Looking at your pipeline and recent activity...\n\n**Priority Actions:**\n1. **Follow up with Stripe** - Sarah Chen hasn\'t replied in 5 days\n2. **Review Linear job** - Application deadline is tomorrow\n3. **New signal: Notion** - They just posted 3 senior eng roles\n\n**Pending Drafts (2)**\n- Mike at Vercel (Step 2 follow-up)\n- Alex at Supabase (Initial outreach)\n\nWant me to help with any of these?' },
    ],
  },
  {
    title: 'Company Research',
    description: 'Deep dive into a target company',
    messages: [
      { role: 'user', content: 'Tell me about Anthropic - their culture, tech stack, and any recent news' },
      { role: 'assistant', content: 'Here\'s what I found about **Anthropic**:\n\n**Overview**\n- AI safety company, founded 2021 by ex-OpenAI researchers\n- ~500 employees, SF-based with remote options\n- Last raised $4B Series C (March 2024)\n\n**Culture**\n- Research-driven, emphasis on AI safety\n- Collaborative, low-ego environment\n- Strong focus on technical excellence\n\n**Tech Stack**\n- Python, JAX, distributed computing\n- Large-scale ML infrastructure\n- Custom training frameworks\n\n**Recent News**\n- Launched Claude 3.5 Sonnet (Oct 2024)\n- Partnership with Amazon Web Services\n- Opened new office in London\n\nShall I track this company and find relevant contacts?' },
    ],
  },
  {
    title: 'Draft Outreach',
    description: 'Create personalized cold outreach',
    messages: [
      { role: 'user', content: 'Draft an email to Sarah Chen at Stripe about the Senior SRE role' },
      { role: 'assistant', content: 'I\'ve drafted an email for Sarah:\n\n---\n**To:** Sarah Chen\n**Subject:** Quick question about Stripe\'s SRE team\n\nHi Sarah,\n\nI came across your talk on Stripe\'s incident response improvements at SREcon - the approach to reducing MTTR through better runbooks was fascinating.\n\nI\'m an SRE with 6 years of experience, most recently at Datadog where I led our on-call transformation. I noticed Stripe is hiring for a Senior SRE, and I\'d love to learn more about the team\'s current challenges.\n\nWould you have 15 minutes for a quick call this week?\n\nBest,\n[Your name]\n\n---\n\nThis is saved as a draft. Want me to adjust the tone, add more details, or shall I show you how to review and send it?' },
    ],
  },
];
