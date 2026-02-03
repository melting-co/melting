import { Link } from 'react-router-dom';
import {
  FileText,
  Send,
  CheckCircle,
  ArrowRight,
  MessageSquare,
  Eye,
  Edit2,
  AlertTriangle,
  Puzzle,
  Upload,
  ClipboardList,
} from 'lucide-react';
import { Button } from '@/components/ui';

export function AutoApplyPage() {
  return (
    <div className="max-w-4xl">
      {/* Header */}
      <div className="mb-8">
        <div className="flex items-center gap-2 mb-4">
          <span className="px-2 py-0.5 text-xs font-medium bg-success/10 text-success rounded">
            Now Available
          </span>
        </div>
        <h1 className="text-3xl font-bold text-primary mb-4">
          Auto-Apply
        </h1>
        <p className="text-lg text-secondary">
          Let your AI assistant fill and submit job applications on your behalf.
          You stay in control - review every application before it's submitted.
        </p>
      </div>

      {/* What Your AI Can Do */}
      <section className="mb-10">
        <h2 className="text-xl font-semibold text-primary mb-4">What Your AI Can Do</h2>
        <div className="grid sm:grid-cols-2 gap-4">
          <FeatureCard
            icon={FileText}
            title="Extract Forms"
            description="Opens job applications and reads all form fields, including dropdowns and file uploads."
          />
          <FeatureCard
            icon={Edit2}
            title="Fill Applications"
            description="Populates fields with your profile info, resume, and answers to screening questions."
          />
          <FeatureCard
            icon={Upload}
            title="Upload Resume"
            description="Automatically attaches your resume from your Melting profile to file upload fields."
          />
          <FeatureCard
            icon={Send}
            title="Submit Applications"
            description="Clicks submit when you give the final go-ahead. You always approve first."
          />
        </div>
      </section>

      {/* Requirements */}
      <section className="mb-10">
        <h2 className="text-xl font-semibold text-primary mb-4">Requirements</h2>
        <div className="rounded-lg border border-border bg-surface p-6">
          <p className="text-secondary mb-4">
            Before you can use auto-apply, make sure you have:
          </p>
          <div className="space-y-3">
            <RequirementItem
              icon={Puzzle}
              title="Chrome Extension Installed"
              description="The Melting extension must be installed and connected"
              linkText="Installation Guide"
              linkTo="/docs/mcp/extension"
            />
            <RequirementItem
              icon={MessageSquare}
              title="AI Assistant Connected"
              description="Claude, ChatGPT, or Gemini connected via MCP"
              linkText="Setup Guide"
              linkTo="/docs/mcp/setup"
            />
            <RequirementItem
              icon={FileText}
              title="Resume Uploaded"
              description="Your resume should be uploaded in Settings for file uploads"
              linkText="Go to Settings"
              linkTo="/settings"
            />
            <RequirementItem
              icon={ClipboardList}
              title="Job Tracked in Pipeline"
              description="The job must be saved to your pipeline before applying"
            />
          </div>
        </div>
      </section>

      {/* How It Works */}
      <section className="mb-10">
        <h2 className="text-xl font-semibold text-primary mb-6">How It Works</h2>

        <div className="space-y-6">
          {/* Step 1 */}
          <WorkflowStep
            number={1}
            title="Track a Job"
            description="Find a job listing and add it to your Melting pipeline. Make sure the application URL is saved."
          >
            <div className="p-3 rounded-lg bg-elevated">
              <p className="text-sm text-muted">
                You can track jobs by asking your AI: "Track the Senior Engineer job at Stripe"
                or by adding it directly in Melting.
              </p>
            </div>
          </WorkflowStep>

          {/* Step 2 */}
          <WorkflowStep
            number={2}
            title="Ask Your AI to Apply"
            description="Tell your AI which job you want to apply to. It will open the application and extract the form."
          >
            <div className="space-y-2">
              <ExamplePrompt>Apply to the Senior Engineer job at Stripe</ExamplePrompt>
              <ExamplePrompt>Fill out my application for the PM role at Figma</ExamplePrompt>
              <ExamplePrompt>Start my application for the DevRel position at Vercel</ExamplePrompt>
            </div>
          </WorkflowStep>

          {/* Step 3 */}
          <WorkflowStep
            number={3}
            title="Your AI Fills the Form"
            description="Your AI analyzes the form fields and fills them with your information. A draft is saved to your Melting account."
          >
            <div className="grid sm:grid-cols-2 gap-3">
              <div className="p-3 rounded-lg bg-elevated">
                <p className="text-xs text-muted uppercase tracking-wide mb-1">Fields your AI fills</p>
                <ul className="text-sm text-secondary space-y-1">
                  <li>Name, email, phone</li>
                  <li>LinkedIn, portfolio URLs</li>
                  <li>Resume upload</li>
                  <li>Dropdowns and radio buttons</li>
                  <li>Cover letter (if you provide one)</li>
                </ul>
              </div>
              <div className="p-3 rounded-lg bg-elevated">
                <p className="text-xs text-muted uppercase tracking-wide mb-1">Saved as draft</p>
                <p className="text-sm text-secondary">
                  Your filled form is saved automatically. If you close the tab,
                  you can return later and click "Fill Form" to restore it.
                </p>
              </div>
            </div>
          </WorkflowStep>

          {/* Step 4 */}
          <WorkflowStep
            number={4}
            title="Review the Application"
            description="A banner appears in your Pipeline showing pending applications. Click to review the filled form."
          >
            <div className="p-4 rounded-lg bg-amber-500/10 border border-amber-500/20">
              <div className="flex items-start gap-3">
                <Eye className="h-5 w-5 text-amber-500 shrink-0 mt-0.5" />
                <div>
                  <p className="text-sm font-medium text-primary mb-1">
                    You're always in control
                  </p>
                  <p className="text-sm text-secondary">
                    Nothing is submitted without your explicit approval.
                    Review the filled form, make any edits needed, then tell your AI to submit.
                  </p>
                </div>
              </div>
            </div>
          </WorkflowStep>

          {/* Step 5 */}
          <WorkflowStep
            number={5}
            title="Approve and Submit"
            description="Once you're happy with the application, tell your AI to submit it."
          >
            <div className="space-y-2">
              <ExamplePrompt>Submit my application to Stripe</ExamplePrompt>
              <ExamplePrompt>Go ahead and submit</ExamplePrompt>
              <ExamplePrompt>Looks good, submit it</ExamplePrompt>
            </div>
          </WorkflowStep>
        </div>
      </section>

      {/* Reviewing Applications */}
      <section className="mb-10">
        <h2 className="text-xl font-semibold text-primary mb-4">Reviewing Filled Applications</h2>
        <div className="rounded-lg border border-border bg-surface p-6">
          <p className="text-secondary mb-4">
            After your AI fills an application, you have two ways to review it:
          </p>

          <div className="space-y-4">
            <div className="p-4 rounded-lg bg-elevated">
              <h4 className="font-medium text-primary mb-2">Option 1: Pipeline Banner</h4>
              <p className="text-sm text-secondary">
                Go to your Pipeline page. A banner shows all pending applications with "Open" buttons
                that take you directly to the filled form.
              </p>
            </div>

            <div className="p-4 rounded-lg bg-elevated">
              <h4 className="font-medium text-primary mb-2">Option 2: Extension "Fill Form" Button</h4>
              <p className="text-sm text-secondary mb-2">
                Navigate to the application URL, then click the Melting extension icon.
                Click "Fill Form" to restore your saved draft.
              </p>
              <p className="text-sm text-muted">
                This is useful if you closed the tab or want to continue an application later.
              </p>
            </div>
          </div>
        </div>
      </section>

      {/* Example Conversation */}
      <section className="mb-10">
        <h2 className="text-xl font-semibold text-primary mb-6">Example Conversation</h2>
        <div className="rounded-lg border border-border bg-surface overflow-hidden">
          <div className="px-4 py-3 bg-elevated border-b border-border">
            <span className="text-sm font-medium text-secondary">Your AI Assistant</span>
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
      </section>

      {/* Important Notes */}
      <section className="mb-10">
        <h2 className="text-xl font-semibold text-primary mb-4">Important Notes</h2>
        <div className="space-y-4">
          <div className="rounded-lg border border-amber-500/20 bg-amber-500/10 p-4">
            <div className="flex items-start gap-3">
              <AlertTriangle className="h-5 w-5 text-amber-500 shrink-0 mt-0.5" />
              <div>
                <h4 className="font-medium text-primary mb-1">Submissions are final</h4>
                <p className="text-sm text-secondary">
                  Once you tell your AI to submit, the application is sent. There's no undo.
                  Always review carefully before approving.
                </p>
              </div>
            </div>
          </div>

          <div className="rounded-lg border border-border bg-surface p-4">
            <h4 className="font-medium text-primary mb-2">Supported Form Types</h4>
            <p className="text-sm text-secondary mb-2">
              Auto-apply works with most standard job application forms including:
            </p>
            <ul className="text-sm text-muted list-disc list-inside space-y-1">
              <li>Greenhouse, Lever, Ashby, Workday</li>
              <li>Most custom career pages</li>
              <li>Single-page application forms</li>
            </ul>
            <p className="text-sm text-muted mt-2">
              Multi-step forms with "Next" buttons are not yet supported.
            </p>
          </div>

          <div className="rounded-lg border border-border bg-surface p-4">
            <h4 className="font-medium text-primary mb-2">Duplicate Prevention</h4>
            <p className="text-sm text-secondary">
              Your AI won't submit to the same job twice. If you've already applied,
              it will let you know and prevent accidental duplicate applications.
            </p>
          </div>
        </div>
      </section>

      {/* MCP Tools Reference */}
      <section className="mb-10">
        <h2 className="text-xl font-semibold text-primary mb-4">MCP Tools Reference</h2>
        <p className="text-secondary mb-4">
          Under the hood, your AI uses these MCP tools to interact with job applications:
        </p>
        <div className="space-y-3">
          <ToolCard
            name="get_extension_status"
            description="Checks if the Chrome extension is connected and ready"
          />
          <ToolCard
            name="get_form_structure"
            description="Opens the application page and extracts all form fields"
          />
          <ToolCard
            name="fill_form_fields"
            description="Fills the form with user data and uploads resume"
          />
          <ToolCard
            name="submit_application"
            description="Submits the completed application form"
          />
        </div>
        <div className="mt-4">
          <Link
            to="/docs/mcp/tools"
            className="text-sm text-accent hover:underline inline-flex items-center gap-1"
          >
            View all MCP tools
            <ArrowRight className="h-3 w-3" />
          </Link>
        </div>
      </section>

      {/* Next Steps */}
      <section>
        <div className="rounded-lg border border-accent/30 bg-accent/5 p-6">
          <h2 className="text-lg font-semibold text-primary mb-2">Ready to start?</h2>
          <p className="text-secondary mb-4">
            Make sure you have the extension installed and your AI assistant connected.
          </p>
          <div className="flex flex-wrap gap-3">
            <Button asChild>
              <Link to="/docs/mcp/extension">
                Install Extension
                <ArrowRight className="h-4 w-4 ml-2" />
              </Link>
            </Button>
            <Button variant="secondary" asChild>
              <Link to="/docs/mcp/setup">Connect AI Assistant</Link>
            </Button>
          </div>
        </div>
      </section>
    </div>
  );
}

function FeatureCard({
  icon: Icon,
  title,
  description,
}: {
  icon: React.ComponentType<{ className?: string }>;
  title: string;
  description: string;
}) {
  return (
    <div className="rounded-lg border border-border bg-surface p-4">
      <div className="flex items-start gap-3">
        <div className="p-2 rounded-md bg-accent/10 text-accent">
          <Icon className="h-4 w-4" />
        </div>
        <div>
          <h3 className="font-medium text-primary">{title}</h3>
          <p className="text-sm text-secondary mt-1">{description}</p>
        </div>
      </div>
    </div>
  );
}

function RequirementItem({
  icon: Icon,
  title,
  description,
  linkText,
  linkTo,
}: {
  icon: React.ComponentType<{ className?: string }>;
  title: string;
  description: string;
  linkText?: string;
  linkTo?: string;
}) {
  return (
    <div className="flex items-start gap-3">
      <div className="p-1.5 rounded-md bg-accent/10 text-accent shrink-0">
        <Icon className="h-4 w-4" />
      </div>
      <div className="flex-1">
        <p className="text-sm font-medium text-primary">{title}</p>
        <p className="text-sm text-muted">{description}</p>
        {linkText && linkTo && (
          <Link
            to={linkTo}
            className="text-sm text-accent hover:underline inline-flex items-center gap-1 mt-1"
          >
            {linkText}
            <ArrowRight className="h-3 w-3" />
          </Link>
        )}
      </div>
      <CheckCircle className="h-5 w-5 text-muted shrink-0" />
    </div>
  );
}

function WorkflowStep({
  number,
  title,
  description,
  children,
}: {
  number: number;
  title: string;
  description: string;
  children?: React.ReactNode;
}) {
  return (
    <div className="rounded-lg border border-border bg-surface p-6">
      <div className="flex items-start gap-4">
        <div className="flex items-center justify-center w-8 h-8 rounded-full bg-accent text-white font-semibold text-sm shrink-0">
          {number}
        </div>
        <div className="flex-1">
          <h3 className="text-lg font-medium text-primary mb-2">{title}</h3>
          <p className="text-sm text-secondary mb-4">{description}</p>
          {children}
        </div>
      </div>
    </div>
  );
}

function ExamplePrompt({ children }: { children: string }) {
  return (
    <div className="px-3 py-2 rounded-lg bg-elevated border border-border">
      <code className="text-sm text-primary">"{children}"</code>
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
    <div
      className={`flex ${type === 'user' ? 'justify-end' : 'justify-start'}`}
    >
      <div
        className={`max-w-[85%] rounded-lg px-4 py-2 text-sm whitespace-pre-wrap ${
          type === 'user'
            ? 'bg-accent text-white'
            : 'bg-elevated text-primary'
        }`}
      >
        {children}
      </div>
    </div>
  );
}

function ToolCard({ name, description }: { name: string; description: string }) {
  return (
    <div className="rounded-lg border border-border bg-surface p-4">
      <div className="flex items-center gap-3">
        <code className="px-2 py-1 bg-elevated rounded text-sm text-accent font-mono">
          {name}
        </code>
        <p className="text-sm text-secondary">{description}</p>
      </div>
    </div>
  );
}
