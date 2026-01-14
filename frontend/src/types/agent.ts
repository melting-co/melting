export type MessageRole = 'user' | 'assistant' | 'tool';

export type ToolCallStatus = 'pending' | 'executing' | 'complete' | 'error';

export interface ToolCall {
  id: string;
  name: string;
  arguments: Record<string, unknown>;
  status: ToolCallStatus;
  result?: unknown;
}

export interface Message {
  id?: string;
  role: MessageRole;
  content: string;
  timestamp?: string;
  tool_calls?: ToolCall[];
  tool_call_id?: string;
}

export interface Conversation {
  id: string;
  company_id?: string;
  title?: string;
  created_at: string;
  updated_at: string;
}

export type SSEEventType = 'token' | 'tool_calls' | 'tool_result' | 'complete' | 'error' | 'final_message';

export interface SSEEvent {
  event: SSEEventType;
  data: unknown;
}

export interface TokenEventData {
  content: string;
}

export interface ToolCallsEventData {
  tool_calls: ToolCall[];
}

export interface ToolResultEventData {
  tool_call_id: string;
  result: unknown;
}

export interface CompleteEventData {
  conversation_id: string;
  message_id?: string;
}

export interface ErrorEventData {
  message: string;
  code?: string;
}
