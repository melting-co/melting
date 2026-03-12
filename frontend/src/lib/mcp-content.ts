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
  category: 'companies' | 'jobs' | 'contacts' | 'outreach' | 'sequences' | 'profile' | 'signals' | 'application' | 'cover_letter' | 'resume';
  parameters?: { name: string; type: string; required: boolean; description: string; validValues?: string[] }[];
  example?: string;
  returns?: string; // Brief description of what the tool returns
  adminOnly?: boolean; // Tool requires admin privileges
}

export const MCP_TOOLS: McpTool[] = [
  // =========================================================================
  // COMPANY TOOLS (11)
  // =========================================================================
  {
    name: 'search_companies',
    description: 'Search for companies by name. Always searches local DB first; only use Apollo when company not found.',
    category: 'companies',
    parameters: [
      { name: 'query', type: 'string', required: true, description: 'Company name or keywords' },
      { name: 'include_apollo', type: 'boolean', required: false, description: 'Search Apollo API - uses credits, only if local search finds nothing' },
    ],
    example: '"Find AI startups" or "Search for Stripe"',
    returns: 'List of matching companies with ID, name, domain, and industry',
  },
  {
    name: 'get_company',
    description: 'Get detailed information about a company including enrichment data (funding, tech stack, etc.)',
    category: 'companies',
    parameters: [
      { name: 'company_id', type: 'string', required: true, description: 'UUID of the company' },
    ],
    returns: 'Full company details including name, domain, description, industry, employee count, funding, tech stack, and social links',
  },
  {
    name: 'create_company',
    description: 'Create a company by domain. Returns existing record if already exists. New companies are auto-enriched via Apollo.',
    category: 'companies',
    parameters: [
      { name: 'domain', type: 'string', required: true, description: 'Company domain (e.g., "stripe.com")' },
    ],
    example: '"Add linear.app to the database"',
    returns: 'Company summary with ID, name, and domain',
  },
  {
    name: 'update_company',
    description: 'Track, update, or untrack a company. Use action parameter to specify operation.',
    category: 'companies',
    parameters: [
      { name: 'company_id', type: 'string', required: true, description: 'UUID of the company' },
      { name: 'action', type: 'string', required: true, description: 'Operation to perform', validValues: ['track', 'update', 'untrack'] },
      { name: 'interest_level', type: 'string', required: false, description: 'Interest level for track/update', validValues: ['interested', 'priority', 'paused', 'not_interested'] },
      { name: 'notes', type: 'string', required: false, description: 'Notes about this company' },
    ],
    example: '"Track Stripe as a priority company" or "Untrack Linear"',
    returns: 'Updated tracking status with company details and interest level',
  },
  {
    name: 'get_tracked_companies',
    description: 'List your tracked companies with tracking info and company details.',
    category: 'companies',
    parameters: [
      { name: 'interest_level', type: 'string', required: false, description: 'Filter by interest level', validValues: ['interested', 'priority', 'paused', 'not_interested'] },
      { name: 'limit', type: 'number', required: false, description: 'Max companies to return (1-500, default 100)' },
    ],
    example: '"Show my priority companies" or "List all tracked companies"',
    returns: 'List of tracked companies with tracking status, job counts, and contact counts',
  },
  {
    name: 'get_pursuit_status',
    description: 'Get your full pursuit status at a company. Aggregates data from tracked jobs and contacts.',
    category: 'companies',
    parameters: [
      { name: 'company_id', type: 'string', required: true, description: 'UUID of the tracked company' },
    ],
    example: '"What\'s my status at Stripe?"',
    returns: 'Pursuit summary with job counts by status and contact counts by temperature',
  },
  {
    name: 'get_company_report',
    description: 'Get an existing research report for a company. Check this BEFORE generating a new report.',
    category: 'companies',
    parameters: [
      { name: 'company_id', type: 'string', required: true, description: 'UUID of the company' },
    ],
    example: '"Show me the research report for Stripe"',
    returns: 'Research report if exists (with company name, generation date, and full report), or hint to generate one',
  },
  {
    name: 'get_company_report_prompt',
    description: 'Get the prompt template for generating a NEW company research report. Only use if no report exists.',
    category: 'companies',
    parameters: [
      { name: 'company_id', type: 'string', required: false, description: 'UUID of an existing company (preferred)' },
      { name: 'domain', type: 'string', required: false, description: 'Company domain to look up or create' },
    ],
    returns: 'Prompt template with company context for LLM to execute',
  },
  {
    name: 'save_company_report',
    description: 'Save a generated research report for a company.',
    category: 'companies',
    parameters: [
      { name: 'company_id', type: 'string', required: true, description: 'UUID of the company' },
      { name: 'report', type: 'object', required: true, description: 'The generated report matching the expected schema' },
    ],
    returns: 'Confirmation with company ID',
  },
  {
    name: 'get_company_news',
    description: 'Get saved news articles for a company. Use to check existing articles before generating new TLDRs.',
    category: 'companies',
    parameters: [
      { name: 'company_id', type: 'string', required: true, description: 'UUID of the company' },
      { name: 'limit', type: 'number', required: false, description: 'Max articles to return (1-50, default 10)' },
    ],
    example: '"Show me the news for Stripe"',
    returns: 'List of news articles with URL, headline, TLDR, and published date',
  },
  {
    name: 'save_news_tldr',
    description: 'Save a news article TLDR for a company. Use after reading and summarizing articles from a blog or news page.',
    category: 'companies',
    parameters: [
      { name: 'company_id', type: 'string', required: true, description: 'UUID of the company' },
      { name: 'article_url', type: 'string', required: true, description: 'URL of the article' },
      { name: 'headline', type: 'string', required: true, description: 'Article headline/title' },
      { name: 'tldr', type: 'string', required: true, description: '2-3 sentence summary of the article' },
      { name: 'published_date', type: 'string', required: false, description: 'Publication date in ISO format (YYYY-MM-DD)' },
    ],
    example: '"Save this article summary for Stripe"',
    returns: 'Confirmation with article ID',
  },

  // =========================================================================
  // JOB TOOLS (8)
  // =========================================================================
  {
    name: 'get_tracked_jobs',
    description: 'List your tracked jobs with optional filtering by company or status.',
    category: 'jobs',
    parameters: [
      { name: 'company_id', type: 'string', required: false, description: 'Filter by company UUID' },
      { name: 'status', type: 'string', required: false, description: 'Filter by application status', validValues: ['saved', 'applied', 'interviewing', 'offer', 'rejected', 'withdrawn'] },
      { name: 'limit', type: 'number', required: false, description: 'Max jobs to return (1-500, default 50)' },
    ],
    example: '"Show my jobs in interviewing stage" or "What jobs am I tracking at Stripe?"',
    returns: 'List of tracked jobs with job_id, title, company, status, and tracking dates',
  },
  {
    name: 'get_job',
    description: 'Get detailed information about a tracked job including status, company info, and activity timeline.',
    category: 'jobs',
    parameters: [
      { name: 'job_id', type: 'string', required: true, description: 'UUID of the job' },
    ],
    returns: 'Full job details including title, company, status, location, salary, requirements, and activity history',
  },
  {
    name: 'update_job',
    description: 'Track, update, or untrack a job. Use the action parameter to specify the operation.',
    category: 'jobs',
    parameters: [
      { name: 'job_id', type: 'string', required: true, description: 'UUID of the job' },
      { name: 'action', type: 'string', required: true, description: 'Operation to perform', validValues: ['track', 'update', 'untrack'] },
      { name: 'status', type: 'string', required: false, description: 'New status (for update action)', validValues: ['saved', 'applied', 'interviewing', 'offer', 'rejected', 'withdrawn'] },
      { name: 'notes', type: 'string', required: false, description: 'Notes about this job' },
    ],
    example: '"Track this job" or "Move my Stripe job to interviewing"',
    returns: 'Updated tracking status with job details and status change confirmation',
  },
  {
    name: 'get_company_jobs',
    description: 'Get all discovered jobs at a company. Check last_discovered_at to know if refresh is needed.',
    category: 'jobs',
    parameters: [
      { name: 'company_id', type: 'string', required: true, description: 'UUID of the company' },
      { name: 'department', type: 'string', required: false, description: 'Filter by department name' },
      { name: 'active_only', type: 'boolean', required: false, description: 'Only return active listings (default true)' },
      { name: 'limit', type: 'number', required: false, description: 'Max jobs to return (1-500, default 100)' },
    ],
    example: '"What engineering jobs does Linear have?"',
    returns: 'List of jobs with count and last_discovered_at timestamp',
  },
  {
    name: 'discover_jobs',
    description: 'Trigger job discovery for a company. Only call if get_company_jobs returned no jobs or stale data.',
    category: 'jobs',
    parameters: [
      { name: 'company_id', type: 'string', required: true, description: 'UUID of the company to discover jobs for' },
    ],
    example: '"Find jobs at Notion"',
    returns: 'Discovery status with job_id for tracking progress',
  },
  {
    name: 'fetch_job_posting',
    description: 'Fetch a job posting URL and return content for extraction. Follow with update_job_details to save.',
    category: 'jobs',
    parameters: [
      { name: 'url', type: 'string', required: true, description: 'Full URL of the job posting' },
    ],
    example: '"Fetch the job details from this Greenhouse link"',
    returns: 'Raw job posting content with content_type and source (e.g., greenhouse, lever, custom)',
  },
  {
    name: 'update_job_details',
    description: 'Save extracted job details (salary, requirements, skills, etc.) after fetching a job posting.',
    category: 'jobs',
    parameters: [
      { name: 'job_id', type: 'string', required: true, description: 'UUID of the job to update' },
      { name: 'description', type: 'string', required: true, description: 'Full job description text' },
      { name: 'requirements', type: 'string[]', required: false, description: 'List of requirements' },
      { name: 'salary_min', type: 'number', required: false, description: 'Minimum salary (e.g., 150000)' },
      { name: 'salary_max', type: 'number', required: false, description: 'Maximum salary (e.g., 200000)' },
      { name: 'skills', type: 'string[]', required: false, description: 'Technical or soft skills required' },
      { name: 'remote_policy', type: 'string', required: false, description: 'Work location policy', validValues: ['Remote', 'Hybrid', 'On-site'] },
    ],
    example: '"Save the job details I just extracted"',
    returns: 'Confirmation with list of fields that were saved',
  },
  {
    name: 'save_extracted_jobs',
    description: 'Save jobs manually extracted from a careers page. Use when discover_jobs fails but you can find jobs via web search.',
    category: 'jobs',
    parameters: [
      { name: 'company_id', type: 'string', required: true, description: 'UUID of the company' },
      { name: 'jobs', type: 'array', required: true, description: 'List of job objects with title (required), application_url (required), and optional: location, department, seniority, employment_type, remote_policy, salary_min, salary_max' },
      { name: 'career_page_url', type: 'string', required: false, description: 'URL of the careers page where jobs were found' },
    ],
    example: '"I found 3 jobs on their careers page, save them"',
    returns: 'Confirmation with jobs_saved count and company details',
  },

  // =========================================================================
  // CONTACT TOOLS (6)
  // =========================================================================
  {
    name: 'get_tracked_contacts',
    description: 'List your tracked contacts with optional filtering.',
    category: 'contacts',
    parameters: [
      { name: 'company_id', type: 'string', required: false, description: 'Filter by company UUID' },
      { name: 'temperature', type: 'string', required: false, description: 'Filter by relationship temperature', validValues: ['cold', 'warm', 'hot'] },
      { name: 'is_enrolled', type: 'boolean', required: false, description: 'Filter by sequence enrollment status' },
      { name: 'is_starred', type: 'boolean', required: false, description: 'Filter by starred status' },
      { name: 'limit', type: 'number', required: false, description: 'Max contacts to return (1-500, default 50)' },
    ],
    example: '"Show my warm contacts at Stripe" or "Who\'s enrolled in sequences?"',
    returns: 'List of contacts with name, title, company, temperature, and enrollment status',
  },
  {
    name: 'get_contact',
    description: 'Get detailed information about a tracked contact including company info, tracking status, and relationship data.',
    category: 'contacts',
    parameters: [
      { name: 'contact_id', type: 'string', required: true, description: 'UUID of the contact' },
    ],
    returns: 'Full contact details including name, title, email, company, temperature, tags, and notes',
  },
  {
    name: 'update_contact',
    description: 'Track, update, or untrack a contact. Use action parameter to specify operation.',
    category: 'contacts',
    parameters: [
      { name: 'contact_id', type: 'string', required: true, description: 'UUID of the contact' },
      { name: 'action', type: 'string', required: true, description: 'Operation to perform', validValues: ['track', 'update', 'untrack'] },
      { name: 'temperature', type: 'string', required: false, description: 'Relationship temperature', validValues: ['cold', 'warm', 'hot'] },
      { name: 'notes', type: 'string', required: false, description: 'Notes about this contact' },
      { name: 'tags', type: 'string[]', required: false, description: 'Tags list' },
      { name: 'is_starred', type: 'boolean', required: false, description: 'Whether to star this contact' },
      { name: 'how_we_met', type: 'string', required: false, description: 'How you met this person' },
      { name: 'can_refer_me', type: 'boolean', required: false, description: 'Whether they can refer you' },
    ],
    example: '"Track Sarah at Stripe" or "Mark Sarah as a warm contact"',
    returns: 'Updated tracking status with contact details',
  },
  {
    name: 'enrich_contact',
    description: 'Enrich a contact with Apollo data (email, phone, LinkedIn, employment history). Uses Apollo credits.',
    category: 'contacts',
    parameters: [
      { name: 'contact_id', type: 'string', required: true, description: 'UUID of the contact to enrich' },
    ],
    returns: 'Full contact details with enriched data (email, phone, LinkedIn, work history)',
  },
  {
    name: 'get_company_contacts',
    description: 'Get all discovered contacts at a company. Check count to know if discovery is needed.',
    category: 'contacts',
    parameters: [
      { name: 'company_id', type: 'string', required: true, description: 'UUID of the company' },
      { name: 'title_filter', type: 'string', required: false, description: 'Filter by job title keyword' },
      { name: 'limit', type: 'number', required: false, description: 'Max contacts to return (1-500, default 100)' },
    ],
    example: '"Find engineering managers at Notion"',
    returns: 'List of contacts with count',
  },
  {
    name: 'discover_contacts',
    description: 'Trigger contact discovery via Apollo. Only call if get_company_contacts returned no contacts.',
    category: 'contacts',
    parameters: [
      { name: 'company_id', type: 'string', required: true, description: 'UUID of the company to discover contacts for' },
      { name: 'title_keywords', type: 'string[]', required: false, description: 'Title keywords to filter by department/role (e.g., ["engineering", "cto"])' },
    ],
    example: '"Find engineering leaders at Stripe"',
    returns: 'Discovery status with contacts_found count when complete',
  },

  // =========================================================================
  // OUTREACH TOOLS (5)
  // =========================================================================
  {
    name: 'get_templates',
    description: 'List your email templates. Templates contain {{variable}} placeholders for personalization.',
    category: 'outreach',
    parameters: [
      { name: 'channel', type: 'string', required: false, description: 'Filter by channel', validValues: ['email', 'linkedin'] },
      { name: 'category', type: 'string', required: false, description: 'Filter by category', validValues: ['initial', 'follow_up', 'final', 'custom'] },
      { name: 'search', type: 'string', required: false, description: 'Search by template name' },
      { name: 'limit', type: 'number', required: false, description: 'Max templates to return (1-500, default 50)' },
    ],
    returns: 'List of templates with ID, name, channel, category, and preview of content',
  },
  {
    name: 'save_message_draft',
    description: 'Save an email draft for a contact. System auto-routes to sequence or one-off as appropriate.',
    category: 'outreach',
    parameters: [
      { name: 'contact_id', type: 'string', required: true, description: 'UUID of the contact' },
      { name: 'subject', type: 'string', required: true, description: 'Email subject' },
      { name: 'body', type: 'string', required: true, description: 'Email body (fully written content, not a template)' },
      { name: 'template_id', type: 'string', required: false, description: 'Template ID this draft was based on' },
    ],
    example: '"Draft an intro email to Sarah at Stripe"',
    returns: 'Draft details with draft_id, draft_type (sequence or one-off), contact_name, and subject',
  },
  {
    name: 'send_email',
    description: 'Send an email to a contact. If pending draft exists, sends that; otherwise sends new email.',
    category: 'outreach',
    parameters: [
      { name: 'contact_id', type: 'string', required: true, description: 'UUID of the contact' },
      { name: 'subject', type: 'string', required: false, description: 'Email subject (optional if pending draft exists)' },
      { name: 'body', type: 'string', required: false, description: 'Email body (optional if pending draft exists)' },
      { name: 'template_id', type: 'string', required: false, description: 'Template ID used' },
      { name: 'attach_resume', type: 'boolean', required: false, description: 'Whether to attach your resume' },
      { name: 'external_thread_id', type: 'string', required: false, description: 'Thread ID to reply in existing conversation' },
    ],
    example: '"Send the email to Sarah" or "Approve Mike\'s draft"',
    returns: 'Send confirmation with message_id, external_message_id, sent_at timestamp, and message_type',
  },
  {
    name: 'get_outreach_inbox',
    description: 'Get your outreach inbox - pending drafts needing review and contacts who replied.',
    category: 'outreach',
    example: '"Show my pending drafts" or "Who replied to my emails?"',
    returns: 'Inbox with pending_drafts list, new_replies list, and counts for each',
  },
  {
    name: 'get_contact_conversation',
    description: 'Get full email conversation history with a contact, grouped by thread with thread IDs for replying.',
    category: 'outreach',
    parameters: [
      { name: 'contact_id', type: 'string', required: true, description: 'UUID of the contact' },
    ],
    returns: 'Conversation threads with messages and external_thread_id for replying',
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
    returns: 'Sequence details including name, status, steps with templates, and enrolled contact count',
  },
  {
    name: 'create_sequence',
    description: 'Create an outreach sequence for a company with defined email steps and timing.',
    category: 'sequences',
    parameters: [
      { name: 'company_id', type: 'string', required: true, description: 'UUID of the company' },
      { name: 'name', type: 'string', required: true, description: 'Sequence name (e.g., "Engineering Outreach")' },
      { name: 'steps', type: 'array', required: true, description: 'List of step configs with step_number, delay_days, and description' },
      { name: 'status', type: 'string', required: false, description: 'Sequence status (default: draft)', validValues: ['draft', 'active', 'paused'] },
    ],
    example: '"Create a 3-step sequence for Stripe outreach"',
    returns: 'Created sequence with ID, name, status, and steps',
  },
  {
    name: 'get_enrolled_contacts',
    description: 'Get all contacts enrolled in a sequence with their current step and enrollment status.',
    category: 'sequences',
    parameters: [
      { name: 'sequence_id', type: 'string', required: true, description: 'UUID of the sequence' },
    ],
    example: '"Who is enrolled in my Stripe sequence?"',
    returns: 'List of enrolled contacts with current_step, enrollment_status, and next_send_at',
  },
  {
    name: 'update_enrollment',
    description: 'Manage a contact\'s enrollment in a sequence. Enrolling generates a step 1 draft immediately.',
    category: 'sequences',
    parameters: [
      { name: 'contact_id', type: 'string', required: true, description: 'UUID of the contact' },
      { name: 'action', type: 'string', required: true, description: 'Operation to perform', validValues: ['enroll', 'unenroll', 'pause', 'resume'] },
      { name: 'sequence_id', type: 'string', required: false, description: 'UUID of sequence (required for enroll action)' },
    ],
    example: '"Add Sarah to the Stripe sequence" or "Pause Mike\'s outreach"',
    returns: 'Updated enrollment status with current_step and enrollment_status',
  },

  // =========================================================================
  // PROFILE / USER TOOLS (3)
  // =========================================================================
  {
    name: 'get_user_profile',
    description: 'Get your structured profile (~500 tokens). Call frequently for personalization - outreach, job matching, company fit.',
    category: 'profile',
    example: '"What\'s my Melting profile?" or "Show my preferences"',
    returns: 'Full profile with background, skills, preferences, target roles, salary expectations, pitch, and differentiators',
  },
  {
    name: 'get_resume_text',
    description: 'Get your raw resume text (2-5K tokens). Use during onboarding to extract skills and work history.',
    category: 'profile',
    example: '"Read my resume" (used internally during profile building)',
    returns: 'Plain text content of uploaded resume',
  },
  {
    name: 'update_user_profile',
    description: 'Update your profile fields. Supports partial updates - only fields you provide will be changed.',
    category: 'profile',
    parameters: [
      { name: 'updates', type: 'object', required: true, description: 'Dict of profile fields to update (see tool docstring for field list)' },
    ],
    example: '"Update my target salary to $180k" or "Add Python to my skills"',
    returns: 'Updated profile object',
  },

  // =========================================================================
  // SIGNAL TOOLS (7) - Market Intelligence
  // =========================================================================
  {
    name: 'get_recent_signals',
    description: 'Get recent funding/hiring signals to identify outreach opportunities.',
    category: 'signals',
    parameters: [
      { name: 'days', type: 'number', required: false, description: 'Look back period (1-90 days, default 14)' },
      { name: 'category', type: 'string', required: false, description: 'Signal category', validValues: ['company_funding', 'company_hiring', 'market_trend'] },
      { name: 'signal_type', type: 'string', required: false, description: 'Signal type', validValues: ['funding', 'hiring', 'news'] },
      { name: 'limit', type: 'number', required: false, description: 'Max signals to return (1-500, default 50)' },
    ],
    example: '"What companies raised funding this week?" or "Who\'s hiring right now?"',
    returns: 'List of signals with company info, signal type, and details',
  },
  {
    name: 'get_company_signals',
    description: 'Get all signals for a specific company to prepare for outreach.',
    category: 'signals',
    parameters: [
      { name: 'company_id', type: 'string', required: true, description: 'UUID of the company' },
      { name: 'limit', type: 'number', required: false, description: 'Max signals to return (1-500, default 50)' },
    ],
    example: '"What\'s the recent activity at Stripe?"',
    returns: 'List of company signals (funding, hiring, news) for personalized outreach',
  },
  {
    name: 'get_hot_companies',
    description: 'Get companies ranked by recent signal activity - best targets for outreach.',
    category: 'signals',
    parameters: [
      { name: 'days', type: 'number', required: false, description: 'Look back period (1-90 days, default 14)' },
      { name: 'limit', type: 'number', required: false, description: 'Max companies to return (1-100, default 20)' },
    ],
    example: '"Which companies are most active right now?"',
    returns: 'Companies ranked by signal count with funding_signals, hiring_signals, and news_signals counts',
  },
  {
    name: 'save_raw_signal',
    description: 'Save a raw extracted signal to pending_signals table. Used during signal scraping before company resolution.',
    category: 'signals',
    adminOnly: true,
    parameters: [
      { name: 'company_name', type: 'string', required: true, description: 'Extracted company name' },
      { name: 'category', type: 'string', required: true, description: 'Signal category', validValues: ['company_funding', 'company_hiring'] },
      { name: 'signal_type', type: 'string', required: true, description: 'Signal type', validValues: ['funding', 'hiring', 'news'] },
      { name: 'source', type: 'string', required: true, description: 'Source identifier (e.g., "techcrunch")' },
      { name: 'source_url', type: 'string', required: true, description: 'Full URL of the source article/page' },
      { name: 'title', type: 'string', required: true, description: 'Signal headline' },
      { name: 'data', type: 'object', required: true, description: 'Signal-specific data (amount, round, investors for funding; job_count for hiring)' },
      { name: 'company_domain', type: 'string', required: false, description: 'Extracted domain if available' },
      { name: 'signal_date', type: 'string', required: false, description: 'ISO date YYYY-MM-DD' },
    ],
    returns: 'Pending signal ID and company name, or duplicate indicator',
  },
  {
    name: 'resolve_pending_signal',
    description: 'Resolve a pending signal by linking to a company. Optionally promotes to the signals table.',
    category: 'signals',
    adminOnly: true,
    parameters: [
      { name: 'pending_signal_id', type: 'string', required: true, description: 'UUID of the pending signal' },
      { name: 'company_id', type: 'string', required: true, description: 'UUID of the resolved company' },
      { name: 'resolution_method', type: 'string', required: false, description: 'How company was resolved', validValues: ['search', 'apollo', 'manual'] },
      { name: 'promote', type: 'boolean', required: false, description: 'Move to signals table (default true)' },
      { name: 'data', type: 'object', required: false, description: 'Override/merge data (e.g., add new_job_ids after job discovery)' },
    ],
    returns: 'Resolution status with signal_id if promoted',
  },
  {
    name: 'get_pending_signals',
    description: 'List pending signals awaiting company resolution. Use to find signals that need manual linking.',
    category: 'signals',
    adminOnly: true,
    parameters: [
      { name: 'source', type: 'string', required: false, description: 'Filter by source' },
      { name: 'unresolved_only', type: 'boolean', required: false, description: 'Only unresolved signals (default true)' },
      { name: 'limit', type: 'number', required: false, description: 'Max results (1-500, default 50)' },
    ],
    returns: 'List of pending signals with company name, source, and resolution status',
  },
  {
    name: 'create_signal',
    description: 'Create a signal directly when company_id is already known. Skips the pending_signals staging step.',
    category: 'signals',
    adminOnly: true,
    parameters: [
      { name: 'company_id', type: 'string', required: true, description: 'UUID of the company' },
      { name: 'company_name', type: 'string', required: true, description: 'Company name (stored on signal for display)' },
      { name: 'category', type: 'string', required: true, description: 'Signal category', validValues: ['company_funding', 'company_hiring'] },
      { name: 'signal_type', type: 'string', required: true, description: 'Signal type', validValues: ['funding', 'hiring', 'news'] },
      { name: 'source', type: 'string', required: true, description: 'Source identifier' },
      { name: 'source_url', type: 'string', required: true, description: 'Full URL of the source' },
      { name: 'title', type: 'string', required: true, description: 'Signal headline' },
      { name: 'signal_date', type: 'string', required: true, description: 'Signal date in ISO format YYYY-MM-DD' },
      { name: 'data', type: 'object', required: true, description: 'Signal-specific data payload' },
      { name: 'company_domain', type: 'string', required: false, description: 'Company domain' },
    ],
    returns: 'Signal ID and creation confirmation, or duplicate indicator',
  },

  // =========================================================================
  // APPLICATION TOOLS (4) - Auto-Apply via Chrome Extension
  // =========================================================================
  {
    name: 'get_extension_status',
    description: 'Check if the Chrome extension is connected. Required before using any auto-apply features.',
    category: 'application',
    example: '"Is my extension connected?" or "Check extension status"',
    returns: 'Connection status (connected/disconnected) and helpful error message if not connected',
  },
  {
    name: 'get_form_structure',
    description: 'Open a job application page and extract all form fields. Opens a new Chrome tab.',
    category: 'application',
    parameters: [
      { name: 'job_id', type: 'string', required: true, description: 'UUID of the tracked job to apply to' },
    ],
    example: '"Apply to the Senior Engineer job at Stripe" or "Start my application for the PM role"',
    returns: 'Form fields with labels, types, and options; submit button details; Chrome tab ID for subsequent operations',
  },
  {
    name: 'fill_form_fields',
    description: 'Fill form fields in an open application tab with user data. Saves draft automatically.',
    category: 'application',
    parameters: [
      { name: 'job_id', type: 'string', required: true, description: 'UUID of the tracked job' },
      { name: 'tab_id', type: 'number', required: true, description: 'Chrome tab ID from get_form_structure' },
      { name: 'fields', type: 'array', required: true, description: 'List of fields to fill: {selector, value, file_key?, label}' },
    ],
    example: '"Fill the application with my info" (used after get_form_structure)',
    returns: 'Success status and per-field results; draft is saved for later restoration',
  },
  {
    name: 'submit_application',
    description: 'Submit a filled job application. Requires user approval. Cannot be undone.',
    category: 'application',
    parameters: [
      { name: 'job_id', type: 'string', required: true, description: 'UUID of the tracked job' },
      { name: 'tab_id', type: 'number', required: true, description: 'Chrome tab ID from get_form_structure' },
    ],
    example: '"Submit my application" or "Go ahead and submit"',
    returns: 'Success status; confirmation URL on success; error message on failure',
  },

  // =========================================================================
  // COVER LETTER TOOLS (2) - AI-Generated Cover Letters
  // =========================================================================
  {
    name: 'get_cover_letter_context',
    description: 'Get everything needed to write a cover letter: job details, requirements, and your profile. Returns any previously saved cover letter.',
    category: 'cover_letter',
    parameters: [
      { name: 'job_id', type: 'string', required: true, description: 'UUID of the tracked job' },
    ],
    example: '"Write a cover letter for the Senior Engineer role at Stripe"',
    returns: 'Job title, company name, job description, requirements, user profile, and cached cover letter if one exists',
  },
  {
    name: 'save_cover_letter',
    description: 'Save a cover letter for a job application. The letter is stored as text and converted to PDF on demand.',
    category: 'cover_letter',
    parameters: [
      { name: 'job_id', type: 'string', required: true, description: 'UUID of the tracked job' },
      { name: 'text', type: 'string', required: true, description: 'The full cover letter text' },
    ],
    example: '"Save this cover letter" (used after writing one with get_cover_letter_context)',
    returns: 'Confirmation with saved text, generation timestamp, job title, and company name',
  },

  // =========================================================================
  // TAILORED RESUME TOOLS (3) - AI-Tailored Resumes
  // =========================================================================
  {
    name: 'get_resume_context',
    description: 'Get everything needed to tailor a resume: job details, requirements, your profile, raw resume text, and style presets. Returns any previously saved tailored resume.',
    category: 'resume',
    parameters: [
      { name: 'job_id', type: 'string', required: true, description: 'UUID of the tracked job' },
    ],
    example: '"Tailor my resume for the Senior Engineer role at Stripe"',
    returns: 'Job title, company name, job description, requirements, skills, user profile, raw resume text, cached resume if exists, and available style presets',
  },
  {
    name: 'save_tailored_resume',
    description: 'Save a tailored resume for a job. Sections are validated and stored as structured data; PDF is rendered on demand.',
    category: 'resume',
    parameters: [
      { name: 'job_id', type: 'string', required: true, description: 'UUID of the tracked job' },
      { name: 'sections', type: 'object', required: true, description: 'Structured resume sections (header, experience, education, skills, etc.)' },
      { name: 'preset', type: 'string', required: false, description: 'Style preset name (default or compact)' },
      { name: 'style', type: 'object', required: false, description: 'Style overrides (font sizes, margins, spacing)' },
    ],
    example: '"Save this tailored resume" (used after parsing and tailoring with get_resume_context)',
    returns: 'Confirmation with generation timestamp, job title, company name, and section count',
  },
  {
    name: 'get_tailored_resume_preview',
    description: 'Get a preview of the tailored resume as plain text and a rendered image. Use to verify formatting before applying.',
    category: 'resume',
    parameters: [
      { name: 'job_id', type: 'string', required: true, description: 'UUID of the tracked job' },
    ],
    example: '"Show me a preview of my tailored resume"',
    returns: 'Plain text rendition and PNG image of the first page',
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
    prompt: 'Find and summarize news for [company]',
    name: 'News Discovery',
    description: 'Find recent blog posts and news about a company',
    details: 'Discovers recent blog posts, press releases, and company news. Creates concise TLDRs for each article and saves them to your Melting dashboard for reference during outreach.',
    status: 'available',
  },
  {
    prompt: 'Write a cover letter for [job title] at [company]',
    name: 'Cover Letter',
    description: 'Generate a tailored cover letter for any job',
    details: 'Pulls the job description, requirements, and your profile to write a personalized cover letter. You can review, edit, and regenerate. The letter is saved and can be attached as a PDF during auto-apply.',
    status: 'available',
  },
  {
    prompt: 'Tailor my resume for [job title] at [company]',
    name: 'Tailored Resume',
    description: 'Generate a job-specific version of your resume',
    details: 'Reads your resume and the job description, then tailors your experience, skills, and bullet points to emphasize what\'s most relevant. Generates a formatted PDF you can download or auto-attach during applications. Supports style presets (default and compact).',
    status: 'available',
  },
  {
    prompt: 'Apply to [job title] at [company]',
    name: 'Auto-Apply',
    description: 'Fill and submit job applications automatically',
    details: 'Opens the application in Chrome, extracts form fields, fills them with your profile info, resume, and cover letter. You review the form before submission. Requires the Chrome extension.',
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
  signals: {
    name: 'Signals',
    description: 'Market intelligence - funding, hiring, and company news',
    icon: 'TrendingUp',
  },
  profile: {
    name: 'Profile & Stats',
    description: 'View your profile, pipeline stats, and activity',
    icon: 'User',
  },
  application: {
    name: 'Auto-Apply',
    description: 'Fill and submit job applications via Chrome extension',
    icon: 'Zap',
  },
  cover_letter: {
    name: 'Cover Letters',
    description: 'Generate tailored cover letters for job applications',
    icon: 'FileText',
  },
  resume: {
    name: 'Tailored Resumes',
    description: 'Generate job-specific resumes with custom styling',
    icon: 'FileCheck',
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
    question: 'How does the AI know what data the tools return?',
    answer: 'All Melting tools have typed response schemas. This means the AI assistant knows the exact structure of data each tool returns before it calls them. This enables better planning - for example, knowing that get_tracked_jobs returns a list with job_id, title, company, and status fields helps the AI format responses accurately and chain tools together effectively.',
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
    answer: 'They can: search and research companies, find matching jobs, track applications in your pipeline, find contacts at companies, draft + send personalized outreach emails, manage email sequences, generate tailored resumes and cover letters, auto-fill applications, analyze your profile, and create action plans. Think of it as having an AI job search assistant.',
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
