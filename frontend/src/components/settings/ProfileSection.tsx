import { CollapsibleCard } from '@/components/ui/collapsible-card';
import { Input } from '@/components/ui/input';
import type { UserInfo } from '@/types/settings';

interface ProfileSectionProps {
  userInfo: UserInfo;
  onChange: (userInfo: UserInfo) => void;
}

export function ProfileSection({ userInfo, onChange }: ProfileSectionProps) {
  const handleChange = (field: keyof UserInfo) => (e: React.ChangeEvent<HTMLInputElement>) => {
    onChange({ ...userInfo, [field]: e.target.value || undefined });
  };

  return (
    <CollapsibleCard title="Profile">
      <div className="space-y-4">
        <div className="grid grid-cols-2 gap-4">
          <Input
            label="First Name"
            type="text"
            value={userInfo.first_name || ''}
            onChange={handleChange('first_name')}
            placeholder="Your first name"
          />
          <Input
            label="Last Name"
            type="text"
            value={userInfo.last_name || ''}
            onChange={handleChange('last_name')}
            placeholder="Your last name"
          />
        </div>
        <Input
          label="LinkedIn URL"
          type="text"
          value={userInfo.linkedin_url || ''}
          onChange={handleChange('linkedin_url')}
          placeholder="linkedin.com/in/your-profile"
        />
        <Input
          label="GitHub Username"
          type="text"
          value={userInfo.github_username || ''}
          onChange={handleChange('github_username')}
          placeholder="your-github-username"
        />
      </div>
    </CollapsibleCard>
  );
}
