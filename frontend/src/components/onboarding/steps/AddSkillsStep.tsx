/**
 * AddSkillsStep
 *
 * Step 5 in the onboarding flow. Shows available skills with download buttons,
 * platform-specific install instructions, and a bulk "Download All" button.
 * Always skippable (canProceed defaults to true).
 */

import { useState, useEffect } from 'react';
import { Download, Bot, ArrowRight } from 'lucide-react';
import { Link } from 'react-router-dom';
import { useAuthenticatedFetch } from '@/hooks/useAuthenticatedFetch';

interface SkillData {
  name: string;
  description: string;
  has_references: boolean;
}

export function AddSkillsStep() {
  const authenticatedFetch = useAuthenticatedFetch();
  const [skills, setSkills] = useState<SkillData[]>([]);

  useEffect(() => {
    authenticatedFetch<{ data: { skills: SkillData[] } }>('/api/skills')
      .then((data) => setSkills(data.data?.skills || []))
      .catch(() => {});
  }, []);

  const handleDownloadSkill = async (skillName: string) => {
    const response = await fetch(`/api/skills/${skillName}/download`, { credentials: 'include' });
    const blob = await response.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `${skillName}.skill`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const handleDownloadAll = async () => {
    const response = await fetch('/api/skills/download', { credentials: 'include' });
    const blob = await response.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = 'melting-skills.skill';
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div data-step="add_skills" className="space-y-6">
      {/* Heading */}
      <div>
        <h2 className="text-lg font-semibold text-foreground mb-1">
          Add Skills to Claude
        </h2>
        <p className="text-sm text-muted-foreground">
          Skills give Claude step-by-step playbooks for job hunting — onboarding, outreach, research, and more.
        </p>
      </div>

      {/* Platform instructions */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        <div className="rounded-lg border border-primary/30 bg-primary/10 p-4 space-y-3">
          <p className="text-xs font-semibold text-primary uppercase tracking-wide">Claude Desktop</p>
          <p className="text-sm text-muted-foreground">
            Download <strong className="text-foreground">melting-skills.skill</strong> and double-click it — Claude imports all skills at once.
          </p>
          <button
            type="button"
            onClick={handleDownloadAll}
            className="inline-flex items-center gap-2 px-3 py-2 text-xs font-medium rounded-lg bg-primary text-primary-foreground hover:bg-primary/90 transition-colors w-full justify-center"
          >
            <Download className="h-3.5 w-3.5" />
            Download All Skills (.skill)
          </button>
        </div>
        <div className="rounded-lg border border-border bg-elevated p-4 space-y-3">
          <p className="text-xs font-semibold text-muted-foreground uppercase tracking-wide">Claude.ai (Web)</p>
          <p className="text-sm text-muted-foreground">
            Download individual <strong className="text-foreground">.skill</strong> files below, then go to{' '}
            <strong className="text-foreground">Settings → Customize → Skills → +</strong> and upload one at a time.
          </p>
        </div>
      </div>

      {/* Skills list */}
      {skills.length > 0 && (
        <div className="space-y-2">
          {skills.map((skill) => (
            <div
              key={skill.name}
              className="rounded-lg border border-border bg-elevated p-4"
            >
              <div className="flex items-start justify-between gap-4">
                <div className="flex items-start gap-3 flex-1 min-w-0">
                  <div className="w-8 h-8 rounded-lg bg-primary/20 flex items-center justify-center text-primary shrink-0">
                    <Bot className="h-3.5 w-3.5" />
                  </div>
                  <div className="flex-1 min-w-0">
                    <p className="text-sm font-medium text-foreground">{skill.name}</p>
                    <p className="text-xs text-muted-foreground mt-0.5">{skill.description}</p>
                  </div>
                </div>
                <button
                  type="button"
                  onClick={() => handleDownloadSkill(skill.name)}
                  className="inline-flex items-center gap-1.5 px-2.5 py-1.5 text-xs font-medium rounded-lg border border-border bg-background hover:bg-secondary/50 text-foreground transition-colors shrink-0"
                >
                  <Download className="h-3 w-3" />
                  Download
                </button>
              </div>
            </div>
          ))}
        </div>
      )}

      {/* Link to full guide */}
      <Link
        to="/docs/skills"
        className="inline-flex items-center gap-1 text-sm text-primary hover:underline"
      >
        See full setup guide <ArrowRight className="h-3 w-3" />
      </Link>

      <p className="text-center text-xs text-muted-foreground">
        You can also add skills later from the{' '}
        <Link to="/docs/skills" className="text-primary hover:underline">Skills docs page</Link>.
      </p>
    </div>
  );
}
