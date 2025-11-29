import { Card, CardHeader, CardTitle, CardContent } from '@/components/ui/card';
import { Input } from '@/components/ui/input';
import type { Profile } from '@/types/settings';

interface ProfileSectionProps {
  profile: Profile;
  onChange: (profile: Profile) => void;
}

export function ProfileSection({ profile, onChange }: ProfileSectionProps) {
  const handleChange = (field: keyof Profile) => (e: React.ChangeEvent<HTMLInputElement>) => {
    onChange({ ...profile, [field]: e.target.value || undefined });
  };

  return (
    <Card>
      <CardHeader>
        <CardTitle>Profile</CardTitle>
      </CardHeader>
      <CardContent className="space-y-4">
        <Input
          label="Full Name"
          type="text"
          value={profile.full_name || ''}
          onChange={handleChange('full_name')}
          placeholder="Your full name"
        />
        <Input
          label="LinkedIn URL"
          type="text"
          value={profile.linkedin_url || ''}
          onChange={handleChange('linkedin_url')}
          placeholder="linkedin.com/in/your-profile"
        />
        <Input
          label="GitHub Username"
          type="text"
          value={profile.github_username || ''}
          onChange={handleChange('github_username')}
          placeholder="your-github-username"
        />
      </CardContent>
    </Card>
  );
}
