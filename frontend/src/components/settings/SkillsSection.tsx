import { Card, CardHeader, CardTitle, CardContent } from '@/components/ui/card';
import { TagInput } from './TagInput';

interface SkillsSectionProps {
  skills: string[];
  onChange: (skills: string[]) => void;
}

export function SkillsSection({ skills, onChange }: SkillsSectionProps) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>Skills</CardTitle>
      </CardHeader>
      <CardContent>
        <TagInput
          tags={skills}
          onChange={onChange}
          placeholder="Add skills..."
        />
      </CardContent>
    </Card>
  );
}
