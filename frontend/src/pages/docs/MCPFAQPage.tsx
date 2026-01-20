import { useState } from 'react';
import { Link } from 'react-router-dom';
import { ChevronDown, HelpCircle } from 'lucide-react';
import { FAQ_ITEMS } from '@/lib/mcp-content';
import { cn } from '@/lib/utils';

export function MCPFAQPage() {
  return (
    <div className="max-w-3xl">
      <h1 className="text-3xl font-bold text-primary mb-4">
        Frequently Asked Questions
      </h1>
      <p className="text-lg text-secondary mb-8">
        Common questions about using Claude with Melting via MCP.
      </p>

      {/* FAQ List */}
      <div className="space-y-3">
        {FAQ_ITEMS.map((item, index) => (
          <FAQItem key={index} question={item.question} answer={item.answer} />
        ))}

        {/* Additional FAQs not in the constants file */}
        <FAQItem
          question="How do I know which tools Claude is using?"
          answer="Claude will sometimes mention which tool it's using, but often it just responds naturally. You can ask 'what tools did you use for that?' if you're curious. The tools are designed to be invisible—you interact with Claude in natural language and it handles the technical details."
        />

        <FAQItem
          question="Can Claude create job applications for me?"
          answer="Claude can help you prepare applications—researching companies, drafting cover letters, and identifying relevant talking points from your experience. However, auto-submitting applications is not supported yet, but will be very soon!"
        />

        <FAQItem
          question="Does Claude remember previous conversations?"
          answer="Within a single conversation, Claude remembers everything discussed. However, each new conversation starts fresh. That's why it's valuable to have Claude pull your data from Melting—your tracked companies, jobs, and contacts persist between conversations even though the chat context doesn't."
        />

        <FAQItem
          question="Can I use Melting MCP with Claude in the browser?"
          answer="No, MCP connections only work with Claude Desktop, not the web interface at claude.ai. You need to download and install Claude Desktop to use the Melting integration."
        />

        <FAQItem
          question="What happens if I exceed Claude's usage limits?"
          answer="Claude Pro and Team subscriptions have usage limits. If you hit them, you'll need to wait for the limit to reset. Melting operations are generally efficient and shouldn't cause excessive usage, but heavy research tasks (like researching many companies in one session) may use more tokens."
        />

        <FAQItem
          question="Can multiple people share the same MCP token?"
          answer="No. Each MCP token is tied to a specific Melting account and should only be used by that person. Sharing tokens would give others access to your job search data. Each person needs their own Melting account and MCP token."
        />
      </div>

      {/* Still Have Questions */}
      <section className="mt-12">
        <div className="rounded-lg border border-border bg-surface p-6">
          <div className="flex items-start gap-3">
            <HelpCircle className="h-5 w-5 text-accent mt-0.5" />
            <div>
              <h3 className="font-medium text-primary mb-2">Still have questions?</h3>
              <p className="text-base text-secondary mb-4">
                Check out our other documentation pages for more detailed information:
              </p>
              <div className="flex flex-wrap gap-3">
                <Link
                  to="/docs/mcp/setup"
                  className="text-sm text-accent hover:underline"
                >
                  Setup Guide →
                </Link>
                <Link
                  to="/docs/mcp/tools"
                  className="text-sm text-accent hover:underline"
                >
                  Tools Reference →
                </Link>
                <Link
                  to="/docs/mcp/examples"
                  className="text-sm text-accent hover:underline"
                >
                  Example Conversations →
                </Link>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Feedback */}
      <section className="mt-8">
        <div className="rounded-lg border border-accent/30 bg-accent/5 p-6 text-center">
          <h3 className="font-medium text-primary mb-2">Help us improve</h3>
          <p className="text-base text-secondary">
            Have a question that's not answered here? Let us know and we'll add it to the FAQ.
          </p>
        </div>
      </section>
    </div>
  );
}

function FAQItem({ question, answer }: { question: string; answer: string }) {
  const [isOpen, setIsOpen] = useState(false);

  return (
    <div className="rounded-lg border border-border bg-surface overflow-hidden">
      <button
        onClick={() => setIsOpen(!isOpen)}
        className="w-full flex items-start justify-between p-4 text-left"
      >
        <span className="font-medium text-primary pr-4">{question}</span>
        <ChevronDown
          className={cn(
            'h-5 w-5 text-muted transition-transform shrink-0 mt-0.5',
            isOpen && 'rotate-180'
          )}
        />
      </button>
      {isOpen && (
        <div className="px-4 pb-4">
          <p className="text-secondary text-base leading-relaxed">{answer}</p>
        </div>
      )}
    </div>
  );
}
