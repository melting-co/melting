import { motion } from 'framer-motion';
import { Link } from 'react-router-dom';
import {
  Building2,
  Briefcase,
  Users,
  Mail,
  User,
  ListOrdered,
  TrendingUp,
  ArrowRight,
  Zap,
  FileText,
  FileCheck,
  Shield,
  Monitor,
  Brain,
} from 'lucide-react';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui';
import { TOOL_CATEGORIES } from '@/lib/mcp-content';

const fade = {
  hidden: { opacity: 0, y: 12 },
  show: (i: number) => ({ opacity: 1, y: 0, transition: { delay: i * 0.08, duration: 0.4 } }),
};

const CATEGORY_ICONS = {
  companies: Building2,
  jobs: Briefcase,
  contacts: Users,
  outreach: Mail,
  sequences: ListOrdered,
  signals: TrendingUp,
  profile: User,
  application: Zap,
  cover_letter: FileText,
  resume: FileCheck,
};

export function MCPOverviewPage() {
  return (
    <div className="space-y-12">
      {/* Hero */}
      <motion.div variants={fade} initial="hidden" animate="show" custom={0} className="space-y-4">
        <Badge variant="secondary" className="text-primary border-primary/20 bg-primary/10">Beta</Badge>
        <h1 className="text-4xl font-bold tracking-tight text-foreground" style={{ fontFamily: "'Syne', sans-serif" }}>
          LLMs + Melting
        </h1>
        <p className="text-lg text-muted-foreground leading-relaxed max-w-2xl">
          Connect your LLM of choice (ChatGPT, Claude, Gemini) to your Melting account and supercharge your job search
          with conversational AI. Research companies, track applications, draft outreach,
          and get personalized recommendations—all through natural conversation. Now with{' '}
          <Link to="/docs/mcp/auto-apply" className="text-primary hover:underline">
            Auto-Apply
          </Link>!
        </p>
        <div className="flex gap-3 pt-2">
          <Button asChild>
            <Link to="/docs/mcp/getting-started">
              Get Started <ArrowRight className="w-4 h-4 ml-1" />
            </Link>
          </Button>
          <Button variant="outline" asChild>
            <Link to="/docs/mcp/setup">View Setup Guide</Link>
          </Button>
        </div>
      </motion.div>

      {/* What is MCP */}
      <motion.div variants={fade} initial="hidden" animate="show" custom={1}>
        <h2 className="text-2xl font-bold text-foreground mb-4" style={{ fontFamily: "'Syne', sans-serif" }}>
          What is MCP?
        </h2>
        <div className="rounded-xl border border-border bg-card/60 p-6 space-y-4">
          <p className="text-muted-foreground leading-relaxed">
            <span className="text-foreground font-semibold">Model Context Protocol (MCP)</span> is an open
            standard that allows AI assistants to securely connect to external tools and data
            sources. Think of it as giving your LLM superpowers—instead of just chatting, now it
            can actually do things for you!
          </p>
          <p className="text-muted-foreground leading-relaxed">
            When you connect Melting via MCP, your LLM can access your job search data, research
            companies, track applications, draft + send personalized emails, and more. It's like having
            a job search assistant that knows your entire pipeline.
          </p>
        </div>
      </motion.div>

      {/* Key Benefits */}
      <motion.div variants={fade} initial="hidden" animate="show" custom={2}>
        <h2 className="text-2xl font-bold text-foreground mb-6" style={{ fontFamily: "'Syne', sans-serif" }}>
          Why Connect to an LLM?
        </h2>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {[
            { icon: Monitor, title: "Natural Conversation", desc: "Just talk to an LLM. No need to navigate menus or remember commands." },
            { icon: Zap, title: "Instant Actions", desc: "Your AI assistant can track companies, update your pipeline, and draft emails directly." },
            { icon: Brain, title: "Full Context", desc: "Your LLM sees your entire pipeline—companies, jobs, contacts, emails—and gives contextual advice." },
            { icon: Shield, title: "Your Subscription", desc: "Uses your existing Claude, ChatGPT, or Gemini subscription. No extra AI cost from Melting." },
          ].map((card, i) => (
            <motion.div
              key={card.title}
              variants={fade}
              initial="hidden"
              animate="show"
              custom={3 + i}
              className="rounded-xl border border-border bg-card/40 p-5 space-y-2 hover:border-primary/30 transition-colors"
            >
              <div className="flex items-center gap-3">
                <div className="w-9 h-9 rounded-lg bg-primary/10 flex items-center justify-center">
                  <card.icon className="w-4.5 h-4.5 text-primary" />
                </div>
                <h3 className="font-semibold text-foreground">{card.title}</h3>
              </div>
              <p className="text-sm text-muted-foreground leading-relaxed">{card.desc}</p>
            </motion.div>
          ))}
        </div>
      </motion.div>

      {/* Tool Categories */}
      <motion.div variants={fade} initial="hidden" animate="show" custom={7}>
        <div className="flex items-center justify-between mb-6">
          <h2 className="text-2xl font-bold text-foreground" style={{ fontFamily: "'Syne', sans-serif" }}>Available Tools</h2>
          <Link
            to="/docs/mcp/tools"
            className="text-sm text-primary hover:underline flex items-center gap-1"
          >
            View all tools
            <ArrowRight className="h-3 w-3" />
          </Link>
        </div>
        <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-4">
          {Object.entries(TOOL_CATEGORIES).map(([key, category]) => {
            const Icon = CATEGORY_ICONS[key as keyof typeof CATEGORY_ICONS];
            return (
              <Link
                key={key}
                to="/docs/mcp/tools"
                className="rounded-xl border border-border bg-card/40 p-4 hover:border-primary/30 transition-colors group"
              >
                <div className="flex items-start gap-3">
                  <div className="w-9 h-9 rounded-lg bg-primary/10 flex items-center justify-center">
                    <Icon className="h-4 w-4 text-primary" />
                  </div>
                  <div>
                    <h3 className="font-medium text-foreground group-hover:text-primary transition-colors">
                      {category.name}
                    </h3>
                    <p className="text-sm text-muted-foreground mt-1">{category.description}</p>
                  </div>
                </div>
              </Link>
            );
          })}
        </div>
      </motion.div>

      {/* Workflows */}
      <motion.div variants={fade} initial="hidden" animate="show" custom={8}>
        <div className="flex items-center justify-between mb-6">
          <h2 className="text-2xl font-bold text-foreground" style={{ fontFamily: "'Syne', sans-serif" }}>Workflow Commands</h2>
          <Link
            to="/docs/mcp/workflows"
            className="text-sm text-primary hover:underline flex items-center gap-1"
          >
            View all workflows
            <ArrowRight className="h-3 w-3" />
          </Link>
        </div>
        <p className="text-muted-foreground leading-relaxed mb-4">
          Ask your AI assistant naturally to trigger guided workflows.
        </p>
        <div className="flex flex-wrap gap-2">
          {['Review Applications', 'Hunt Company', 'Discover Jobs', 'Review Outreach', 'Review Signals', 'Build Profile'].map((name) => (
            <Link
              key={name}
              to="/docs/mcp/workflows"
              className="px-3 py-1.5 rounded-full text-sm bg-card/40 border border-border hover:border-primary/30 text-muted-foreground hover:text-primary transition-colors"
            >
              {name}
            </Link>
          ))}
        </div>
      </motion.div>

      {/* Example Conversation */}
      <motion.div variants={fade} initial="hidden" animate="show" custom={9}>
        <h2 className="text-2xl font-bold text-foreground mb-6" style={{ fontFamily: "'Syne', sans-serif" }}>Example Conversation</h2>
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
            to="/docs/mcp/examples"
            className="text-sm text-primary hover:underline inline-flex items-center gap-1"
          >
            See more examples
            <ArrowRight className="h-3 w-3" />
          </Link>
        </div>
      </motion.div>

      {/* Quick Start */}
      <motion.div variants={fade} initial="hidden" animate="show" custom={10}>
        <div className="rounded-xl border border-primary/30 bg-primary/5 p-6">
          <h2 className="text-lg font-semibold text-foreground mb-2">Ready to get started?</h2>
          <p className="text-muted-foreground leading-relaxed mb-4">
            Set up the LLM + Melting integration in about 5 minutes. You'll need Claude Pro, ChatGPT Plus, or Google AI Pro account
            and a Melting account.
          </p>
          <Button asChild>
            <Link to="/docs/mcp/getting-started">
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
