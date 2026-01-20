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
  // COMPANY TOOLS (8)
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
    name: 'track_company',
    description: 'Add a company to your tracked list',
    category: 'companies',
    parameters: [
      { name: 'company_id', type: 'string', required: true, description: 'UUID of the company to track' },
      { name: 'interest_level', type: 'string', required: false, description: 'One of: interested, priority, paused, not_interested' },
      { name: 'notes', type: 'string', required: false, description: 'Optional notes about this company' },
    ],
  },
  {
    name: 'update_company_tracking',
    description: 'Update tracking info for a company (interest level or notes)',
    category: 'companies',
    parameters: [
      { name: 'company_id', type: 'string', required: true, description: 'UUID of the tracked company' },
      { name: 'interest_level', type: 'string', required: false, description: 'New interest level' },
      { name: 'notes', type: 'string', required: false, description: 'New notes (replaces existing)' },
    ],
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
    name: 'untrack_company',
    description: 'Remove a company from your tracked list',
    category: 'companies',
    parameters: [
      { name: 'company_id', type: 'string', required: true, description: 'UUID of the company to untrack' },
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
    name: 'track_job',
    description: 'Add a job to your tracked pipeline. Jobs start with status "saved".',
    category: 'jobs',
    parameters: [
      { name: 'job_id', type: 'string', required: true, description: 'UUID of the job to track' },
      { name: 'notes', type: 'string', required: false, description: 'Optional notes about this job' },
    ],
  },
  {
    name: 'update_job_status',
    description: 'Update the status of a tracked job through the pipeline',
    category: 'jobs',
    parameters: [
      { name: 'job_id', type: 'string', required: true, description: 'UUID of the tracked job' },
      { name: 'status', type: 'string', required: true, description: 'New status: saved, applied, interviewing, offer, rejected, withdrawn' },
    ],
    example: '"Move my Stripe job to interviewing"',
  },
  {
    name: 'untrack_job',
    description: 'Remove a job from your tracked pipeline',
    category: 'jobs',
    parameters: [
      { name: 'job_id', type: 'string', required: true, description: 'UUID of the job to untrack' },
    ],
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

  // =========================================================================
  // CONTACT TOOLS (9)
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
    name: 'track_contact',
    description: 'Add a contact to your tracked list. Contacts start with temperature "cold".',
    category: 'contacts',
    parameters: [
      { name: 'contact_id', type: 'string', required: true, description: 'UUID of the contact to track' },
      { name: 'notes', type: 'string', required: false, description: 'Optional notes about this contact' },
    ],
  },
  {
    name: 'update_contact_tracking',
    description: 'Update tracking info for a contact (notes, tags, starred status, etc.)',
    category: 'contacts',
    parameters: [
      { name: 'contact_id', type: 'string', required: true, description: 'UUID of the tracked contact' },
      { name: 'notes', type: 'string', required: false, description: 'New notes (replaces existing)' },
      { name: 'tags', type: 'string[]', required: false, description: 'New tags list' },
      { name: 'is_starred', type: 'boolean', required: false, description: 'Whether to star this contact' },
      { name: 'how_we_met', type: 'string', required: false, description: 'How you met this person' },
      { name: 'can_refer_me', type: 'boolean', required: false, description: 'Whether they can refer you' },
    ],
  },
  {
    name: 'update_contact_temperature',
    description: 'Update the relationship temperature for a contact (cold, warm, hot)',
    category: 'contacts',
    parameters: [
      { name: 'contact_id', type: 'string', required: true, description: 'UUID of the tracked contact' },
      { name: 'temperature', type: 'string', required: true, description: 'New temperature: cold, warm, or hot' },
    ],
    example: '"Mark Sarah as a warm contact"',
  },
  {
    name: 'untrack_contact',
    description: 'Remove a contact from your tracked list',
    category: 'contacts',
    parameters: [
      { name: 'contact_id', type: 'string', required: true, description: 'UUID of the contact to untrack' },
    ],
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
  // OUTREACH TOOLS (9)
  // =========================================================================
  {
    name: 'get_templates',
    description: 'List your email templates. Templates contain {{variable}} placeholders.',
    category: 'outreach',
    parameters: [
      { name: 'channel', type: 'string', required: false, description: 'Filter by channel: email, linkedin, sms' },
      { name: 'category', type: 'string', required: false, description: 'Filter by category: initial, follow_up, final, custom' },
      { name: 'search', type: 'string', required: false, description: 'Search by template name' },
      { name: 'limit', type: 'number', required: false, description: 'Max number to return (default 50)' },
    ],
  },
  {
    name: 'get_template',
    description: 'Get a specific template by ID with full details',
    category: 'outreach',
    parameters: [
      { name: 'template_id', type: 'string', required: true, description: 'UUID of the template' },
    ],
  },
  {
    name: 'render_template',
    description: 'Render a template with real contact/company/job data. Substitutes {{variable}} placeholders.',
    category: 'outreach',
    parameters: [
      { name: 'template_id', type: 'string', required: true, description: 'UUID of the template to render' },
      { name: 'contact_id', type: 'string', required: false, description: 'Contact UUID for {{contact.*}} variables' },
      { name: 'company_id', type: 'string', required: false, description: 'Company UUID for {{company.*}} variables' },
      { name: 'job_id', type: 'string', required: false, description: 'Job UUID for {{job.*}} variables' },
    ],
  },
  {
    name: 'draft_email',
    description: 'Create a draft email for a contact. Does NOT enroll in any sequence - for one-off emails.',
    category: 'outreach',
    parameters: [
      { name: 'contact_id', type: 'string', required: true, description: 'UUID of the contact to email' },
      { name: 'subject', type: 'string', required: true, description: 'Email subject' },
      { name: 'body', type: 'string', required: true, description: 'Email body' },
      { name: 'template_id', type: 'string', required: false, description: 'Optional template ID used' },
    ],
    example: '"Draft an intro email to Sarah at Stripe"',
  },
  {
    name: 'send_email',
    description: 'Send an email to a contact immediately. For one-off emails, not sequences.',
    category: 'outreach',
    parameters: [
      { name: 'contact_id', type: 'string', required: true, description: 'UUID of the contact to email' },
      { name: 'subject', type: 'string', required: true, description: 'Email subject' },
      { name: 'body', type: 'string', required: true, description: 'Email body' },
      { name: 'template_id', type: 'string', required: false, description: 'Optional template ID' },
      { name: 'attach_resume', type: 'boolean', required: false, description: 'Whether to attach your resume' },
      { name: 'gmail_thread_id', type: 'string', required: false, description: 'Thread ID to reply to existing conversation' },
    ],
  },
  {
    name: 'approve_draft',
    description: 'Approve and send a pending sequence draft. Can optionally edit before sending.',
    category: 'outreach',
    parameters: [
      { name: 'contact_id', type: 'string', required: true, description: 'UUID of the contact with pending draft' },
      { name: 'edited_subject', type: 'string', required: false, description: 'Optional new subject' },
      { name: 'edited_body', type: 'string', required: false, description: 'Optional new body' },
      { name: 'attach_resume', type: 'boolean', required: false, description: 'Whether to attach your resume' },
    ],
    example: '"Approve Mike\'s draft" or "Send the pending email to Sarah"',
  },
  {
    name: 'get_contact_conversation',
    description: 'Get the email conversation history with a contact (sent and received messages)',
    category: 'outreach',
    parameters: [
      { name: 'contact_id', type: 'string', required: true, description: 'UUID of the contact' },
    ],
  },
  {
    name: 'get_pending_drafts',
    description: 'Get all email drafts awaiting your approval from sequence enrollments',
    category: 'outreach',
    example: '"Show my pending drafts" or "What emails need review?"',
  },
  {
    name: 'get_contact_threads',
    description: 'Get Gmail threads for a contact. Shows existing conversations you can reply to.',
    category: 'outreach',
    parameters: [
      { name: 'contact_id', type: 'string', required: true, description: 'UUID of the contact' },
    ],
  },

  // =========================================================================
  // SEQUENCE TOOLS (8)
  // =========================================================================
  {
    name: 'get_sequence',
    description: 'Get the outreach sequence for a company. Sequences are company-scoped (one per company).',
    category: 'sequences',
    parameters: [
      { name: 'company_id', type: 'string', required: true, description: 'UUID of the company' },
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
    name: 'get_sequence_by_id',
    description: 'Get a sequence by its ID',
    category: 'sequences',
    parameters: [
      { name: 'sequence_id', type: 'string', required: true, description: 'UUID of the sequence' },
    ],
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
    name: 'enroll_contact',
    description: 'Enroll a contact in an outreach sequence. Auto-generates first draft from step 1 template.',
    category: 'sequences',
    parameters: [
      { name: 'contact_id', type: 'string', required: true, description: 'UUID of the contact to enroll' },
      { name: 'sequence_id', type: 'string', required: true, description: 'UUID of the sequence' },
    ],
    example: '"Add Sarah to the Stripe outreach sequence"',
  },
  {
    name: 'unenroll_contact',
    description: 'Remove a contact from their sequence. Deletes any pending draft.',
    category: 'sequences',
    parameters: [
      { name: 'contact_id', type: 'string', required: true, description: 'UUID of the contact to unenroll' },
    ],
  },
  {
    name: 'pause_enrollment',
    description: 'Pause a contact\'s sequence enrollment. No further steps will process until resumed.',
    category: 'sequences',
    parameters: [
      { name: 'contact_id', type: 'string', required: true, description: 'UUID of the contact to pause' },
    ],
  },
  {
    name: 'resume_enrollment',
    description: 'Resume a paused contact\'s sequence enrollment',
    category: 'sequences',
    parameters: [
      { name: 'contact_id', type: 'string', required: true, description: 'UUID of the contact to resume' },
    ],
  },

  // =========================================================================
  // PROFILE / USER TOOLS (5)
  // =========================================================================
  {
    name: 'get_user_profile',
    description: 'Get your user profile including name, preferences, Gmail email, and resume info',
    category: 'profile',
    example: '"What\'s my profile?" or "Show my settings"',
  },
  {
    name: 'get_profile_status',
    description: 'Check your profile completeness. Shows which fields are complete and which are missing.',
    category: 'profile',
  },
  {
    name: 'get_job_pipeline_stats',
    description: 'Get your job pipeline statistics - counts of jobs by status',
    category: 'profile',
    example: '"How many jobs am I tracking?" or "Pipeline summary"',
  },
  {
    name: 'get_recent_job_activities',
    description: 'Get recent activity across all your tracked jobs (status changes, interviews, offers)',
    category: 'profile',
    parameters: [
      { name: 'limit', type: 'number', required: false, description: 'Max activities to return (default 20)' },
    ],
  },
  {
    name: 'get_recent_contact_activities',
    description: 'Get recent activity across all your tracked contacts (emails sent, responses, sequence events)',
    category: 'profile',
    parameters: [
      { name: 'limit', type: 'number', required: false, description: 'Max activities to return (default 20)' },
    ],
    example: '"Show recent outreach activity"',
  },
];

// Workflow commands (slash prompts)
export interface McpWorkflow {
  command: string;
  name: string;
  description: string;
  details: string;
  example?: string;
}

export const MCP_WORKFLOWS: McpWorkflow[] = [
  {
    command: '/review',
    name: 'Daily Review',
    description: 'Review your pipeline and get prioritized action items',
    details: 'Analyzes your tracked jobs, pending outreach, and new signals to create a prioritized task list for the day.',
    example: '"What should I focus on today?"',
  },
  {
    command: '/prep',
    name: 'Interview Prep',
    description: 'Prepare for an upcoming interview',
    details: 'Researches the company, role, and interviewers to create a comprehensive prep guide with talking points and questions to ask.',
    example: '"/prep for my Stripe interview tomorrow"',
  },
  {
    command: '/plan',
    name: 'Weekly Plan',
    description: 'Create a weekly job search plan',
    details: 'Reviews your goals, current pipeline, and available time to create a structured weekly plan with daily targets.',
    example: '"/plan my job search this week"',
  },
  {
    command: '/hot',
    name: 'Hot Leads',
    description: 'Find companies with recent hiring signals',
    details: 'Identifies companies in your tracked list (or suggests new ones) that have strong hiring signals like new job posts, funding, or growth news.',
    example: '"/hot show me who is actively hiring"',
  },
  {
    command: '/outreach',
    name: 'Outreach Review',
    description: 'Review and approve pending email drafts',
    details: 'Shows all pending email drafts with AI-suggested improvements and lets you approve, edit, or skip each one.',
    example: '"/outreach review my pending emails"',
  },
  {
    command: '/profile',
    name: 'Profile Builder',
    description: 'Extract and update your profile from your resume',
    details: 'Analyzes your resume to extract skills, experience, and achievements, then updates your Melting profile.',
    example: '"/profile update from my resume"',
  },
  {
    command: '/targets',
    name: 'Target Discovery',
    description: 'Discover new companies matching your preferences',
    details: 'Searches for companies that match your target roles, company size preferences, and industry interests.',
    example: '"/targets find AI companies in healthcare"',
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
