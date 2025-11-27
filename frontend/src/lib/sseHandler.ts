import type { SSEEvent, SSEEventType } from '@/types/agent';

/**
 * Parse Server-Sent Events from a fetch response body.
 * Yields SSEEvent objects as they are received.
 *
 * SSE format: messages are delimited by empty lines (\n\n)
 * Each message has:
 *   event: <type>
 *   data: <json>
 *
 * The empty line signals end of message.
 */
export async function* parseSSEStream(
  response: Response
): AsyncGenerator<SSEEvent, void, unknown> {
  const reader = response.body?.getReader();
  if (!reader) {
    throw new Error('Response body is not readable');
  }

  const decoder = new TextDecoder();
  let buffer = '';

  // Accumulate event type and data until we see an empty line
  let eventType: SSEEventType | '' = '';
  let eventData = '';

  try {
    while (true) {
      const { done, value } = await reader.read();

      if (done) {
        break;
      }

      const chunk = decoder.decode(value, { stream: true });
      buffer += chunk;
      const lines = buffer.split('\n');
      buffer = lines.pop() || ''; // Keep last incomplete line in buffer

      for (const line of lines) {
        if (line.trim() === '') {
          // Empty line indicates end of message
          if (eventType && eventData) {
            try {
              const data = JSON.parse(eventData);
              yield { event: eventType, data };
            } catch {
              // Skip malformed JSON
            }
          }
          // Reset for next message
          eventType = '';
          eventData = '';
        } else if (line.startsWith('event:')) {
          eventType = line.substring(6).trim() as SSEEventType;
        } else if (line.startsWith('data:')) {
          eventData = line.substring(5).trim();
        }
      }
    }

    // Process any remaining complete message in buffer
    if (buffer.trim()) {
      const lines = buffer.split('\n');
      for (const line of lines) {
        if (line.trim() === '') {
          if (eventType && eventData) {
            try {
              const data = JSON.parse(eventData);
              yield { event: eventType, data };
            } catch {
              // Skip malformed JSON
            }
          }
          eventType = '';
          eventData = '';
        } else if (line.startsWith('event:')) {
          eventType = line.substring(6).trim() as SSEEventType;
        } else if (line.startsWith('data:')) {
          eventData = line.substring(5).trim();
        }
      }

      // Emit final message if we have one (stream ended without trailing newline)
      if (eventType && eventData) {
        try {
          const data = JSON.parse(eventData);
          yield { event: eventType, data };
        } catch {
          // Skip malformed JSON
        }
      }
    }
  } finally {
    reader.releaseLock();
  }
}

/**
 * Create a fetch request for SSE endpoints with proper headers.
 */
export function createSSERequest(
  url: string,
  body: Record<string, unknown>
): Request {
  return new Request(url, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'Accept': 'text/event-stream',
    },
    body: JSON.stringify(body),
    credentials: 'include',
  });
}
