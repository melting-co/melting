import { motion } from 'framer-motion';
import { CONVERSATION_EXAMPLES } from '@/lib/mcp-content';
import { Bot, User, ChevronLeft, ChevronRight } from 'lucide-react';
import { useState } from 'react';

const fade = {
  hidden: { opacity: 0, y: 12 },
  show: (i: number) => ({ opacity: 1, y: 0, transition: { delay: i * 0.08, duration: 0.4 } }),
};

const CONTENT_BASE_URL = 'https://storage.googleapis.com/melting-io-content';

const DAILY_ROUTINE_SCREENSHOTS = [
  {
    src: `${CONTENT_BASE_URL}/images/screenshots/daily-routine-1.png`,
    caption: 'Start your day with "lets start my day w melting" — the AI scans for hiring signals and shows your status',
  },
  {
    src: `${CONTENT_BASE_URL}/images/screenshots/daily-routine-2.png`,
    caption: 'The AI discovers jobs at your tracked companies and reviews outreach drafts',
  },
  {
    src: `${CONTENT_BASE_URL}/images/screenshots/daily-routine-3.png`,
    caption: 'Get a daily summary with your top priorities and action items',
  },
];

export function MCPExamplesPage() {
  const [currentScreenshot, setCurrentScreenshot] = useState(0);

  const nextScreenshot = () => {
    setCurrentScreenshot((prev) => (prev + 1) % DAILY_ROUTINE_SCREENSHOTS.length);
  };

  const prevScreenshot = () => {
    setCurrentScreenshot((prev) => (prev - 1 + DAILY_ROUTINE_SCREENSHOTS.length) % DAILY_ROUTINE_SCREENSHOTS.length);
  };

  return (
    <div className="space-y-12">
      <motion.div variants={fade} initial="hidden" animate="show" custom={0} className="space-y-4">
        <h1 className="text-4xl font-bold tracking-tight text-foreground" style={{ fontFamily: "'Syne', sans-serif" }}>
          Examples
        </h1>
        <p className="text-lg text-muted-foreground leading-relaxed max-w-2xl">
          Real conversation examples showing what you can do with Melting + your AI assistant.
        </p>
      </motion.div>

      {/* Daily Routine Feature Section */}
      <motion.div variants={fade} initial="hidden" animate="show" custom={0.5} className="space-y-6">
        <div>
          <h2 className="text-2xl font-bold text-foreground" style={{ fontFamily: "'Syne', sans-serif" }}>
            Daily Routine Workflow
          </h2>
          <p className="text-muted-foreground mt-2">
            Just say <span className="font-mono bg-secondary px-2 py-0.5 rounded">"start my day"</span> and watch the AI handle your entire morning job search.
          </p>
        </div>

        {/* Screenshot Carousel */}
        <div className="rounded-xl border border-border bg-card/40 overflow-hidden">
          <div className="relative">
            <img
              src={DAILY_ROUTINE_SCREENSHOTS[currentScreenshot]!.src}
              alt={`Daily routine screenshot ${currentScreenshot + 1}`}
              className="w-full h-auto"
            />
            {/* Navigation arrows */}
            <button
              onClick={prevScreenshot}
              className="absolute left-2 top-1/2 -translate-y-1/2 p-2 rounded-full bg-background/80 hover:bg-background border border-border shadow-sm transition-colors"
              aria-label="Previous screenshot"
            >
              <ChevronLeft className="w-5 h-5" />
            </button>
            <button
              onClick={nextScreenshot}
              className="absolute right-2 top-1/2 -translate-y-1/2 p-2 rounded-full bg-background/80 hover:bg-background border border-border shadow-sm transition-colors"
              aria-label="Next screenshot"
            >
              <ChevronRight className="w-5 h-5" />
            </button>
          </div>
          <div className="p-4 border-t border-border bg-card/60">
            <p className="text-sm text-muted-foreground text-center">
              {DAILY_ROUTINE_SCREENSHOTS[currentScreenshot]!.caption}
            </p>
            {/* Dots indicator */}
            <div className="flex justify-center gap-2 mt-3">
              {DAILY_ROUTINE_SCREENSHOTS.map((_, idx) => (
                <button
                  key={idx}
                  onClick={() => setCurrentScreenshot(idx)}
                  className={`w-2 h-2 rounded-full transition-colors ${
                    idx === currentScreenshot ? 'bg-primary' : 'bg-muted-foreground/30'
                  }`}
                  aria-label={`Go to screenshot ${idx + 1}`}
                />
              ))}
            </div>
          </div>
        </div>

        {/* What it does */}
        <div className="rounded-xl border border-border bg-card/60 p-5">
          <h3 className="font-semibold text-foreground mb-3">What the daily routine does:</h3>
          <ul className="space-y-2 text-muted-foreground text-sm">
            <li className="flex items-start gap-2">
              <span className="text-primary font-bold">1.</span>
              <span>Scans for new hiring signals and funding news</span>
            </li>
            <li className="flex items-start gap-2">
              <span className="text-primary font-bold">2.</span>
              <span>Reviews pending signals and adds relevant companies to your pipeline</span>
            </li>
            <li className="flex items-start gap-2">
              <span className="text-primary font-bold">3.</span>
              <span>Discovers new jobs at your tracked companies</span>
            </li>
            <li className="flex items-start gap-2">
              <span className="text-primary font-bold">4.</span>
              <span>Reviews and refines your outreach drafts</span>
            </li>
            <li className="flex items-start gap-2">
              <span className="text-primary font-bold">5.</span>
              <span>Gives you a summary with top priorities for the day</span>
            </li>
          </ul>
        </div>
      </motion.div>

      {/* Examples */}
      <div className="space-y-10">
        {CONVERSATION_EXAMPLES.map((example, index) => (
          <motion.div key={index} variants={fade} initial="hidden" animate="show" custom={1 + index} className="space-y-4">
            <div>
              <h2 className="text-xl font-bold text-foreground" style={{ fontFamily: "'Syne', sans-serif" }}>{example.title}</h2>
              <p className="text-sm text-muted-foreground">{example.description}</p>
            </div>
            <div className="rounded-xl border border-border bg-card/40 p-5 space-y-4">
              <div className="flex items-center gap-2 pb-3 border-b border-border">
                <Bot className="w-4 h-4 text-muted-foreground" />
                <span className="text-sm text-muted-foreground">AI Assistant</span>
              </div>
              <div className="space-y-4">
                {example.messages.map((msg, j) => (
                  <MessageBubble key={j} role={msg.role} content={msg.content} />
                ))}
              </div>
            </div>
          </motion.div>
        ))}

        {/* Additional Examples */}
        <motion.div variants={fade} initial="hidden" animate="show" custom={10} className="space-y-4">
          <div>
            <h2 className="text-xl font-bold text-foreground" style={{ fontFamily: "'Syne', sans-serif" }}>Company Research</h2>
            <p className="text-sm text-muted-foreground">Deep dive into a target company</p>
          </div>
          <div className="rounded-xl border border-border bg-card/40 p-5 space-y-4">
            <div className="flex items-center gap-2 pb-3 border-b border-border">
              <Bot className="w-4 h-4 text-muted-foreground" />
              <span className="text-sm text-muted-foreground">AI Assistant</span>
            </div>
            <div className="space-y-4">
              <MessageBubble role="user" content="Tell me about Anthropic - their culture, tech stack, and any recent news" />
              <MessageBubble role="assistant" content={`Here's what I found about **Anthropic**:

**Overview**
- AI safety company, founded 2021 by ex-OpenAI researchers
- ~500 employees, SF-based with remote options
- Last raised $4B Series C (March 2024)

**Culture**
- Research-driven, emphasis on AI safety
- Collaborative, low-ego environment
- Strong focus on technical excellence

**Tech Stack**
- Python, JAX, distributed computing
- Large-scale ML infrastructure
- Custom training frameworks

**Recent News**
- Launched Claude 3.5 Sonnet (Oct 2024)
- Partnership with Amazon Web Services
- Opened new office in London`} />
            </div>
          </div>
        </motion.div>

        <motion.div variants={fade} initial="hidden" animate="show" custom={11} className="space-y-4">
          <div>
            <h2 className="text-xl font-bold text-foreground" style={{ fontFamily: "'Syne', sans-serif" }}>Outreach Sequence</h2>
            <p className="text-sm text-muted-foreground">Draft and manage multi-step email outreach</p>
          </div>
          <div className="rounded-xl border border-border bg-card/40 p-5 space-y-4">
            <div className="flex items-center gap-2 pb-3 border-b border-border">
              <Bot className="w-4 h-4 text-muted-foreground" />
              <span className="text-sm text-muted-foreground">AI Assistant</span>
            </div>
            <div className="space-y-4">
              <MessageBubble role="user" content="Help me reach out to the engineering hiring manager at Vercel" />
              <MessageBubble role="assistant" content={`I found **Mike Chen** (Engineering Manager) at Vercel. Here's a draft:

**Subject:** Quick question about your infra team

Hi Mike,

I noticed Vercel recently shipped Edge Functions v2 — congrats on the launch. I've been working on similar edge compute problems at my current role and would love to chat about the challenges your team is tackling.

Would you have 15 minutes this week?

Best,
[Your name]

---

**Pending Drafts (2)**
- Mike at Vercel (Step 2 follow-up)
- Alex at Supabase (Initial outreach)

Want me to help with any of these?`} />
            </div>
          </div>
        </motion.div>

        <motion.div variants={fade} initial="hidden" animate="show" custom={12} className="space-y-4">
          <div>
            <h2 className="text-xl font-bold text-foreground" style={{ fontFamily: "'Syne', sans-serif" }}>Job Application</h2>
            <p className="text-sm text-muted-foreground">Track and apply to a specific role</p>
          </div>
          <div className="rounded-xl border border-border bg-card/40 p-5 space-y-4">
            <div className="flex items-center gap-2 pb-3 border-b border-border">
              <Bot className="w-4 h-4 text-muted-foreground" />
              <span className="text-sm text-muted-foreground">AI Assistant</span>
            </div>
            <div className="space-y-4">
              <MessageBubble role="user" content="Find senior frontend roles at Linear and apply to the best match" />
              <MessageBubble role="assistant" content={`I found **3 roles** at Linear:

1. **Senior Frontend Engineer** — NYC/Remote — $180-220k
2. **Staff Frontend Engineer** — SF — $200-260k
3. **Frontend Engineer, Design Systems** — Remote — $160-200k

Based on your profile, #1 is the best match. I've added it to your pipeline.

Shall I auto-apply? I'll fill out the application and pause for your review before submitting.`} />
            </div>
          </div>
        </motion.div>
      </div>

      {/* Tips Section */}
      <motion.div variants={fade} initial="hidden" animate="show" custom={13}>
        <div className="rounded-xl border border-border bg-card/60 p-6">
          <h3 className="font-semibold text-foreground mb-4">Getting the Best Results</h3>
          <ul className="space-y-3 text-muted-foreground">
            <li className="flex items-start gap-2">
              <span className="text-primary font-bold">1.</span>
              <span>
                <strong className="text-foreground">Be specific:</strong> Instead of "find jobs",
                try "find senior engineering roles at AI companies in SF with remote options"
              </span>
            </li>
            <li className="flex items-start gap-2">
              <span className="text-primary font-bold">2.</span>
              <span>
                <strong className="text-foreground">Add context:</strong> When drafting emails,
                mention specific details like "mention their recent product launch" or
                "keep it brief, they seem busy"
              </span>
            </li>
            <li className="flex items-start gap-2">
              <span className="text-primary font-bold">3.</span>
              <span>
                <strong className="text-foreground">Ask follow-up questions:</strong> AI Assistants
                remember the conversation well, so you can say "tell me more about #2" or
                "draft an email to Alex instead"
              </span>
            </li>
            <li className="flex items-start gap-2">
              <span className="text-primary font-bold">4.</span>
              <span>
                <strong className="text-foreground">Use workflows:</strong> Tell your AI to follow a workflow so
                it can go from finding a company, tracking it, adding all job and contact matches to your pipeline,
                draft & send messages, then submit applications for you
              </span>
            </li>
          </ul>
        </div>
      </motion.div>
    </div>
  );
}

function MessageBubble({ role, content }: { role: 'user' | 'assistant'; content: string }) {
  if (role === 'user') {
    return (
      <div className="flex justify-end gap-3">
        <div className="bg-primary text-primary-foreground rounded-2xl rounded-br-md px-4 py-3 max-w-md">
          <p className="text-sm">{content}</p>
        </div>
        <div className="w-8 h-8 rounded-full bg-secondary flex items-center justify-center flex-shrink-0">
          <User className="w-4 h-4 text-muted-foreground" />
        </div>
      </div>
    );
  }

  return (
    <div className="flex gap-3">
      <div className="w-8 h-8 rounded-full bg-secondary flex items-center justify-center flex-shrink-0">
        <Bot className="w-4 h-4 text-muted-foreground" />
      </div>
      <div className="bg-card/80 border border-border rounded-2xl rounded-bl-md px-4 py-3 max-w-lg">
        <div
          className="text-sm text-muted-foreground whitespace-pre-line leading-relaxed"
          dangerouslySetInnerHTML={{
            __html: content.replace(/\*\*(.*?)\*\*/g, '<span class="text-foreground font-semibold">$1</span>').replace(/---/g, '<hr class="my-3 border-border" />')
          }}
        />
      </div>
    </div>
  );
}
