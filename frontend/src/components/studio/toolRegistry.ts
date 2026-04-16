/**
 * Tool Card Registry — maps MCP tool names to visibility tiers and display config.
 *
 * Three tiers:
 *   card   — renders a canvas card (entity list)
 *   inline — shows a chip in the chat message stream
 *   silent — no UI (default for unlisted tools)
 */

export type CardTier = "card" | "inline" | "silent";

export interface ToolCardConfig {
  tier: CardTier;
  /** Component name string — resolved to actual component in Task 13e */
  component?: string;
  label: string;
}

export const TOOL_CARD_REGISTRY: Record<string, ToolCardConfig> = {
  // ---------------------------------------------------------------------------
  // Card-worthy — render on canvas
  // ---------------------------------------------------------------------------

  // Companies
  search_companies:      { tier: "card", component: "CompanyResultCard", label: "Companies" },
  get_tracked_companies: { tier: "card", component: "CompanyResultCard", label: "Tracked Companies" },
  get_hot_companies:     { tier: "card", component: "CompanyResultCard", label: "Hot Companies" },

  // Jobs
  discover_jobs:         { tier: "card", component: "JobResultCard", label: "Discovered Jobs" },
  get_company_jobs:      { tier: "card", component: "JobResultCard", label: "Jobs" },
  get_tracked_jobs:      { tier: "card", component: "JobResultCard", label: "Tracked Jobs" },

  // Contacts
  discover_contacts:     { tier: "card", component: "ContactResultCard", label: "Contacts" },
  get_company_contacts:  { tier: "card", component: "ContactResultCard", label: "Contacts" },
  get_tracked_contacts:  { tier: "card", component: "ContactResultCard", label: "Tracked Contacts" },
  get_enrolled_contacts: { tier: "card", component: "ContactResultCard", label: "Enrolled Contacts" },

  // Signals & News
  get_company_news:      { tier: "card", component: "SignalResultCard", label: "News" },
  get_company_signals:   { tier: "card", component: "SignalResultCard", label: "Signals" },
  get_pending_signals:   { tier: "card", component: "SignalResultCard", label: "Pending Signals" },
  get_recent_signals:    { tier: "card", component: "SignalResultCard", label: "Recent Signals" },

  // Tasks & Interviews
  get_upcoming_interviews: { tier: "card", component: "TaskResultCard", label: "Interviews" },
  get_outreach_inbox:    { tier: "card", component: "TaskResultCard", label: "Outreach Inbox" },
  get_tasks:             { tier: "card", component: "TaskResultCard", label: "Tasks" },

  // ---------------------------------------------------------------------------
  // Inline — chip in chat
  // ---------------------------------------------------------------------------

  // Save/create actions
  save_tailored_resume:  { tier: "inline", label: "Resume saved" },
  save_cover_letter:     { tier: "inline", label: "Cover letter saved" },
  save_message_draft:    { tier: "inline", label: "Draft saved" },
  save_company_report:   { tier: "inline", label: "Report saved" },
  save_news_tldr:        { tier: "inline", label: "TLDR saved" },
  save_extracted_jobs:   { tier: "inline", label: "Jobs extracted" },
  save_raw_signal:       { tier: "inline", label: "Signal saved" },

  // Communication actions
  send_email:            { tier: "inline", label: "Email sent" },
  send_linkedin_connect: { tier: "inline", label: "Connection sent" },
  submit_application:    { tier: "inline", label: "Application submitted" },

  // CRUD actions
  create_company:        { tier: "inline", label: "Company created" },
  create_task:           { tier: "inline", label: "Task created" },
  create_sequence:       { tier: "inline", label: "Sequence created" },
  update_company:        { tier: "inline", label: "Company updated" },
  update_job:            { tier: "inline", label: "Job updated" },
  update_contact:        { tier: "inline", label: "Contact updated" },
  update_task:           { tier: "inline", label: "Task updated" },
  update_enrollment:     { tier: "inline", label: "Enrollment updated" },
  delete_task:           { tier: "inline", label: "Task deleted" },

  // Interview lifecycle
  schedule_interview:    { tier: "inline", label: "Interview scheduled" },
  complete_interview:    { tier: "inline", label: "Interview completed" },
  cancel_interview:      { tier: "inline", label: "Interview cancelled" },

  // Signal management
  resolve_pending_signal: { tier: "inline", label: "Signal resolved" },

  // Read/detail actions (silent by default, but show inline for visibility)
  get_company:           { tier: "inline", label: "Company loaded" },
  get_contact:           { tier: "inline", label: "Contact loaded" },
  get_job:               { tier: "inline", label: "Job loaded" },
  get_interview:         { tier: "inline", label: "Interview loaded" },
  get_sequence:          { tier: "inline", label: "Sequence loaded" },
  get_pursuit_status:    { tier: "inline", label: "Status checked" },
  get_company_report:    { tier: "inline", label: "Report loaded" },
  get_company_report_prompt: { tier: "silent", label: "" },
  enrich_contact:        { tier: "inline", label: "Contact enriched" },
  fetch_job_posting:     { tier: "inline", label: "Job posting fetched" },
  get_resume_context:    { tier: "silent", label: "" },
  get_cover_letter_context: { tier: "silent", label: "" },
  get_resume_text:       { tier: "silent", label: "" },
  get_user_profile:      { tier: "silent", label: "" },
  update_user_profile:   { tier: "inline", label: "Profile updated" },
  update_job_details:    { tier: "inline", label: "Job details updated" },
  get_contact_conversation: { tier: "inline", label: "Conversation loaded" },
  get_templates:         { tier: "inline", label: "Templates loaded" },
  get_extension_status:  { tier: "silent", label: "" },
  get_form_structure:    { tier: "silent", label: "" },
  fill_form_fields:      { tier: "inline", label: "Form filled" },
  get_tailored_resume_preview: { tier: "inline", label: "Resume preview loaded" },

  // ---------------------------------------------------------------------------
  // Silent — everything not listed above defaults to silent via getToolTier()
  // ---------------------------------------------------------------------------
};

/** Get the tier for a tool. Unlisted tools default to "silent". */
export function getToolTier(toolName: string): CardTier {
  return TOOL_CARD_REGISTRY[toolName]?.tier ?? "silent";
}

/** Get the full config for a tool, or undefined if unlisted (silent). */
export function getToolConfig(toolName: string): ToolCardConfig | undefined {
  return TOOL_CARD_REGISTRY[toolName];
}
