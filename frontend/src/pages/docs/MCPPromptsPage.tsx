import { useState, useEffect } from 'react';
import { motion } from 'framer-motion';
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
  Puzzle,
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

interface SkillData {
  name: string;
  description: string;
  has_references: boolean;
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
  const [skills, setSkills] = useState<SkillData[]>([]);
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

  useEffect(() => {
    if (!isAuthenticated) return;
    authenticatedFetch<{ data: { skills: SkillData[] } }>('/api/skills')
      .then((data) => setSkills(data.data?.skills || []))
      .catch(() => {});
  }, [isAuthenticated]);

  const groupedPrompts = prompts.reduce<Record<string, PromptData[]>>((acc, p) => {
    (acc[p.category] = acc[p.category] || []).push(p);
    return acc;
  }, {});

  const handleDownloadSkill = async (skillName: string) => {
    const response = await fetch(`/api/skills/${skillName}/download`, { credentials: 'include' });
    const blob = await response.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `${skillName}.zip`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const handleDownloadAllSkills = async () => {
    const response = await fetch('/api/skills/download', { credentials: 'include' });
    const blob = await response.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = 'melting-skills.zip';
    a.click();
    URL.revokeObjectURL(url);
  };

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
      <motion.div variants={fade} initial="hidden" animate="show" custom={0} className="space-y-4">
        <h1
          className="text-4xl font-bold tracking-tight text-foreground"
          style={{ fontFamily: "'Syne', sans-serif" }}
        >
          AI Workflows
        </h1>
        <p className="text-lg text-muted-foreground leading-relaxed max-w-2xl">
          Guided workflows that automate your job search. Skills auto-activate in Claude Desktop,
          and prompts can be used with any MCP client or AI assistant.
        </p>
      </motion.div>

      <motion.div variants={fade} initial="hidden" animate="show" custom={1}>
        <div className="rounded-xl border border-primary/20 bg-primary/5 p-5">
          <h3 className="font-medium text-foreground mb-4">Adding skills to Claude Desktop</h3>
          <div className="space-y-4">
            <div className="flex items-start gap-3">
              <span className="flex items-center justify-center w-6 h-6 rounded-full bg-primary/10 text-primary text-xs font-bold shrink-0">
                1
              </span>
              <p className="text-sm text-muted-foreground">
                Download a skill .zip below
              </p>
            </div>
            <div className="flex items-start gap-3">
              <span className="flex items-center justify-center w-6 h-6 rounded-full bg-primary/10 text-primary text-xs font-bold shrink-0">
                2
              </span>
              <p className="text-sm text-muted-foreground">
                In Claude Desktop, go to <strong className="text-foreground">Settings</strong> &rarr; <strong className="text-foreground">Capabilities</strong>
              </p>
            </div>
            <div className="flex items-start gap-3">
              <span className="flex items-center justify-center w-6 h-6 rounded-full bg-primary/10 text-primary text-xs font-bold shrink-0">
                3
              </span>
              <p className="text-sm text-muted-foreground">
                Scroll to <strong className="text-foreground">Skills</strong> and click <strong className="text-foreground">Go to Customize</strong>
              </p>
            </div>
            <div className="flex items-start gap-3">
              <span className="flex items-center justify-center w-6 h-6 rounded-full bg-primary/10 text-primary text-xs font-bold shrink-0">
                4
              </span>
              <p className="text-sm text-muted-foreground">
                Click the <strong className="text-foreground">+</strong> button in the My Skills section and upload the .zip file
              </p>
            </div>
            <div className="flex items-start gap-3">
              <span className="flex items-center justify-center w-6 h-6 rounded-full bg-primary/10 text-primary text-xs font-bold shrink-0">
                5
              </span>
              <p className="text-sm text-muted-foreground">
                Make sure the Melting MCP server is connected so skills can call Melting tools
              </p>
            </div>
          </div>
        </div>
      </motion.div>

      <motion.div variants={fade} initial="hidden" animate="show" custom={2}>
        {isAuthenticated ? (
          <div className="space-y-4">
            <div className="flex items-center gap-3 mb-6">
              <div className="p-2 rounded-lg bg-primary/10 text-primary">
                <Puzzle className="h-5 w-5" />
              </div>
              <div>
                <h2 className="text-xl font-semibold text-foreground">Claude Skills</h2>
                <p className="text-sm text-muted-foreground">
                  Auto-activated workflows for Claude Desktop
                </p>
              </div>
            </div>

            <button
              onClick={handleDownloadAllSkills}
              className="inline-flex items-center gap-2 px-4 py-2 text-sm font-medium rounded-lg bg-primary text-primary-foreground hover:bg-primary/90 transition-colors"
            >
              <Download className="h-4 w-4" />
              Download All Skills
            </button>

            <div className="space-y-3">
              {skills.map((skill) => (
                <div
                  key={skill.name}
                  className="rounded-xl border border-border bg-card/60 p-4"
                >
                  <div className="flex items-start justify-between gap-4">
                    <div className="flex-1 min-w-0">
                      <div className="flex items-center gap-2 mb-1">
                        <h3 className="font-medium text-foreground">{skill.name}</h3>
                        {skill.has_references && (
                          <Badge variant="secondary" className="text-[10px]">
                            References
                          </Badge>
                        )}
                      </div>
                      <p className="text-muted-foreground text-sm">{skill.description}</p>
                    </div>
                    <button
                      onClick={() => handleDownloadSkill(skill.name)}
                      className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium rounded-lg border border-border bg-background hover:bg-secondary/50 text-foreground transition-colors shrink-0"
                    >
                      <Download className="h-3.5 w-3.5" />
                      Download
                    </button>
                  </div>
                </div>
              ))}
            </div>
          </div>
        ) : (
          <div className="rounded-xl border border-border bg-card/60 p-6">
            <div className="flex items-center gap-3 mb-2">
              <Puzzle className="h-5 w-5 text-primary" />
              <h2 className="text-xl font-semibold text-foreground">Claude Skills</h2>
            </div>
            <p className="text-muted-foreground">
              Log in to download Claude Skills for auto-activated workflows
            </p>
          </div>
        )}
      </motion.div>

      <div className="border-t border-border pt-10">
        <div className="flex items-center gap-3 mb-2">
          <div className="p-2 rounded-lg bg-primary/10 text-primary">
            <FileText className="h-5 w-5" />
          </div>
          <h2 className="text-xl font-semibold text-foreground">MCP Prompts</h2>
        </div>
        <p className="text-sm text-muted-foreground max-w-2xl">
          Prompts are templates you invoke manually in any MCP client. Unlike skills, they
          don&apos;t activate automatically &mdash; you choose when to run them.
        </p>
      </div>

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
            custom={catIdx + 3}
          >
            <div className="flex items-center gap-3 mb-6">
              <div className="p-2 rounded-lg bg-primary/10 text-primary">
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
                        <div className="w-9 h-9 rounded-lg bg-primary/10 flex items-center justify-center text-primary shrink-0">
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

      <motion.div variants={fade} initial="hidden" animate="show" custom={7}>
        <div className="rounded-xl border border-border bg-card/60 p-6">
          <h3 className="font-medium text-foreground mb-4">Tips</h3>
          <ul className="space-y-3 text-base text-muted-foreground">
            <li className="flex items-start gap-2">
              <span className="text-primary">&bull;</span>
              <span>
                <strong>Claude Skills</strong> &mdash; download and add to Claude Desktop for
                workflows that activate automatically based on conversation context
              </span>
            </li>
            <li className="flex items-start gap-2">
              <span className="text-primary">&bull;</span>
              <span>
                <strong>MCP clients</strong> (Claude Desktop, etc.) can invoke these as prompts directly &mdash; no copy/paste needed
              </span>
            </li>
            <li className="flex items-start gap-2">
              <span className="text-primary">&bull;</span>
              <span>
                <strong>Other AI assistants</strong> &mdash; download the template, paste it, and make sure Melting MCP tools are connected
              </span>
            </li>
            <li className="flex items-start gap-2">
              <span className="text-primary">&bull;</span>
              <span>
                Use <strong>&ldquo;Generate for me&rdquo;</strong> (logged in) to get a version pre-filled with your profile data
              </span>
            </li>
            <li className="flex items-start gap-2">
              <span className="text-primary">&bull;</span>
              <span>
                You can also just ask naturally &mdash;{' '}
                <code className="px-1.5 py-0.5 bg-secondary/50 rounded font-mono text-sm">
                  &ldquo;Research Stripe for me&rdquo;
                </code>{' '}
                works without any template
              </span>
            </li>
          </ul>
        </div>
      </motion.div>
    </div>
  );
}
