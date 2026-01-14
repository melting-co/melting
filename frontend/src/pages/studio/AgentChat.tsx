import { useState, useCallback, useRef, useEffect } from 'react';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Send, Sparkles, User } from 'lucide-react';
import type { StudioChatMessage } from '@/types/studio';

interface AgentChatProps {
  chatHistory: StudioChatMessage[];
  onSend: (message: string) => Promise<void>;
  isSending: boolean;
  isGenerating: boolean;
}

const QUICK_SUGGESTIONS = [
  'Make it shorter',
  'Make it more casual',
  'Add more technical detail',
  'Emphasize my relevant experience',
];

export function AgentChat({ chatHistory, onSend, isSending, isGenerating }: AgentChatProps) {
  const [message, setMessage] = useState('');
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);

  // Scroll to bottom when messages change
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [chatHistory]);

  const handleSubmit = useCallback(async (e: React.FormEvent) => {
    e.preventDefault();
    if (!message.trim() || isSending || isGenerating) return;

    const text = message.trim();
    setMessage('');
    await onSend(text);
    inputRef.current?.focus();
  }, [message, isSending, isGenerating, onSend]);

  const handleSuggestionClick = useCallback(async (suggestion: string) => {
    if (isSending || isGenerating) return;
    await onSend(suggestion);
    inputRef.current?.focus();
  }, [isSending, isGenerating, onSend]);

  const isDisabled = isSending || isGenerating;

  return (
    <div className="w-80 flex flex-col bg-surface rounded-lg border border-border">
      {/* Header */}
      <div className="flex items-center gap-2 px-4 py-3 border-b border-border">
        <Sparkles className="w-4 h-4 text-accent" />
        <h2 className="font-medium text-primary">Refine with AI</h2>
        {chatHistory.length > 0 && (
          <span className="ml-auto text-xs text-muted">
            {chatHistory.length} message{chatHistory.length !== 1 ? 's' : ''}
          </span>
        )}
      </div>

      {/* Quick Suggestions */}
      <div className="px-4 py-3 border-b border-border space-y-2">
        <p className="text-xs text-muted uppercase tracking-wide">Quick Suggestions</p>
        <div className="flex flex-wrap gap-1.5">
          {QUICK_SUGGESTIONS.map((suggestion) => (
            <button
              key={suggestion}
              onClick={() => handleSuggestionClick(suggestion)}
              disabled={isDisabled}
              className="px-2.5 py-1 text-xs rounded-full bg-elevated hover:bg-elevated/80 text-secondary hover:text-primary transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
            >
              {suggestion}
            </button>
          ))}
        </div>
      </div>

      {/* Chat Messages */}
      <div className="flex-1 overflow-auto p-4 space-y-3 min-h-[200px] max-h-[400px]">
        {chatHistory.length === 0 ? (
          <div className="flex flex-col items-center justify-center h-full text-center py-8">
            <Sparkles className="w-8 h-8 text-muted mb-3" />
            <p className="text-sm text-secondary">
              Ask me to refine the email
            </p>
            <p className="text-xs text-muted mt-1">
              I can adjust tone, length, or add more details
            </p>
          </div>
        ) : (
          chatHistory.map((msg, i) => (
            <div
              key={i}
              className={`flex gap-2 ${msg.role === 'user' ? 'justify-end' : 'justify-start'}`}
            >
              {msg.role === 'assistant' && (
                <div className="flex-shrink-0 w-6 h-6 rounded-full bg-accent/10 flex items-center justify-center">
                  <Sparkles className="w-3 h-3 text-accent" />
                </div>
              )}
              <div
                className={`rounded-lg px-3 py-2 max-w-[85%] text-sm ${
                  msg.role === 'user'
                    ? 'bg-accent text-white'
                    : 'bg-elevated text-primary'
                }`}
              >
                {msg.content}
              </div>
              {msg.role === 'user' && (
                <div className="flex-shrink-0 w-6 h-6 rounded-full bg-elevated flex items-center justify-center">
                  <User className="w-3 h-3 text-secondary" />
                </div>
              )}
            </div>
          ))
        )}

        {/* Typing indicator */}
        {(isSending || isGenerating) && (
          <div className="flex gap-2 justify-start">
            <div className="flex-shrink-0 w-6 h-6 rounded-full bg-accent/10 flex items-center justify-center">
              <Sparkles className="w-3 h-3 text-accent" />
            </div>
            <div className="rounded-lg px-3 py-2 bg-elevated">
              <div className="flex gap-1">
                <span className="w-1.5 h-1.5 rounded-full bg-muted animate-bounce" style={{ animationDelay: '0ms' }} />
                <span className="w-1.5 h-1.5 rounded-full bg-muted animate-bounce" style={{ animationDelay: '150ms' }} />
                <span className="w-1.5 h-1.5 rounded-full bg-muted animate-bounce" style={{ animationDelay: '300ms' }} />
              </div>
            </div>
          </div>
        )}

        <div ref={messagesEndRef} />
      </div>

      {/* Input */}
      <form onSubmit={handleSubmit} className="p-3 border-t border-border">
        <div className="flex gap-2">
          <Input
            ref={inputRef}
            value={message}
            onChange={(e) => setMessage(e.target.value)}
            placeholder="Ask to refine the email..."
            disabled={isDisabled}
            className="flex-1"
          />
          <Button
            type="submit"
            size="icon"
            disabled={isDisabled || !message.trim()}
          >
            <Send className="w-4 h-4" />
          </Button>
        </div>
      </form>
    </div>
  );
}
