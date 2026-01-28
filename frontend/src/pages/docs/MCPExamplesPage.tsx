import { CONVERSATION_EXAMPLES } from '@/lib/mcp-content';
import { MessageSquare, User } from 'lucide-react';

export function MCPExamplesPage() {
  return (
    <div className="max-w-4xl">
      <h1 className="text-3xl font-bold text-primary mb-4">Example Conversations</h1>
      <p className="text-lg text-secondary mb-8">
        See how to use AI Assistant with Melting through these example conversations.
        These showcase common workflows and how AI Assistant responds.
      </p>

      {/* Examples */}
      <div className="space-y-10">
        {CONVERSATION_EXAMPLES.map((example, index) => (
          <ConversationExample
            key={index}
            title={example.title}
            description={example.description}
            messages={example.messages}
          />
        ))}

        {/* Additional Examples */}
        <ConversationExample
          title="Track a New Company"
          description="Add a company to your tracked list with context"
          messages={[
            { role: 'user', content: 'I want to track Linear - I heard they have great engineering culture' },
            { role: 'assistant', content: 'I found Linear and added them to your tracked companies.\n\n**Linear**\n- Project management software company\n- Founded 2019, SF-based\n- ~150 employees\n- Series B ($52M raised)\n\nI\'ve saved your note about engineering culture. Would you like me to:\n1. Find open engineering roles?\n2. Identify engineering leaders to reach out to?\n3. Research their tech stack and culture?' },
          ]}
        />

        <ConversationExample
          title="Update Job Pipeline"
          description="Move jobs through your pipeline stages"
          messages={[
            { role: 'user', content: 'I just had a phone screen with Vercel - move that job to interviewing' },
            { role: 'assistant', content: 'Done! I\'ve updated the Senior Frontend Engineer role at Vercel to "Interviewing" status.\n\n**Updated Pipeline:**\n- Vercel - Senior Frontend Engineer → Interviewing\n\nWant me to:\n- Add interview prep notes?\n- Schedule a reminder for follow-up?\n- Research your interviewer if you know who it is?' },
          ]}
        />

        <ConversationExample
          title="Find Contacts"
          description="Discover people to reach out to at a company"
          messages={[
            { role: 'user', content: 'Find engineering managers at Notion I could reach out to' },
            { role: 'assistant', content: 'I found 4 engineering managers at Notion:\n\n1. **Alex Kim** - Engineering Manager, Core Product\n   - 3 years at Notion, previously Airbnb\n   - Active on Twitter, wrote about their database architecture\n\n2. **Sarah Martinez** - Engineering Manager, Mobile\n   - 2 years at Notion, Stanford CS\n   - Spoke at React Native EU\n\n3. **James Chen** - Senior Engineering Manager\n   - 4 years at Notion, built their API team\n   - Has a technical blog\n\n4. **Emily Park** - Engineering Manager, Platform\n   - 1.5 years at Notion, ex-Stripe\n\nWant me to draft outreach to any of them? Alex has the most public presence which could give us a warm intro angle.' },
          ]}
        />

        <ConversationExample
          title="Draft Outreach Email"
          description="Create personalized emails to contacts at your target companies"
          messages={[
            { role: 'user', content: "Draft an email to Alex Kim at Notion - mention I read his blog post about their database architecture" },
            { role: 'assistant', content: 'Here\'s a personalized draft for Alex Kim:\n\n**Subject:** Your Notion database architecture post\n\n---\n\nHi Alex,\n\nI just read your post about Notion\'s approach to real-time collaboration and database architecture—the way you handle conflict resolution at scale is impressive.\n\nI\'m a senior engineer with 6 years building distributed systems (currently at Datadog), and I\'m exploring my next role. I noticed Notion has an opening on the Core Product team and would love to learn more about the technical challenges you\'re tackling.\n\nWould you have 15 minutes for a quick chat?\n\nBest,\n[Your name]\n\n---\n\n**Why this approach:**\n• References specific content he wrote (shows genuine interest)\n• Your distributed systems background aligns with their challenges\n• Clear, low-commitment ask\n\nWant me to adjust the tone or try a different angle?' },
            { role: 'user', content: 'Make it shorter and more casual' },
            { role: 'assistant', content: 'Here\'s a shorter, more casual version:\n\n**Subject:** Your database architecture post\n\n---\n\nHi Alex,\n\nLoved your post on Notion\'s real-time collaboration architecture—especially the conflict resolution approach. Really elegant.\n\nI\'m a senior engineer at Datadog exploring new opportunities and saw the Core Product role. Would love to hear what you\'re working on if you have a few minutes.\n\nCheers,\n[Your name]\n\n---\n\nMuch tighter! Should I send this or make any other changes?' },
          ]}
        />

        <ConversationExample
          title="Start Outreach Sequence"
          description="Enroll contacts in multi-step email sequences"
          messages={[
            { role: 'user', content: 'Set up an outreach sequence for the engineering managers I found at Notion' },
            { role: 'assistant', content: 'I\'ll enroll the 4 Notion engineering managers in a networking sequence.\n\n**Sequence: Engineering Manager Outreach**\n• Step 1: Initial intro email (Day 0)\n• Step 2: Follow-up with value add (Day 4)\n• Step 3: Final soft check-in (Day 10)\n\n**Enrolled Contacts:**\n✅ Alex Kim - Step 1 draft ready\n✅ Sarah Martinez - Step 1 draft ready\n✅ James Chen - Step 1 draft ready\n✅ Emily Park - Step 1 draft ready\n\nAll drafts are personalized based on each contact\'s background. The sequence auto-pauses if anyone replies.\n\nWant to review the drafts before they go out?' },
            { role: 'user', content: 'Show me Alex\'s draft' },
            { role: 'assistant', content: '**Draft for Alex Kim - Step 1**\n\n**Subject:** Quick question about Notion\'s eng culture\n\n---\n\nHi Alex,\n\nI\'ve been following your writing about Notion\'s database architecture—the real-time sync approach is impressive at that scale.\n\nI\'m exploring senior engineering roles and Notion keeps coming up in my research. As someone who\'s been there 3 years, what\'s kept you engaged?\n\nWould love to hear your perspective if you have a few minutes.\n\nBest,\n[Your name]\n\n---\n\n**Sequence Status:**\n• Step 1: Pending review ← You are here\n• Step 2: Scheduled for Day 4\n• Step 3: Scheduled for Day 10\n\n**Actions:** Approve • Edit • Skip\n\nWhat would you like to do?' },
            { role: 'user', content: 'Approve it' },
            { role: 'assistant', content: '✅ Approved! Alex\'s email will be sent shortly.\n\n**Remaining Drafts to Review:**\n• Sarah Martinez - Step 1 pending\n• James Chen - Step 1 pending\n• Emily Park - Step 1 pending\n\nWant me to show the next draft or approve all remaining with their personalized content?' },
          ]}
        />

        <ConversationExample
          title="Check Sequence Status"
          description="Monitor your active outreach sequences and respond to replies"
          messages={[
            { role: 'user', content: 'How are my sequences doing?' },
            { role: 'assistant', content: 'Here\'s your sequence status:\n\n**Notion Engineering Managers**\n• Alex Kim - Step 2 sent yesterday, awaiting reply\n• Sarah Martinez - **Replied!** ✨ Sequence paused\n• James Chen - Step 1 sent 3 days ago, awaiting reply\n• Emily Park - Step 1 opened twice, no reply yet\n\n**Stripe Referral Outreach**\n• Mike Johnson - Step 3 (final) sent, no response\n• Anna Lee - Step 2 scheduled for tomorrow\n\n**Summary:**\n• 6 contacts in active sequences\n• 1 reply received (Sarah at Notion!)\n• 1 draft scheduled to send tomorrow\n\nSarah\'s reply looks positive—she suggested a call next week. Want me to show her message and help draft a response?' },
            { role: 'user', content: 'Yes, show me Sarah\'s reply' },
            { role: 'assistant', content: '**Sarah Martinez\'s Reply:**\n\n---\n\n"Hi! Thanks for reaching out. I actually remember your talk at the distributed systems meetup last year.\n\nI\'d be happy to chat about Notion and the Mobile team. How about Thursday afternoon? I have some time around 2-4pm PT.\n\nSarah"\n\n---\n\n**Suggested Response:**\n\nHi Sarah,\n\nThat\'s great you remember the meetup! Thursday works perfectly—how about 2:30pm PT?\n\nHappy to do video call or phone, whatever\'s easier for you.\n\nLooking forward to it,\n[Your name]\n\n---\n\nShould I send this response and add the meeting to your pipeline notes?' },
          ]}
        />

        <ConversationExample
          title="Weekly Planning"
          description="Create a structured job search plan"
          messages={[
            { role: 'user', content: 'help me plan this week - I can spend about 10 hours on job search' },
            { role: 'assistant', content: 'Here\'s your job search plan for this week (10 hours):\n\n**Monday (2 hours)**\n- Review and approve 3 pending email drafts\n- Research Anthropic before Thursday interview\n- Follow up with Stripe (5 days since last contact)\n\n**Tuesday (2 hours)**\n- Discover new jobs at tracked companies\n- Review 2 new Notion postings that match your profile\n- Track any interesting new companies\n\n**Wednesday (2 hours)**\n- Send new outreach to 2 engineering managers\n- Update applications with any responses\n- Prep talking points for Anthropic\n\n**Thursday (3 hours)**\n- Anthropic interview @ 2pm\n- Post-interview notes and follow-up thank you\n- Review pipeline and update statuses\n\n**Friday (1 hour)**\n- Weekly review - summarize progress\n- Plan adjustments for next week\n\nWant me to add any of these as reminders or help with any specific task?' },
          ]}
        />
      </div>

      {/* Tips Section */}
      <section className="mt-12">
        <div className="rounded-lg border border-border bg-surface p-6">
          <h3 className="font-medium text-primary mb-3">Getting the Best Results</h3>
          <ul className="space-y-3 text-base text-secondary">
            <li className="flex items-start gap-2">
              <span className="text-accent font-bold">1.</span>
              <span>
                <strong className="text-primary">Be specific:</strong> Instead of "find jobs",
                try "find senior engineering roles at AI companies in SF with remote options"
              </span>
            </li>
            <li className="flex items-start gap-2">
              <span className="text-accent font-bold">2.</span>
              <span>
                <strong className="text-primary">Add context:</strong> When drafting emails,
                mention specific details like "mention their recent product launch" or
                "keep it brief, they seem busy"
              </span>
            </li>
            <li className="flex items-start gap-2">
              <span className="text-accent font-bold">3.</span>
              <span>
                <strong className="text-primary">Ask follow-up questions:</strong> AI Assistants
                remember the conversation well, so you can say "tell me more about #2" or
                "draft an email to Alex instead"
              </span>
            </li>
            <li className="flex items-start gap-2">
              <span className="text-accent font-bold">4.</span>
              <span>
                <strong className="text-primary">Use workflows:</strong> Tell your AI to follow a workflow so 
                it can go from finding a company, tracking it, adding all job and contact matches to your pipeline,
                draft & send messages, then submit applications for you
              </span>
            </li>
          </ul>
        </div>
      </section>
    </div>
  );
}

function ConversationExample({
  title,
  description,
  messages,
}: {
  title: string;
  description: string;
  messages: { role: 'user' | 'assistant'; content: string }[];
}) {
  return (
    <div>
      <h2 className="text-xl font-semibold text-primary mb-1">{title}</h2>
      <p className="text-base text-secondary mb-4">{description}</p>

      <div className="rounded-lg border border-border bg-surface overflow-hidden">
        <div className="px-4 py-3 bg-elevated border-b border-border flex items-center gap-2">
          <MessageSquare className="h-4 w-4 text-muted" />
          <span className="text-sm font-medium text-secondary">AI Assistant</span>
        </div>
        <div className="p-4 space-y-4">
          {messages.map((message, index) => (
            <ChatBubble key={index} type={message.role}>
              {message.content}
            </ChatBubble>
          ))}
        </div>
      </div>
    </div>
  );
}

function ChatBubble({
  type,
  children,
}: {
  type: 'user' | 'assistant';
  children: string;
}) {
  return (
    <div className={`flex gap-3 ${type === 'user' ? 'justify-end' : 'justify-start'}`}>
      {type === 'assistant' && (
        <div className="w-8 h-8 rounded-full bg-accent/10 flex items-center justify-center shrink-0">
          <MessageSquare className="h-4 w-4 text-accent" />
        </div>
      )}
      <div
        className={`max-w-[85%] rounded-lg px-4 py-3 text-sm ${
          type === 'user'
            ? 'bg-accent text-white'
            : 'bg-elevated text-primary'
        }`}
      >
        <div className="whitespace-pre-wrap">{formatMessage(children)}</div>
      </div>
      {type === 'user' && (
        <div className="w-8 h-8 rounded-full bg-surface border border-border flex items-center justify-center shrink-0">
          <User className="h-4 w-4 text-secondary" />
        </div>
      )}
    </div>
  );
}

// Simple markdown-like formatting for bold text
function formatMessage(text: string): React.ReactNode {
  const parts = text.split(/(\*\*[^*]+\*\*)/g);
  return parts.map((part, index) => {
    if (part.startsWith('**') && part.endsWith('**')) {
      return (
        <strong key={index} className="font-semibold">
          {part.slice(2, -2)}
        </strong>
      );
    }
    return part;
  });
}
