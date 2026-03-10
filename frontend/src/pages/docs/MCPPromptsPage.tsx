import { useState } from 'react';
import { motion } from 'framer-motion';
import { Link } from 'react-router-dom';
import {
  FileText,
  Download,
  Copy,
  Sparkles,
  Check,
  ClipboardCheck,
  Mail,
  Search,
  Target,
  TrendingUp,
  User,
  ArrowRight,
} from 'lucide-react';
import { Badge } from '@/components/ui/badge';
import { useAuth } from '@/contexts/AuthContext';
import { useAuthenticatedFetch } from '@/hooks/useAuthenticatedFetch';

const fade = {
  hidden: { opacity: 0, y: 12 },
  show: (i: number) => ({ opacity: 1, y: 0, transition: { delay: i * 0.08, duration: 0.4 } }),
};

interface PromptParam {
  name: string;
  type: string;
  required: boolean;
  description: string;
  default: string | null;
}

interface PromptData {
  name: string;
  display_name: string;
  description: string;
  category: string;
  prompt_example: string;
  parameters: PromptParam[];
}

const CATEGORY_META = {
  batch_workflow: { label: 'Batch Workflows', description: 'Run across all your tracked items' },
  single_target: { label: 'Single Target', description: 'Focus on one company or contact' },
  onboarding: { label: 'Onboarding', description: 'Set up your profile' },
} as const;

const PROMPT_ICONS: Record<string, React.ComponentType<{ className?: string }>> = {
  review_applications: ClipboardCheck,
  review_outreach: Mail,
  discover_new_jobs: Search,
  hunt_company: Target,
  review_signals: TrendingUp,
  build_profile: User,
};

export function MCPPromptsPage() {
  const { isAuthenticated } = useAuth();
  const authenticatedFetch = useAuthenticatedFetch();
  const [prompts, setPrompts] = useState<PromptData[]>([]);
  const [loading, setLoading] = useState(true);
  const [copiedName, setCopiedName] = useState<string | null>(null);

  useState(() => {
    fetch('/api/prompts', { credentials: 'include' })
      .then((r) => r.json())
      .then((data) => {
        setPrompts(data.data?.prompts || []);
        setLoading(false);
      })
      .catch(() => setLoading(false));
  });

  const groupedPrompts = prompts.reduce<Record<string, PromptData[]>>((acc, p) => {
    (acc[p.category] = acc[p.category] || []).push(p);
    return acc;
  }, {});

  const handleDownload = async (name: string) => {
    const response = await fetch(`/api/prompts/${name}`);
    const data = await response.json();
    const content = data.data?.content || '';

    const blob = new Blob([content], { type: 'text/markdown' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `${name}.md`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const handleCopy = async (name: string) => {
    const response = await fetch(`/api/prompts/${name}`);
    const data = await response.json();
    const content = data.data?.content || '';

    await navigator.clipboard.writeText(content);
    setCopiedName(name);
    setTimeout(() => setCopiedName(null), 2000);
  };

  const handleGenerate = async (name: string) => {
    const data = await authenticatedFetch<{ data: { content: string } }>(
      `/api/prompts/${name}/hydrated`
    );
    const content = data.data?.content || '';

    await navigator.clipboard.writeText(content);
    setCopiedName(name);
    setTimeout(() => setCopiedName(null), 2000);
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center py-20">
        <div className="h-6 w-6 border-2 border-primary border-t-transparent rounded-full animate-spin" />
      </div>
    );
  }

  return (
    <div className="space-y-12">
      {/* Hero */}
      <motion.div variants={fade} initial="hidden" animate="show" custom={0} className="space-y-4">
        <h1
          className="text-4xl font-bold tracking-tight text-foreground"
          style={{ fontFamily: "'Syne', sans-serif" }}
        >
          Prompts
        </h1>
        <p className="text-lg text-muted-foreground leading-relaxed max-w-2xl">
          Pre-built workflow templates you can use with any AI assistant.
          Copy a prompt, paste it into your AI, and it walks through the workflow step by step.
        </p>
        <p className="text-sm text-muted-foreground max-w-2xl">
          If you're using Claude, check out <Link to="/docs/ai-agent/skills" className="text-primary hover:underline">Skills</Link> instead
          — they run these workflows automatically without you needing to copy anything.
        </p>
      </motion.div>

      {/* How to use */}
      <motion.div variants={fade} initial="hidden" animate="show" custom={1}>
        <div className="rounded-xl border border-border bg-card/40 p-6">
          <h3 className="font-semibold text-foreground mb-3">How to use prompts</h3>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <div className="space-y-1">
              <p className="text-sm font-medium text-foreground">MCP client (easiest)</p>
              <p className="text-sm text-muted-foreground">
                If your AI app supports MCP prompts (like Claude), these are available automatically — just invoke them.
              </p>
            </div>
            <div className="space-y-1">
              <p className="text-sm font-medium text-foreground">Copy & paste</p>
              <p className="text-sm text-muted-foreground">
                Click "Copy" on any prompt below, paste it into your AI chat, and follow along.
              </p>
            </div>
            <div className="space-y-1">
              <p className="text-sm font-medium text-foreground">Generate for me</p>
              <p className="text-sm text-muted-foreground">
                Log in and click "Generate for me" to get a version pre-filled with your profile data.
              </p>
            </div>
          </div>
        </div>
      </motion.div>

      {/* Prompt Categories */}
      {(['batch_workflow', 'single_target', 'onboarding'] as const).map((category, catIdx) => {
        const categoryPrompts = groupedPrompts[category];
        if (!categoryPrompts?.length) return null;
        const meta = CATEGORY_META[category];

        return (
          <motion.div
            key={category}
            variants={fade}
            initial="hidden"
            animate="show"
            custom={catIdx + 2}
          >
            <div className="flex items-center gap-3 mb-6">
              <div className="p-2 rounded-lg bg-primary/20 text-primary">
                <FileText className="h-5 w-5" />
              </div>
              <div>
                <h2 className="text-xl font-semibold text-foreground">{meta.label}</h2>
                <p className="text-sm text-muted-foreground">{meta.description}</p>
              </div>
            </div>
            <div className="space-y-4">
              {categoryPrompts.map((prompt) => {
                const Icon = PROMPT_ICONS[prompt.name] || Sparkles;
                const isCopied = copiedName === prompt.name;

                return (
                  <div
                    key={prompt.name}
                    className="rounded-xl border border-border bg-card/60 overflow-hidden"
                  >
                    <div className="p-5">
                      <div className="flex items-start gap-4">
                        <div className="w-9 h-9 rounded-lg bg-primary/20 flex items-center justify-center text-primary shrink-0">
                          <Icon className="h-5 w-5" />
                        </div>
                        <div className="flex-1 min-w-0">
                          <div className="flex items-center gap-2 mb-1">
                            <h3 className="font-medium text-foreground">
                              {prompt.display_name}
                            </h3>
                            <Badge variant="secondary" className="text-[10px]">
                              {meta.label}
                            </Badge>
                          </div>
                          <p className="text-muted-foreground text-sm mb-3">
                            {prompt.description}
                          </p>

                          {prompt.prompt_example && (
                            <code className="inline-block px-3 py-1.5 bg-card/80 border border-border rounded-lg text-sm text-foreground mb-3">
                              &ldquo;{prompt.prompt_example}&rdquo;
                            </code>
                          )}

                          {prompt.parameters.length > 0 && (
                            <div className="mb-3">
                              <p className="text-xs font-medium text-muted-foreground mb-1">
                                Parameters:
                              </p>
                              <div className="flex flex-wrap gap-2">
                                {prompt.parameters.map((param) => (
                                  <code
                                    key={param.name}
                                    className="px-2 py-0.5 bg-secondary/50 rounded text-xs font-mono"
                                  >
                                    {param.name}
                                    {param.required && (
                                      <span className="text-primary ml-0.5">*</span>
                                    )}
                                  </code>
                                ))}
                              </div>
                            </div>
                          )}

                          <div className="flex items-center gap-2">
                            <button
                              onClick={() => handleDownload(prompt.name)}
                              className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium rounded-lg border border-border bg-background hover:bg-secondary/50 text-foreground transition-colors"
                            >
                              <Download className="h-3.5 w-3.5" />
                              Download
                            </button>
                            <button
                              onClick={() => handleCopy(prompt.name)}
                              className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium rounded-lg border border-border bg-background hover:bg-secondary/50 text-foreground transition-colors"
                            >
                              {isCopied ? (
                                <Check className="h-3.5 w-3.5 text-green-500" />
                              ) : (
                                <Copy className="h-3.5 w-3.5" />
                              )}
                              {isCopied ? 'Copied!' : 'Copy'}
                            </button>
                            {isAuthenticated && (
                              <button
                                onClick={() => handleGenerate(prompt.name)}
                                className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium rounded-lg bg-primary text-primary-foreground hover:bg-primary/90 transition-colors"
                              >
                                <Sparkles className="h-3.5 w-3.5" />
                                Generate for me
                              </button>
                            )}
                          </div>
                        </div>
                      </div>
                    </div>
                  </div>
                );
              })}
            </div>
          </motion.div>
        );
      })}

      {/* Using Claude? */}
      <motion.div variants={fade} initial="hidden" animate="show" custom={6}>
        <div className="rounded-xl border border-primary/30 bg-primary/10 p-6">
          <h3 className="font-semibold text-foreground mb-2">Using Claude?</h3>
          <p className="text-sm text-muted-foreground leading-relaxed mb-3">
            Claude Skills run these same workflows automatically — no copying or pasting needed.
            Claude recognizes what you're trying to do and follows the right workflow on its own.
          </p>
          <Link
            to="/docs/ai-agent/skills"
            className="inline-flex items-center gap-1 text-sm text-primary hover:underline"
          >
            Browse Skills <ArrowRight className="h-3 w-3" />
          </Link>
        </div>
      </motion.div>
    </div>
  );
}
