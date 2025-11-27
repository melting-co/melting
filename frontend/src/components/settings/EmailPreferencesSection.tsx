import { Card, CardHeader, CardTitle, CardContent } from '@/components/ui/card';
import { Textarea } from '@/components/ui/textarea';
import { cn } from '@/lib/utils';
import type { EmailPreferences } from '@/types/settings';

interface EmailPreferencesSectionProps {
  preferences: EmailPreferences;
  onChange: (preferences: EmailPreferences) => void;
}

const toneOptions: { value: EmailPreferences['tone']; label: string }[] = [
  { value: 'professional', label: 'Professional' },
  { value: 'friendly', label: 'Friendly' },
  { value: 'casual', label: 'Casual' },
];

export function EmailPreferencesSection({ preferences, onChange }: EmailPreferencesSectionProps) {
  const handleToneChange = (tone: EmailPreferences['tone']) => {
    onChange({ ...preferences, tone });
  };

  const handleSignatureChange = (e: React.ChangeEvent<HTMLTextAreaElement>) => {
    onChange({ ...preferences, signature: e.target.value });
  };

  return (
    <Card>
      <CardHeader>
        <CardTitle>Email Preferences</CardTitle>
      </CardHeader>
      <CardContent className="space-y-4">
        <div>
          <label className="block text-sm font-medium text-primary mb-2">
            Tone
          </label>
          <div className="flex gap-4">
            {toneOptions.map((option) => (
              <label
                key={option.value}
                className="flex items-center gap-2 cursor-pointer"
              >
                <input
                  type="radio"
                  name="tone"
                  value={option.value}
                  checked={preferences.tone === option.value}
                  onChange={() => handleToneChange(option.value)}
                  className={cn(
                    'h-4 w-4 border-border text-accent',
                    'focus:ring-accent focus:ring-offset-background'
                  )}
                />
                <span className="text-sm text-primary">{option.label}</span>
              </label>
            ))}
          </div>
        </div>
        <div>
          <label className="block text-sm font-medium text-primary mb-1.5">
            Email Signature
          </label>
          <Textarea
            value={preferences.signature || ''}
            onChange={handleSignatureChange}
            placeholder="Your email signature..."
            rows={4}
          />
        </div>
      </CardContent>
    </Card>
  );
}
