import { useEffect, useState, useRef } from 'react';
import { Bot, Plus, RotateCcw, History, X } from 'lucide-react';
import { Header } from '@/components/layout/Header';
import { Card, CardHeader, CardTitle } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { MessageList } from '@/components/agent/MessageList';
import { ChatInput } from '@/components/agent/ChatInput';
import { ConversationList } from '@/components/agent/ConversationList';
import { ProfileForm } from '@/components/profile/ProfileForm';
import { useProfile } from '@/hooks/useProfile';
import { useProfileAgentChat } from '@/hooks/useProfileAgentChat';
import { useProfileConversations } from '@/hooks/useProfileConversations';
import { useToast } from '@/contexts/ToastContext';

interface ProfilePageProps {
  onNavigate: (tab: 'dashboard' | 'settings' | 'admin' | 'reports' | 'profile' | 'my-hunt') => void;
  activeTab: 'dashboard' | 'settings' | 'admin' | 'reports' | 'profile' | 'my-hunt';
  isAdmin?: boolean;
}

export function ProfilePage({ onNavigate, activeTab, isAdmin = false }: ProfilePageProps) {
  const {
    profile,
    isLoading: isLoadingProfile,
    error: profileError,
    refetch: refetchProfile,
    updateProfile,
    generateProfile,
    isSaving,
    isGenerating,
  } = useProfile();
  const { toast } = useToast();

  const {
    messages,
    isStreaming,
    conversationId,
    sendMessage,
    createConversation,
    loadConversation,
    clearMessages,
  } = useProfileAgentChat({
    onError: (error) => {
      toast({
        title: 'Agent Error',
        description: error,
        variant: 'error',
      });
    },
    onProfileUpdated: () => {
      refetchProfile();
    },
  });

  const {
    conversations,
    isLoading: isLoadingConversations,
    fetchConversations,
    updateTitle,
    deleteConversation,
  } = useProfileConversations();

  const [showHistory, setShowHistory] = useState(false);
  const historyRef = useRef<HTMLDivElement>(null);

  // Create conversation on mount
  useEffect(() => {
    createConversation();
    return () => {
      clearMessages();
    };
  }, []);

  const handleNewConversation = () => {
    clearMessages();
    createConversation(true);
    setShowHistory(false);
  };

  const handleSelectConversation = async (selectedId: string) => {
    if (selectedId === conversationId) {
      setShowHistory(false);
      return;
    }
    await loadConversation(selectedId);
    setShowHistory(false);
  };

  const handleDeleteConversation = async (id: string) => {
    const success = await deleteConversation(id);
    if (success && id === conversationId) {
      handleNewConversation();
    }
  };

  const toggleHistory = () => {
    if (!showHistory) {
      fetchConversations();
    }
    setShowHistory(!showHistory);
  };

  // Close history when clicking outside
  useEffect(() => {
    const handleClickOutside = (event: MouseEvent) => {
      if (historyRef.current && !historyRef.current.contains(event.target as Node)) {
        setShowHistory(false);
      }
    };

    if (showHistory) {
      document.addEventListener('mousedown', handleClickOutside);
      return () => document.removeEventListener('mousedown', handleClickOutside);
    }
  }, [showHistory]);

  return (
    <div className="min-h-screen bg-background flex flex-col">
      <Header onNavigate={onNavigate} activeTab={activeTab} isAdmin={isAdmin} />

      <main className="flex-1 p-4 overflow-hidden">
        <div className="flex h-[calc(100vh-65px-32px)] gap-4 max-w-7xl mx-auto">
          {/* Left Panel - Profile Form */}
          <div className="flex-1 min-w-0 overflow-y-auto">
            <ProfileForm
              profile={profile}
              isLoading={isLoadingProfile}
              error={profileError}
              isSaving={isSaving}
              isGenerating={isGenerating}
              onSave={updateProfile}
              onGenerateBrief={(formData) => generateProfile(formData)}
              onRefetch={refetchProfile}
            />
          </div>

          {/* Right Panel - Chat */}
          <aside className="w-[450px] flex-shrink-0 overflow-hidden flex flex-col">
            <Card className="h-full flex flex-col overflow-hidden">
              {/* Header */}
              <CardHeader className="flex-shrink-0 flex flex-row items-center justify-between py-3 px-4 border-b border-border">
                <CardTitle className="flex items-center gap-2 text-base">
                  <Bot className="h-4 w-4 text-accent" />
                  Profile Coach
                </CardTitle>
                <div className="flex items-center gap-1">
                  <Button
                    variant="ghost"
                    size="sm"
                    onClick={toggleHistory}
                    disabled={isStreaming}
                    className="h-8 w-8 p-0"
                    title="Conversation history"
                  >
                    <History className="h-4 w-4" />
                  </Button>
                  <Button
                    variant="ghost"
                    size="sm"
                    onClick={handleNewConversation}
                    disabled={isStreaming}
                    className="h-8 w-8 p-0"
                    title="Clear and start fresh"
                  >
                    <RotateCcw className="h-4 w-4" />
                  </Button>
                  <Button
                    variant="ghost"
                    size="sm"
                    onClick={handleNewConversation}
                    disabled={isStreaming}
                    className="h-8 w-8 p-0"
                    title="New conversation"
                  >
                    <Plus className="h-4 w-4" />
                  </Button>
                </div>
              </CardHeader>

              {/* Conversation History Panel */}
              {showHistory && (
                <div
                  ref={historyRef}
                  className="flex-shrink-0 border-b border-border bg-surface max-h-64 overflow-y-auto"
                >
                  <div className="flex items-center justify-between px-4 py-2 border-b border-border">
                    <span className="text-sm font-medium text-primary">History</span>
                    <Button
                      variant="ghost"
                      size="sm"
                      onClick={() => setShowHistory(false)}
                      className="h-6 w-6 p-0"
                    >
                      <X className="h-3.5 w-3.5" />
                    </Button>
                  </div>
                  <ConversationList
                    conversations={conversations}
                    currentConversationId={conversationId}
                    isLoading={isLoadingConversations}
                    onSelect={handleSelectConversation}
                    onUpdateTitle={updateTitle}
                    onDelete={handleDeleteConversation}
                    onFetch={fetchConversations}
                  />
                </div>
              )}

              {/* Messages Area */}
              <div className="flex-1 overflow-hidden flex flex-col">
                {messages.length === 0 && !isStreaming ? (
                  <WelcomeScreen onAction={sendMessage} disabled={isStreaming} hasProfile={!!profile} />
                ) : (
                  <MessageList messages={messages} isStreaming={isStreaming} />
                )}
              </div>

              {/* Input Area */}
              <ChatInput
                onSend={sendMessage}
                disabled={isStreaming}
                placeholder="Tell me about yourself..."
              />
            </Card>
          </aside>
        </div>
      </main>
    </div>
  );
}

// =============================================================================
// Welcome Screen
// =============================================================================

interface WelcomeScreenProps {
  onAction: (prompt: string) => void;
  disabled: boolean;
  hasProfile: boolean;
}

function WelcomeScreen({ onAction, disabled, hasProfile }: WelcomeScreenProps) {
  const quickActions = hasProfile
    ? [
        { label: 'Update my skills', prompt: 'I want to update my skills list' },
        { label: 'Add a new passion', prompt: 'I have a new passion I want to add to my profile' },
        { label: 'Refine my goals', prompt: 'Help me refine my career goals' },
        { label: 'Improve my summary', prompt: 'Help me improve my professional summary' },
      ]
    : [
        { label: 'Build my profile', prompt: "Let's build my professional profile from scratch" },
        { label: 'Share my background', prompt: "I'd like to tell you about my professional background" },
        { label: 'Discuss my goals', prompt: "Let's talk about my career goals and what I'm looking for" },
      ];

  return (
    <div className="flex-1 flex flex-col items-center justify-center p-6 text-center">
      <div className="h-12 w-12 rounded-full bg-accent/20 flex items-center justify-center mb-4">
        <Bot className="h-6 w-6 text-accent" />
      </div>
      <h3 className="text-lg font-medium text-primary mb-2">Profile Coach</h3>
      <p className="text-sm text-secondary mb-6 max-w-[280px]">
        {hasProfile
          ? "I can help you update and refine your profile. What would you like to work on?"
          : "I'll help you build a comprehensive professional profile through conversation."}
      </p>
      <div className="flex flex-wrap justify-center gap-2">
        {quickActions.map((action) => (
          <Button
            key={action.label}
            variant="secondary"
            size="sm"
            onClick={() => onAction(action.prompt)}
            disabled={disabled}
          >
            {action.label}
          </Button>
        ))}
      </div>
    </div>
  );
}
