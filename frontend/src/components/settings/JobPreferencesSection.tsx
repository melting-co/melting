import { Card, CardHeader, CardTitle, CardContent } from '@/components/ui/card';
import { Input } from '@/components/ui/input';
import { TagInput } from './TagInput';
import type { JobPreferences } from '@/types/settings';

interface JobPreferencesSectionProps {
  preferences: JobPreferences;
  onChange: (preferences: JobPreferences) => void;
}

export function JobPreferencesSection({ preferences, onChange }: JobPreferencesSectionProps) {
  const handleTitlesChange = (titles: string[]) => {
    onChange({ ...preferences, titles });
  };

  const handleLocationsChange = (locations: string[]) => {
    onChange({ ...preferences, locations });
  };

  const handleSalaryChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const value = e.target.value.replace(/[^0-9]/g, '');
    onChange({ ...preferences, salaryMin: value ? parseInt(value, 10) : undefined });
  };

  return (
    <Card>
      <CardHeader>
        <CardTitle>Job Preferences</CardTitle>
      </CardHeader>
      <CardContent className="space-y-4">
        <div>
          <label className="block text-sm font-medium text-primary mb-1.5">
            Target Titles
          </label>
          <TagInput
            tags={preferences.titles}
            onChange={handleTitlesChange}
            placeholder="Add job titles..."
          />
        </div>
        <div className="grid grid-cols-2 gap-4">
          <Input
            label="Minimum Salary"
            type="text"
            value={preferences.salaryMin ? `$${preferences.salaryMin.toLocaleString()}` : ''}
            onChange={handleSalaryChange}
            placeholder="$150,000"
          />
          <div>
            <label className="block text-sm font-medium text-primary mb-1.5">
              Locations
            </label>
            <TagInput
              tags={preferences.locations}
              onChange={handleLocationsChange}
              placeholder="Add locations..."
            />
          </div>
        </div>
      </CardContent>
    </Card>
  );
}
