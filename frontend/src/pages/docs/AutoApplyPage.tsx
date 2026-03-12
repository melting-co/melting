import { motion } from 'framer-motion';
import { Link } from 'react-router-dom';
import {
  CheckCircle2,
  Chrome,
  Bot,
  FileText,
  Briefcase,
  ArrowRight,
} from 'lucide-react';
import { Button } from '@/components/ui';

const fade = {
  hidden: { opacity: 0, y: 12 },
  show: (i: number) => ({ opacity: 1, y: 0, transition: { delay: i * 0.08, duration: 0.4 } }),
};

const requirements = [
  { icon: Chrome, title: "Chrome Extension Installed", desc: "The Melting extension must be installed and connected", link: { label: "Installation Guide →", to: "/docs/ai-agent/extension" } },
  { icon: Bot, title: "AI Assistant Connected", desc: "Claude or ChatGPT connected via MCP", link: { label: "Setup Guide →", to: "/docs/ai-agent/getting-started" } },
  { icon: FileText, title: "Resume Uploaded", desc: "Your resume should be uploaded in Settings for file uploads", link: { label: "Go to Settings →", to: "/settings" } },
  { icon: Briefcase, title: "Job Tracked in Pipeline", desc: "The job must be saved to your pipeline before applying" },
];

const howItWorks = [
  {
    num: 1,
    title: "Track a Job",
    desc: "Find a job listing and add it to your Melting pipeline. Make sure the application URL is saved.",
    tip: "You can track jobs by asking your AI: \"Track the Senior Engineer job at Stripe\" or by adding it directly in Melting.",
  },
  {
    num: 2,
    title: "Ask Your AI to Apply",
    desc: "Tell your AI assistant to apply. It will locate the application URL and prepare the extension.",
    prompt: "\"Apply to the Senior Engineer role at Stripe\"",
  },
  {
    num: 3,
    title: "Review & Submit",
    desc: "The Chrome extension opens the application page, fills in your details, and pauses for your review. You always have the final say before submitting.",
  },
];

export function AutoApplyPage() {
  return (
    <div className="space-y-12">
      <motion.div variants={fade} initial="hidden" animate="show" custom={0} className="space-y-4">
        <h1 className="text-4xl font-bold tracking-tight text-foreground" style={{ fontFamily: "'Syne', sans-serif" }}>
          Auto-Apply
        </h1>
        <p className="text-lg text-muted-foreground leading-relaxed max-w-2xl">
          Let your AI assistant fill out and submit job applications on your behalf. You review everything before it's sent.
        </p>
      </motion.div>

      {/* Requirements */}
      <motion.div variants={fade} initial="hidden" animate="show" custom={1} className="space-y-4">
        <h2 className="text-xl font-bold text-foreground" style={{ fontFamily: "'Syne', sans-serif" }}>Requirements</h2>
        <div className="rounded-xl border border-border bg-card/60 p-6">
          <p className="text-muted-foreground mb-5">Before you can use auto-apply, make sure you have:</p>
          <div className="space-y-5">
            {requirements.map((req) => (
              <div key={req.title} className="flex items-start justify-between gap-4">
                <div className="flex items-start gap-3">
                  <div className="w-9 h-9 rounded-lg bg-primary/20 flex items-center justify-center flex-shrink-0 mt-0.5">
                    <req.icon className="w-4 h-4 text-primary" />
                  </div>
                  <div>
                    <p className="font-medium text-foreground">{req.title}</p>
                    <p className="text-sm text-muted-foreground">{req.desc}</p>
                    {req.link && (
                      <Link to={req.link.to} className="text-sm text-primary hover:underline mt-1 inline-block">
                        {req.link.label}
                      </Link>
                    )}
                  </div>
                </div>
                <CheckCircle2 className="w-5 h-5 text-muted-foreground/40 flex-shrink-0 mt-2" />
              </div>
            ))}
          </div>
        </div>
      </motion.div>

      {/* How It Works */}
      <motion.div variants={fade} initial="hidden" animate="show" custom={2} className="space-y-6">
        <h2 className="text-xl font-bold text-foreground" style={{ fontFamily: "'Syne', sans-serif" }}>How It Works</h2>
        <div className="space-y-5">
          {howItWorks.map((step) => (
            <div key={step.num} className="rounded-xl border border-border bg-card/60 p-6">
              <div className="flex gap-4">
                <div className="w-8 h-8 rounded-full bg-primary flex items-center justify-center text-primary-foreground text-sm font-bold flex-shrink-0">
                  {step.num}
                </div>
                <div className="space-y-3 flex-1">
                  <h3 className="font-semibold text-foreground text-lg">{step.title}</h3>
                  <p className="text-muted-foreground">{step.desc}</p>
                  {step.tip && (
                    <div className="rounded-lg bg-secondary/50 border border-border px-4 py-3">
                      <p className="text-sm text-muted-foreground">{step.tip}</p>
                    </div>
                  )}
                  {step.prompt && (
                    <div className="rounded-lg border border-border bg-card/80 px-4 py-3">
                      <code className="text-sm text-foreground font-mono">{step.prompt}</code>
                    </div>
                  )}
                </div>
              </div>
            </div>
          ))}
        </div>
      </motion.div>

      {/* Example Conversation */}
      <motion.div variants={fade} initial="hidden" animate="show" custom={3}>
        <h2 className="text-xl font-bold text-foreground mb-6" style={{ fontFamily: "'Syne', sans-serif" }}>Example Conversation</h2>
        <div className="rounded-xl border border-border bg-card/40 overflow-hidden">
          <div className="px-4 py-3 bg-secondary/50 border-b border-border flex items-center gap-2">
            <Bot className="w-4 h-4 text-muted-foreground" />
            <span className="text-sm font-medium text-muted-foreground">AI Assistant</span>
          </div>
          <div className="p-4 space-y-4">
            <ChatBubble type="user">
              Apply to the Senior Software Engineer job at Linear
            </ChatBubble>
            <ChatBubble type="assistant">
              I'll help you apply to the Senior Software Engineer position at Linear.{'\n\n'}
              Let me check if the extension is connected and open the application form...{'\n\n'}
              <strong>Form extracted!</strong> I found 12 fields:{'\n'}
              - First name, Last name, Email{'\n'}
              - Phone, LinkedIn URL{'\n'}
              - Resume (file upload){'\n'}
              - "Why Linear?" (text area){'\n'}
              - Work authorization (dropdown){'\n'}
              - ...and 4 more{'\n\n'}
              I'll fill these with your profile info. What would you like me to say for "Why Linear?"
            </ChatBubble>
            <ChatBubble type="user">
              Say I love their focus on quality and speed, and I've been a Linear user for 2 years
            </ChatBubble>
            <ChatBubble type="assistant">
              Perfect! I've filled the form with your information:{'\n\n'}
              - Name: John Smith{'\n'}
              - Email: john@example.com{'\n'}
              - Resume: john_smith_resume.pdf (attached){'\n'}
              - "Why Linear?": "I've been a passionate Linear user for over 2 years..."{'\n\n'}
              <strong>Draft saved!</strong> You can review the form in the Chrome tab I opened, or from your Pipeline.{'\n\n'}
              Ready to submit when you are!
            </ChatBubble>
            <ChatBubble type="user">
              Looks good, submit it
            </ChatBubble>
            <ChatBubble type="assistant">
              <strong>Application submitted!</strong>{'\n\n'}
              Your application to Linear has been sent. I've updated the job status to "Applied" in your pipeline.{'\n\n'}
              Good luck! Would you like me to help with any other applications?
            </ChatBubble>
          </div>
        </div>
      </motion.div>

      {/* Good to Know */}
      <motion.div variants={fade} initial="hidden" animate="show" custom={4} className="space-y-4">
        <h2 className="text-xl font-bold text-foreground" style={{ fontFamily: "'Syne', sans-serif" }}>Good to know</h2>

        <div className="rounded-xl border border-border bg-card/60 p-5">
          <h4 className="font-medium text-foreground mb-2">Batch applications</h4>
          <p className="text-sm text-muted-foreground">
            The example above shows a single application, but auto-apply can handle filling out
            applications in large batches. Ask your AI to apply to multiple jobs and it will work
            through them one by one.
          </p>
        </div>

        <div className="rounded-xl border border-border bg-card/60 p-5">
          <h4 className="font-medium text-foreground mb-2">Dynamic resumes & cover letters</h4>
          <p className="text-sm text-muted-foreground">
            Your AI can generate a tailored resume and cover letter for each application,
            highlighting the experience most relevant to that specific role. These are
            automatically attached to the application form.
          </p>
        </div>

        <div className="rounded-xl border border-border bg-card/60 p-5">
          <h4 className="font-medium text-foreground mb-2">Complete your profile first</h4>
          <p className="text-sm text-muted-foreground">
            Auto-apply pulls your information from your Melting profile to fill out forms. Make sure
            all fields are filled in — name, contact info, work authorization, demographics, etc. — to
            get the most out of auto-apply. Missing profile fields mean blank application fields.
          </p>
        </div>

        <div className="rounded-xl border border-border bg-card/60 p-5">
          <h4 className="font-medium text-foreground mb-2">Supported form types</h4>
          <p className="text-sm text-muted-foreground mb-2">
            Auto-apply works with most standard job application forms including Greenhouse, Lever, Ashby, Workday, and most custom career pages.
          </p>
          <p className="text-sm text-muted-foreground">
            Multi-step forms with "Next" buttons are not yet supported.
          </p>
        </div>

        <div className="rounded-xl border border-warning/30 bg-warning/10 p-5">
          <h4 className="font-medium text-foreground mb-2">Submissions are final</h4>
          <p className="text-sm text-muted-foreground">
            Once you tell your AI to submit, the application is sent. There's no undo.
            Always review carefully before approving.
          </p>
        </div>

        <div className="rounded-xl border border-primary/30 bg-primary/10 p-5">
          <h4 className="font-medium text-foreground mb-2">Work in progress</h4>
          <p className="text-sm text-muted-foreground">
            Auto-apply is still being improved. Some conditional fields (fields that appear after
            selecting an option) and certain dropdown types can struggle to fill correctly. We're
            actively working on making this more reliable across all form types.
          </p>
        </div>
      </motion.div>

      {/* Next Steps */}
      <motion.div variants={fade} initial="hidden" animate="show" custom={5}>
        <div className="rounded-xl border border-primary/30 bg-primary/10 p-6">
          <h2 className="text-lg font-semibold text-foreground mb-2">Ready to start?</h2>
          <p className="text-muted-foreground leading-relaxed mb-4">
            Make sure you have the extension installed and your AI assistant connected.
          </p>
          <div className="flex flex-wrap gap-3">
            <Button asChild>
              <Link to="/docs/ai-agent/extension">
                Install Extension <ArrowRight className="h-4 w-4 ml-1" />
              </Link>
            </Button>
            <Button variant="outline" asChild>
              <Link to="/docs/ai-agent/getting-started">Connect AI Assistant</Link>
            </Button>
          </div>
        </div>
      </motion.div>
    </div>
  );
}

function ChatBubble({ type, children }: { type: 'user' | 'assistant'; children: React.ReactNode }) {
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
