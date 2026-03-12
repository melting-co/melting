import { useState, useEffect } from 'react';
import { motion } from 'framer-motion';
import { Link } from 'react-router-dom';
import {
  Download,
  Bot,
  ArrowRight,
  Sparkles,
  Play,
} from 'lucide-react';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui';
import { VideoEmbed } from '@/components/ui/video-embed';
import { useAuth } from '@/contexts/AuthContext';
import { useAuthenticatedFetch } from '@/hooks/useAuthenticatedFetch';

const fade = {
  hidden: { opacity: 0, y: 12 },
  show: (i: number) => ({ opacity: 1, y: 0, transition: { delay: i * 0.08, duration: 0.4 } }),
};

interface SkillData {
  name: string;
  description: string;
  has_references: boolean;
}

export function SkillsPage() {
  const { isAuthenticated } = useAuth();
  const authenticatedFetch = useAuthenticatedFetch();
  const [skills, setSkills] = useState<SkillData[]>([]);

  useEffect(() => {
    if (!isAuthenticated) return;
    authenticatedFetch<{ data: { skills: SkillData[] } }>('/api/skills')
      .then((data) => setSkills(data.data?.skills || []))
      .catch(() => {});
  }, [isAuthenticated]);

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

  return (
    <div className="space-y-12">
      {/* Hero */}
      <motion.div variants={fade} initial="hidden" animate="show" custom={0} className="space-y-4">
        <Badge variant="secondary" className="text-primary border-primary/30 bg-primary/20">Claude Only</Badge>
        <h1 className="text-4xl font-bold tracking-tight text-foreground" style={{ fontFamily: "'Syne', sans-serif" }}>
          Skills
        </h1>
        <p className="text-lg text-muted-foreground leading-relaxed max-w-2xl">
          Skills are pre-built workflows that Claude runs automatically. Instead of telling Claude
          exactly what to do step by step, skills teach it entire workflows — so it
          just handles things for you.
        </p>
      </motion.div>

      {/* What are Skills */}
      <motion.div variants={fade} initial="hidden" animate="show" custom={1}>
        <h2 className="text-2xl font-bold text-foreground mb-4" style={{ fontFamily: "'Syne', sans-serif" }}>
          What are Skills?
        </h2>
        <div className="rounded-xl border border-border bg-card/40 p-6 space-y-4">
          <p className="text-muted-foreground leading-relaxed">
            Think of skills like <strong className="text-foreground">playbooks for your AI assistant</strong>. When you ask
            Claude to do something — like "research Stripe" or "help me apply to this job" — it doesn't just
            wing it. It follows a detailed workflow that knows every step, every tool to call, and the best order to do things.
          </p>
          <p className="text-muted-foreground leading-relaxed">
            Skills are specific to <strong className="text-foreground">Claude</strong> — they work in both Claude Desktop and Claude.ai on the web. They activate automatically
            based on your conversation — you don't need to invoke them manually. Claude recognizes what
            you're trying to do and runs the right skill.
          </p>
        </div>
      </motion.div>

      {/* Skills vs just chatting */}
      <motion.div variants={fade} initial="hidden" animate="show" custom={2}>
        <h2 className="text-2xl font-bold text-foreground mb-4" style={{ fontFamily: "'Syne', sans-serif" }}>
          Why use Skills?
        </h2>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div className="rounded-xl border border-border bg-card/40 p-5 space-y-3">
            <h3 className="font-semibold text-muted-foreground">Without Skills</h3>
            <ul className="space-y-2 text-sm text-muted-foreground">
              <li className="flex items-start gap-2">
                <span className="text-muted-foreground/50 mt-0.5">-</span>
                <span>You tell Claude each step manually</span>
              </li>
              <li className="flex items-start gap-2">
                <span className="text-muted-foreground/50 mt-0.5">-</span>
                <span>Claude might miss steps or do them in the wrong order</span>
              </li>
              <li className="flex items-start gap-2">
                <span className="text-muted-foreground/50 mt-0.5">-</span>
                <span>You need to know which tools are available</span>
              </li>
              <li className="flex items-start gap-2">
                <span className="text-muted-foreground/50 mt-0.5">-</span>
                <span>Results vary based on how you prompt</span>
              </li>
            </ul>
          </div>
          <div className="rounded-xl border border-primary/30 bg-primary/10 p-5 space-y-3">
            <h3 className="font-semibold text-foreground">With Skills</h3>
            <ul className="space-y-2 text-sm text-muted-foreground">
              <li className="flex items-start gap-2">
                <span className="text-primary mt-0.5">+</span>
                <span>Claude follows a proven workflow automatically</span>
              </li>
              <li className="flex items-start gap-2">
                <span className="text-primary mt-0.5">+</span>
                <span>Every step happens in the right order</span>
              </li>
              <li className="flex items-start gap-2">
                <span className="text-primary mt-0.5">+</span>
                <span>You just describe what you want in plain English</span>
              </li>
              <li className="flex items-start gap-2">
                <span className="text-primary mt-0.5">+</span>
                <span>Consistent, thorough results every time</span>
              </li>
            </ul>
          </div>
        </div>
      </motion.div>

      {/* Setup Guide */}
      <motion.div variants={fade} initial="hidden" animate="show" custom={3}>
        <h2 className="text-2xl font-bold text-foreground mb-4" style={{ fontFamily: "'Syne', sans-serif" }}>
          How to add Skills
        </h2>

        {/* Video Walkthrough */}
        <div className="space-y-3 mb-6">
          <div className="flex items-center gap-2 text-sm text-muted-foreground">
            <Play className="w-4 h-4" />
            <span>Watch the setup walkthrough</span>
          </div>
          <VideoEmbed videoId="VZXmkNbSJ1Z" title="Setting up Melting Skills in Claude" />
        </div>

        <div className="space-y-4">
          {/* Step 1 - shared */}
          <div className="rounded-xl border border-primary/30 bg-primary/10 p-6">
            <div className="flex items-start gap-3">
              <span className="flex items-center justify-center w-6 h-6 rounded-full bg-primary/20 text-primary text-xs font-bold shrink-0">
                1
              </span>
              <p className="text-sm text-muted-foreground">
                Download a skill .zip file below (or download all at once)
              </p>
            </div>
          </div>

          {/* Steps 2-3 - platform-specific */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div className="rounded-xl border border-primary/30 bg-primary/10 p-6 space-y-4">
              <p className="text-xs font-semibold text-primary uppercase tracking-wide">Claude Desktop</p>
              <div className="flex items-start gap-3">
                <span className="flex items-center justify-center w-6 h-6 rounded-full bg-primary/20 text-primary text-xs font-bold shrink-0">
                  2
                </span>
                <p className="text-sm text-muted-foreground">
                  Go to <strong className="text-foreground">Settings</strong> &rarr; <strong className="text-foreground">Capabilities</strong>
                </p>
              </div>
              <div className="flex items-start gap-3">
                <span className="flex items-center justify-center w-6 h-6 rounded-full bg-primary/20 text-primary text-xs font-bold shrink-0">
                  3
                </span>
                <p className="text-sm text-muted-foreground">
                  Scroll to <strong className="text-foreground">Skills</strong> and click <strong className="text-foreground">Go to Customize</strong>
                </p>
              </div>
            </div>
            <div className="rounded-xl border border-primary/30 bg-primary/10 p-6 space-y-4">
              <p className="text-xs font-semibold text-primary uppercase tracking-wide">Claude.ai (Web)</p>
              <div className="flex items-start gap-3">
                <span className="flex items-center justify-center w-6 h-6 rounded-full bg-primary/20 text-primary text-xs font-bold shrink-0">
                  2
                </span>
                <p className="text-sm text-muted-foreground">
                  Open the <strong className="text-foreground">sidebar</strong> and click <strong className="text-foreground">Customize</strong>
                </p>
              </div>
              <div className="flex items-start gap-3">
                <span className="flex items-center justify-center w-6 h-6 rounded-full bg-primary/20 text-primary text-xs font-bold shrink-0">
                  3
                </span>
                <p className="text-sm text-muted-foreground">
                  Click <strong className="text-foreground">Skills</strong>
                </p>
              </div>
            </div>
          </div>

          {/* Steps 4-5 - shared */}
          <div className="rounded-xl border border-primary/30 bg-primary/10 p-6 space-y-4">
            <div className="flex items-start gap-3">
              <span className="flex items-center justify-center w-6 h-6 rounded-full bg-primary/20 text-primary text-xs font-bold shrink-0">
                4
              </span>
              <p className="text-sm text-muted-foreground">
                Click the <strong className="text-foreground">+</strong> button and upload the .zip file
              </p>
            </div>
            <div className="flex items-start gap-3">
              <span className="flex items-center justify-center w-6 h-6 rounded-full bg-primary/20 text-primary text-xs font-bold shrink-0">
                5
              </span>
              <p className="text-sm text-muted-foreground">
                Make sure the <Link to="/docs/ai-agent/getting-started" className="text-primary hover:underline">Melting MCP server is connected</Link> so skills can call Melting tools
              </p>
            </div>
          </div>
        </div>
      </motion.div>

      {/* Skills List */}
      <motion.div variants={fade} initial="hidden" animate="show" custom={4}>
        <div className="flex items-center justify-between mb-6">
          <h2 className="text-2xl font-bold text-foreground" style={{ fontFamily: "'Syne', sans-serif" }}>
            Available Skills
          </h2>
          {isAuthenticated && skills.length > 0 && (
            <button
              onClick={handleDownloadAllSkills}
              className="inline-flex items-center gap-2 px-4 py-2 text-sm font-medium rounded-lg bg-primary text-primary-foreground hover:bg-primary/90 transition-colors"
            >
              <Download className="h-4 w-4" />
              Download All
            </button>
          )}
        </div>

        {isAuthenticated ? (
          <div className="space-y-3">
            {skills.map((skill) => (
              <div
                key={skill.name}
                className="rounded-xl border border-border bg-card/60 p-5"
              >
                <div className="flex items-start justify-between gap-4">
                  <div className="flex items-start gap-3 flex-1 min-w-0">
                    <div className="w-9 h-9 rounded-lg bg-primary/20 flex items-center justify-center text-primary shrink-0 mt-0.5">
                      <Bot className="h-4 w-4" />
                    </div>
                    <div className="flex-1 min-w-0">
                      <div className="flex items-center gap-2 mb-1">
                        <h3 className="font-medium text-foreground">{skill.name}</h3>
                        {skill.has_references && (
                          <Badge variant="secondary" className="text-[10px]">
                            + Reference docs
                          </Badge>
                        )}
                      </div>
                      <p className="text-muted-foreground text-sm">{skill.description}</p>
                    </div>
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
        ) : (
          <div className="rounded-xl border border-border bg-card/60 p-8 text-center">
            <Sparkles className="h-8 w-8 text-primary mx-auto mb-3" />
            <h3 className="font-semibold text-foreground mb-2">Log in to download Skills</h3>
            <p className="text-sm text-muted-foreground mb-4 max-w-md mx-auto">
              Create a Melting account or log in to download Skills for Claude.
            </p>
            <Button asChild size="sm">
              <Link to="/login">Log In</Link>
            </Button>
          </div>
        )}
      </motion.div>

      {/* Not using Claude? */}
      <motion.div variants={fade} initial="hidden" animate="show" custom={5}>
        <div className="rounded-xl border border-border bg-card/40 p-6">
          <h3 className="font-semibold text-foreground mb-2">Not using Claude?</h3>
          <p className="text-sm text-muted-foreground leading-relaxed mb-3">
            Skills are currently only available for Claude. If you're using ChatGPT,
            you can still use all of Melting's capabilities through{' '}
            <Link to="/docs/ai-agent/tools" className="text-primary hover:underline">MCP Tools</Link> and{' '}
            <Link to="/docs/ai-agent/workflows" className="text-primary hover:underline">Prompts</Link>.
          </p>
          <div className="flex gap-3">
            <Link
              to="/docs/ai-agent/tools"
              className="inline-flex items-center gap-1 text-sm text-primary hover:underline"
            >
              View MCP Tools <ArrowRight className="h-3 w-3" />
            </Link>
            <Link
              to="/docs/ai-agent/workflows"
              className="inline-flex items-center gap-1 text-sm text-primary hover:underline"
            >
              View Prompts <ArrowRight className="h-3 w-3" />
            </Link>
          </div>
        </div>
      </motion.div>
    </div>
  );
}
