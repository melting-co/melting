import { CollapsibleCard } from '@/components/ui/collapsible-card';
import { TagInput } from './TagInput';

interface SkillsSectionProps {
  skills: string[];
  onChange: (skills: string[]) => void;
}

export function SkillsSection({ skills, onChange }: SkillsSectionProps) {
  return (
    <CollapsibleCard title="Skills">
      <TagInput
        tags={skills}
        onChange={onChange}
        placeholder="Add skills..."
      />
    </CollapsibleCard>
  );
}
