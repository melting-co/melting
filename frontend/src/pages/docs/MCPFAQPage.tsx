import { useState } from 'react';
import { motion } from 'framer-motion';
import { Link } from 'react-router-dom';
import { ChevronDown } from 'lucide-react';
import { FAQ_ITEMS } from '@/lib/mcp-content';
import { cn } from '@/lib/utils';

const fade = {
  hidden: { opacity: 0, y: 12 },
  show: (i: number) => ({ opacity: 1, y: 0, transition: { delay: i * 0.08, duration: 0.4 } }),
};

const additionalFaqs = [
  {
    q: "How do I know which tools my AI assistant is using?",
    a: "Your AI assistant will sometimes mention which tool it's using, but often it just responds naturally. You can ask 'what tools did you use for that?' if you're curious. The tools are designed to be invisible—you interact in natural language and the assistant handles the technical details."
  },
  {
    q: "Can my AI assistant create job applications for me?",
    a: "Your AI assistant can help you prepare applications—researching companies, drafting cover letters, and identifying relevant talking points from your experience. However, auto-submitting applications is not supported yet, but will be very soon!"
  },
  {
    q: "Does my AI assistant remember previous conversations?",
    a: "Within a single conversation, your AI assistant remembers everything discussed. However, each new conversation starts fresh. That's why it's valuable to have your assistant pull your data from Melting—your tracked companies, jobs, and contacts persist between conversations even though the chat context doesn't."
  },
  {
    q: "Which AI platforms support Melting MCP?",
    a: "Melting MCP works with Claude (Desktop, Web, and Claude Code), ChatGPT (with Developer Mode enabled), and Gemini (with Google AI Pro). All platforms require a Pro subscription (~$20/month). See the setup guide for platform-specific instructions."
  },
  {
    q: "What happens if I exceed my AI platform's usage limits?",
    a: "Pro subscriptions on Claude, ChatGPT, and Gemini have usage limits. If you hit them, you'll need to wait for the limit to reset. Melting operations are generally efficient and shouldn't cause excessive usage, but heavy research tasks (like researching many companies in one session) may use more tokens."
  },
  {
    q: "Can multiple people share the same MCP token?",
    a: "No. Each MCP token is tied to a specific Melting account and should only be used by that person. Sharing tokens would give others access to your job search data. Each person needs their own Melting account and MCP token."
  },
];

export function MCPFAQPage() {
  return (
    <div className="space-y-12">
      <motion.div variants={fade} initial="hidden" animate="show" custom={0} className="space-y-4">
        <h1 className="text-4xl font-bold tracking-tight text-foreground" style={{ fontFamily: "'Syne', sans-serif" }}>
          FAQ
        </h1>
        <p className="text-lg text-muted-foreground leading-relaxed max-w-2xl">
          Frequently asked questions about Melting MCP, Auto-Apply, and AI integrations.
        </p>
      </motion.div>

      {/* FAQ List */}
      <motion.div variants={fade} initial="hidden" animate="show" custom={1}>
        <div className="rounded-xl border border-border bg-card/60 px-6">
          {FAQ_ITEMS.map((item, index) => (
            <FaqItem key={index} q={item.question} a={item.answer} index={index} />
          ))}
          {additionalFaqs.map((faq, i) => (
            <FaqItem key={`additional-${i}`} q={faq.q} a={faq.a} index={FAQ_ITEMS.length + i} />
          ))}
        </div>
      </motion.div>

      {/* Still Have Questions */}
      <motion.div variants={fade} initial="hidden" animate="show" custom={2}>
        <div className="rounded-xl border border-border bg-card/60 p-6">
          <h3 className="font-semibold text-foreground mb-2">Still have questions?</h3>
          <p className="text-muted-foreground leading-relaxed mb-4">
            Check out our other documentation pages for more detailed information:
          </p>
          <div className="flex flex-wrap gap-4">
            <Link to="/docs/ai-agent/setup" className="text-sm text-primary hover:underline">
              Setup Guide →
            </Link>
            <Link to="/docs/ai-agent/tools" className="text-sm text-primary hover:underline">
              Tools Reference →
            </Link>
            <Link to="/docs/ai-agent/examples" className="text-sm text-primary hover:underline">
              Example Conversations →
            </Link>
          </div>
        </div>
      </motion.div>

      {/* Feedback */}
      <motion.div variants={fade} initial="hidden" animate="show" custom={3}>
        <div className="rounded-xl border border-primary/30 bg-primary/10 p-6 text-center">
          <h3 className="font-semibold text-foreground mb-2">Help us improve</h3>
          <p className="text-sm text-muted-foreground mb-4">
            Have a question that's not answered here?{' '}
            <a
              href="https://discord.gg/yDw9PcnGV3"
              target="_blank"
              rel="noopener noreferrer"
              className="text-primary hover:underline"
            >
              Let us know on Discord
            </a>{' '}
            and we'll add it to the FAQ.
          </p>
        </div>
      </motion.div>
    </div>
  );
}

function FaqItem({ q, a, index }: { q: string; a: string; index: number }) {
  const [open, setOpen] = useState(false);

  return (
    <motion.div
      variants={fade}
      initial="hidden"
      animate="show"
      custom={1 + index}
      className="border-b border-border last:border-0"
    >
      <button
        onClick={() => setOpen(!open)}
        className="w-full flex items-center justify-between py-5 px-2 -mx-2 rounded-lg text-left cursor-pointer hover:bg-secondary/50 transition-all group"
      >
        <span className="font-medium text-foreground group-hover:text-primary transition-colors pr-4">{q}</span>
        <ChevronDown className={cn("w-5 h-5 text-muted-foreground group-hover:text-foreground flex-shrink-0 transition-all", open && "rotate-180")} />
      </button>
      {open && (
        <div className="pb-5 -mt-1">
          <p className="text-sm text-muted-foreground leading-relaxed">{a}</p>
        </div>
      )}
    </motion.div>
  );
}
