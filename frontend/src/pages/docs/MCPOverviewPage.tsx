import { motion } from 'framer-motion';
import { Link } from 'react-router-dom';
import {
  Building2,
  Briefcase,
  Mail,
  FileCheck,
  Zap,
  ArrowRight,
  Bot,
  Wrench,
  FileText,
  Sparkles,
  CheckCircle2,
} from 'lucide-react';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui';

const fade = {
  hidden: { opacity: 0, y: 12 },
  show: (i: number) => ({ opacity: 1, y: 0, transition: { delay: i * 0.08, duration: 0.4 } }),
};

const CAPABILITIES = [
  {
    icon: Building2,
    title: 'Research companies',
    description: 'Deep-dive any company — funding, culture, tech stack, recent news. Get a full report saved to your dashboard.',
  },
  {
    icon: Briefcase,
    title: 'Find & track jobs',
    description: 'Discover open roles at target companies, track applications through your pipeline, and stay on top of deadlines.',
  },
  {
    icon: Mail,
    title: 'Draft & send outreach',
    description: 'Personalized cold emails, multi-step follow-up sequences, and replies — all from your Gmail, with your approval.',
  },
  {
    icon: FileCheck,
    title: 'Tailor resumes & cover letters',
    description: 'Generate job-specific resumes and cover letters that highlight your most relevant experience.',
  },
  {
    icon: Zap,
    title: 'Auto-apply to jobs',
    description: 'Open an application, fill every field, attach your resume — then you review and submit with one click.',
  },
  {
    icon: Sparkles,
    title: 'Daily routine',
    description: 'Ask "What should I focus on today?" and get a prioritized action plan based on your pipeline.',
  },
];

const HOW_IT_CONNECTS = [
  {
    icon: Bot,
    label: 'Skills + Tools',
    platform: 'Claude',
    headline: 'Claude knows what to do and how to do it',
    description: 'Skills teach Claude entire workflows — when to call which tools, in what order, and what to do with the results. Ask "research Stripe" and Claude handles every step automatically: find the company, pull funding data, check news, generate a report, and save it.',
    analogy: 'Like hiring an assistant with a playbook for every task and every tool at their fingertips.',
    cta: { label: 'Browse Skills', path: '/docs/ai-agent/skills' },
    recommended: true,
  },
  {
    icon: Wrench,
    label: 'Tools Only',
    platform: 'ChatGPT',
    headline: '50+ tools your AI can call directly',
    description: 'MCP (Model Context Protocol) gives your AI assistant direct access to Melting. It can search companies, track jobs, send emails, and more. Your AI picks the right tools as you chat — you just need to guide the conversation.',
    analogy: 'Like giving your AI a Swiss army knife and letting it figure out which tool to use.',
    cta: { label: 'View Tools', path: '/docs/ai-agent/tools' },
    recommended: false,
  },
  {
    icon: FileText,
    label: 'Prompts',
    platform: 'Any AI assistant',
    headline: 'Pre-built workflow templates',
    description: 'Prompts are step-by-step templates for common workflows like reviewing applications or building your profile. Copy them into any AI assistant — no MCP setup required.',
    analogy: 'Like recipe cards your AI follows step by step.',
    cta: { label: 'View Prompts', path: '/docs/ai-agent/workflows' },
    recommended: false,
  },
];

export function MCPOverviewPage() {
  return (
    <div className="space-y-16">
      {/* Hero */}
      <motion.div variants={fade} initial="hidden" animate="show" custom={0} className="space-y-5">
        <Badge variant="secondary" className="text-primary border-primary/30 bg-primary/20">Beta</Badge>
        <h1 className="text-4xl font-bold tracking-tight text-foreground" style={{ fontFamily: "'Syne', sans-serif" }}>
          Your AI Job Search Agent
        </h1>
        <p className="text-lg text-muted-foreground leading-relaxed max-w-2xl">
          Connect your AI assistant to Melting and it becomes your personal job search agent.
          It can research companies, find jobs, write outreach, tailor your resume, and even fill out
          applications — all through natural conversation.
        </p>
        <p className="text-base text-muted-foreground max-w-2xl">
          Works with <strong className="text-foreground">Claude</strong> and <strong className="text-foreground">ChatGPT</strong>. Setup takes about 5 minutes.
        </p>
        <div className="flex gap-3 pt-2">
          <Button asChild>
            <Link to="/docs/ai-agent/getting-started">
              Get Started <ArrowRight className="w-4 h-4 ml-1" />
            </Link>
          </Button>
          <Button variant="outline" asChild>
            <Link to="/docs/ai-agent/skills">Browse Skills</Link>
          </Button>
        </div>
      </motion.div>

      {/* What Can It Do? */}
      <motion.div variants={fade} initial="hidden" animate="show" custom={1}>
        <h2 className="text-2xl font-bold text-foreground mb-2" style={{ fontFamily: "'Syne', sans-serif" }}>
          What can it do?
        </h2>
        <p className="text-muted-foreground mb-6">
          Everything you need to run a job search, handled by your AI.
        </p>
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {CAPABILITIES.map((cap, i) => (
            <motion.div
              key={cap.title}
              variants={fade}
              initial="hidden"
              animate="show"
              custom={2 + i * 0.5}
              className="rounded-xl border border-border bg-card/40 p-5 space-y-3 hover:border-primary/30 transition-colors"
            >
              <div className="flex items-center gap-3">
                <div className="w-9 h-9 rounded-lg bg-primary/20 flex items-center justify-center">
                  <cap.icon className="w-4 h-4 text-primary" />
                </div>
                <h3 className="font-semibold text-foreground">{cap.title}</h3>
              </div>
              <p className="text-sm text-muted-foreground leading-relaxed">{cap.description}</p>
            </motion.div>
          ))}
        </div>
      </motion.div>

      {/* How It Connects */}
      <motion.div variants={fade} initial="hidden" animate="show" custom={5}>
        <h2 className="text-2xl font-bold text-foreground mb-2" style={{ fontFamily: "'Syne', sans-serif" }}>
          How it connects to your AI
        </h2>
        <p className="text-muted-foreground mb-6">
          The experience depends on which AI you use. Claude with Skills gives the most hands-off experience.
        </p>
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
          {HOW_IT_CONNECTS.map((method) => (
            <div
              key={method.label}
              className={`rounded-xl border p-6 space-y-4 ${
                method.recommended
                  ? 'border-primary/40 bg-primary/10'
                  : 'border-border bg-card/40'
              }`}
            >
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-3">
                  <div className={`w-9 h-9 rounded-lg flex items-center justify-center ${
                    method.recommended ? 'bg-primary/20' : 'bg-primary/20'
                  }`}>
                    <method.icon className="w-4 h-4 text-primary" />
                  </div>
                  <div>
                    <h3 className="font-semibold text-foreground">{method.label}</h3>
                    <p className="text-xs text-muted-foreground">{method.platform}</p>
                  </div>
                </div>
                {method.recommended && (
                  <Badge className="bg-primary/20 text-primary border-primary/30 text-[10px]">
                    Recommended
                  </Badge>
                )}
              </div>
              <p className="text-sm font-medium text-foreground">{method.headline}</p>
              <p className="text-sm text-muted-foreground leading-relaxed">{method.description}</p>
              <p className="text-xs text-muted-foreground italic">{method.analogy}</p>
              <Link
                to={method.cta.path}
                className="inline-flex items-center gap-1 text-sm text-primary hover:underline"
              >
                {method.cta.label}
                <ArrowRight className="h-3 w-3" />
              </Link>
            </div>
          ))}
        </div>
      </motion.div>

      {/* How It Works */}
      <motion.div variants={fade} initial="hidden" animate="show" custom={6}>
        <h2 className="text-2xl font-bold text-foreground mb-6" style={{ fontFamily: "'Syne', sans-serif" }}>
          How it works
        </h2>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
          {[
            {
              step: '1',
              title: 'Connect your AI assistant',
              description: 'Add Melting as a connector in Claude or ChatGPT. Takes about 5 minutes — no code required.',
            },
            {
              step: '2',
              title: 'Your AI gets full context',
              description: 'It can see your tracked companies, jobs, contacts, emails, and pipeline — so its advice is always relevant to you.',
            },
            {
              step: '3',
              title: 'Just talk to it',
              description: 'Ask naturally: "Research Stripe", "Find me ML jobs", "Draft an email to Sarah." Your AI handles the rest.',
            },
          ].map((item) => (
            <div key={item.step} className="flex gap-4">
              <div className="flex items-center justify-center w-8 h-8 rounded-full bg-primary/20 text-primary text-sm font-bold shrink-0">
                {item.step}
              </div>
              <div>
                <h3 className="font-semibold text-foreground mb-1">{item.title}</h3>
                <p className="text-sm text-muted-foreground leading-relaxed">{item.description}</p>
              </div>
            </div>
          ))}
        </div>
      </motion.div>

      {/* Example Conversation */}
      <motion.div variants={fade} initial="hidden" animate="show" custom={7}>
        <h2 className="text-2xl font-bold text-foreground mb-6" style={{ fontFamily: "'Syne', sans-serif" }}>
          See it in action
        </h2>
        <div className="rounded-xl border border-border bg-card/40 overflow-hidden">
          <div className="px-4 py-3 bg-secondary/50 border-b border-border">
            <span className="text-sm font-medium text-muted-foreground">AI Assistant</span>
          </div>
          <div className="p-4 space-y-4">
            <ChatBubble type="user">
              What should I focus on today for my job search?
            </ChatBubble>
            <ChatBubble type="assistant">
              Looking at your pipeline and recent activity...{'\n\n'}
              <strong>Priority Actions:</strong>{'\n'}
              1. <strong>Follow up with Stripe</strong> - Sarah hasn't replied in 5 days{'\n'}
              2. <strong>Review Linear job</strong> - Deadline tomorrow{'\n'}
              3. <strong>New signal: Notion</strong> - 3 senior eng roles posted{'\n\n'}
              Want me to help draft that follow-up to Sarah?
            </ChatBubble>
            <ChatBubble type="user">
              Yes, draft a friendly follow-up
            </ChatBubble>
            <ChatBubble type="assistant">
              I've drafted a follow-up email for Sarah. Here's what I have...
            </ChatBubble>
          </div>
        </div>
        <div className="mt-4 text-center">
          <Link
            to="/docs/ai-agent/examples"
            className="text-sm text-primary hover:underline inline-flex items-center gap-1"
          >
            See more examples
            <ArrowRight className="h-3 w-3" />
          </Link>
        </div>
      </motion.div>

      {/* What You Get */}
      <motion.div variants={fade} initial="hidden" animate="show" custom={8}>
        <div className="rounded-xl border border-border bg-card/40 p-6">
          <h3 className="font-semibold text-foreground mb-4">What you get</h3>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            {[
              '50+ AI tools for job searching',
              'Works with Claude and ChatGPT',
              'Auto-apply via Chrome extension',
              'AI-tailored resumes and cover letters',
              'Email outreach with Gmail integration',
              'Market signals (funding, hiring, news)',
              'You approve everything before it happens',
              'All your data in one dashboard',
            ].map((item) => (
              <div key={item} className="flex items-center gap-2 text-sm text-muted-foreground">
                <CheckCircle2 className="h-4 w-4 text-primary shrink-0" />
                <span>{item}</span>
              </div>
            ))}
          </div>
        </div>
      </motion.div>

      {/* CTA */}
      <motion.div variants={fade} initial="hidden" animate="show" custom={9}>
        <div className="rounded-xl border border-primary/30 bg-primary/10 p-6">
          <h2 className="text-lg font-semibold text-foreground mb-2">Ready to get started?</h2>
          <p className="text-muted-foreground leading-relaxed mb-4">
            Set up in about 5 minutes. You'll need a Claude or ChatGPT subscription
            and a Melting account.
          </p>
          <Button asChild>
            <Link to="/docs/ai-agent/getting-started">
              Start Setup
              <ArrowRight className="h-4 w-4 ml-2" />
            </Link>
          </Button>
        </div>
      </motion.div>
    </div>
  );
}

function ChatBubble({
  type,
  children,
}: {
  type: 'user' | 'assistant';
  children: React.ReactNode;
}) {
  return (
    <div className={`flex ${type === 'user' ? 'justify-end' : 'justify-start'}`}>
      <div
        className={`max-w-[85%] rounded-2xl px-4 py-3 text-sm whitespace-pre-wrap ${
          type === 'user'
            ? 'bg-primary text-primary-foreground rounded-br-md'
            : 'bg-card/80 border border-border text-foreground rounded-bl-md'
        }`}
      >
        {children}
      </div>
    </div>
  );
}
