/**
 * Studio types — agent chat sessions, messages, runs, SSE events, and canvas cards.
 * Matches backend models in src/melting/core/agent/models.py
 */

// =============================================================================
// Chat Session & Messages
// =============================================================================

export interface ChatSession {
  id: string;
  user_id: string;
  title: string | null;
  status: string;
  model: string;
  last_message_preview: string | null;
  created_at: string;
  updated_at: string;
}

export interface ChatMessage {
  id: string;
  session_id: string;
  agent_run_id: string | null;
  role: "user" | "assistant";
  content: string | null;
  tool_calls: ToolCall[] | null;
  tool_results: ToolResult[] | null;
  model: string | null;
  input_tokens: number | null;
  output_tokens: number | null;
  cost_cents: number | null;
  created_at: string;
}

export interface ToolCall {
  id: string;
  name: string;
  input: Record<string, unknown>;
  builtin: boolean;
}

export interface ToolResult {
  id: string;
  name: string | null;
  summary: string;
  result?: string;
}

// =============================================================================
// Agent Runs
// =============================================================================

export type AgentRunStatus =
  | "queued"
  | "running"
  | "review_pending"
  | "completed"
  | "failed"
  | "cancelled"
  | "interrupted";

export interface AgentRun {
  id: string;
  user_id: string;
  session_id: string | null;
  type: "chat" | "workflow";
  status: AgentRunStatus;
  model: string;
  error: string | null;
  total_input_tokens: number;
  total_output_tokens: number;
  total_cost_cents: number;
  tool_call_count: number;
  created_at: string;
  started_at: string | null;
  completed_at: string | null;
}

// =============================================================================
// SSE Event Payloads
// =============================================================================

export interface SSETextDelta {
  run_id: string;
  session_id?: string;
  content: string;
}

export interface SSEToolCallStart {
  run_id: string;
  session_id?: string;
  id: string;
  name: string;
  input: Record<string, unknown>;
  builtin: boolean;
}

export interface SSEToolResult {
  run_id: string;
  session_id?: string;
  id: string;
  name: string;
  summary?: string;
  result?: string;
}

export interface SSEUsage {
  run_id: string;
  session_id?: string;
  input_tokens: number;
  output_tokens: number;
  cost_cents: number;
}

export interface SSEDone {
  run_id: string;
  session_id?: string;
  status: "completed" | "cancelled";
}

export interface SSEError {
  run_id: string;
  session_id?: string;
  code: string;
  message: string;
}

/** Callbacks for SSE event handling, used by useAgentSSE and AgentConnectionContext. */
export interface SSECallbacks {
  onTextDelta: (event: SSETextDelta) => void;
  onToolCallStart: (event: SSEToolCallStart) => void;
  onToolResult: (event: SSEToolResult) => void;
  onUsage: (event: SSEUsage) => void;
  onDone: (event: SSEDone) => void;
  onError: (event: SSEError) => void;
  onReconnect?: () => void;
}

/** SSE subscriber with required onReconnect, used by AgentConnectionContext subscribers. */
export type SSESubscriber = Required<SSECallbacks>;

// =============================================================================
// Canvas Cards (frontend-only state)
// =============================================================================

/** Named CanvasCardData to avoid collision with CanvasCard.tsx component */
export interface CanvasCardData {
  id: string;
  toolName: string;
  runId: string;
  label: string;
  data: unknown;
  isLoading: boolean;
  timestamp: number;
}

// =============================================================================
// Entity Types for Card Rendering
// (Match MCP helper output from src/melting/mcp_server/helpers.py)
// =============================================================================

export interface JobSummary {
  job_id: string;
  title: string;
  company: string;
  company_id: string;
  location?: string;
  remote_policy?: string;
  salary_range?: string;
  application_url?: string;
  status?: string;
}

export interface CompanySummary {
  company_id: string;
  name: string;
  domain?: string;
  industry?: string;
  size?: string;
  location?: string;
  funding_stage?: string;
}

export interface ContactSummary {
  contact_id: string;
  name: string;
  title?: string;
  company: string;
  company_id: string;
  email?: string;
  temperature?: string;
}
