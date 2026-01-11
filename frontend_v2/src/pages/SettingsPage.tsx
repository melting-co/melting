import { useState } from 'react';
import {
  Plus,
  X,
  ExternalLink,
  Download,
  Upload,
  Check,
  ChevronDown,
  Edit2,
} from 'lucide-react';
import { Tabs, TabsList, TabsTrigger, TabsContent } from '@/components/ui';
import { Button, Input, Badge } from '@/components/ui';
import { mockUser } from '@/mocks';

const COMPANY_STAGES = [
  'Seed',
  'Series A',
  'Series B',
  'Series C',
  'Growth',
  'Public',
];

const COMPANY_SIZES = ['1-10', '11-50', '51-200', '201-1000', '1000+'];

export function SettingsPage() {
  return (
    <div className="max-w-4xl mx-auto px-6 py-8">
      <h1 className="text-2xl font-semibold text-primary mb-6">Settings</h1>

      <Tabs defaultValue="profile">
        <TabsList>
          <TabsTrigger value="profile">Profile</TabsTrigger>
          <TabsTrigger value="preferences">Preferences</TabsTrigger>
          <TabsTrigger value="connections">Connections</TabsTrigger>
          <TabsTrigger value="templates">Templates</TabsTrigger>
        </TabsList>

        <TabsContent value="profile">
          <ProfileTab />
        </TabsContent>

        <TabsContent value="preferences">
          <PreferencesTab />
        </TabsContent>

        <TabsContent value="connections">
          <ConnectionsTab />
        </TabsContent>

        <TabsContent value="templates">
          <TemplatesTab />
        </TabsContent>
      </Tabs>
    </div>
  );
}

function ProfileTab() {
  const profile = mockUser.profile;

  return (
    <div className="space-y-6">
      {/* Claude enhancement prompt */}
      <div className="rounded-lg border border-accent/20 bg-accent/5 p-4">
        <h3 className="text-sm font-medium text-primary mb-1">
          Enhance your profile with Claude
        </h3>
        <p className="text-xs text-secondary mb-3">
          Ask Claude: "Extract skills from my resume and generate a professional
          summary"
        </p>
        <Button variant="secondary" size="sm">
          Open Claude Desktop
          <ExternalLink className="h-3 w-3 ml-2" />
        </Button>
      </div>

      {/* About You */}
      <section className="rounded-lg border border-border bg-surface p-6">
        <h3 className="text-sm font-medium text-secondary uppercase tracking-wide mb-4">
          About You
        </h3>

        {/* Summary */}
        <div className="mb-6">
          <label className="block text-sm text-secondary mb-1.5">Summary</label>
          <div className="p-3 rounded-lg bg-elevated min-h-[80px] text-sm text-primary">
            {profile?.summary || (
              <span className="text-muted italic">
                (empty - add manually or ask Claude)
              </span>
            )}
          </div>
        </div>

        {/* Function, Seniority, Years */}
        <div className="grid grid-cols-3 gap-4 mb-6">
          <div>
            <label className="block text-sm text-secondary mb-1.5">Function</label>
            <select className="w-full px-3 py-2 rounded-md border border-border bg-surface text-sm text-primary">
              <option>{profile?.function || 'Select...'}</option>
              <option>Engineering</option>
              <option>Product</option>
              <option>Design</option>
              <option>Data</option>
            </select>
          </div>
          <div>
            <label className="block text-sm text-secondary mb-1.5">Seniority</label>
            <select className="w-full px-3 py-2 rounded-md border border-border bg-surface text-sm text-primary">
              <option>{profile?.seniority || 'Select...'}</option>
              <option>Junior</option>
              <option>Mid</option>
              <option>Senior</option>
              <option>Staff</option>
              <option>Principal</option>
            </select>
          </div>
          <div>
            <label className="block text-sm text-secondary mb-1.5">Years</label>
            <Input
              type="number"
              value={profile?.years_experience || ''}
              placeholder="0"
            />
          </div>
        </div>

        {/* Skills */}
        <div className="mb-6">
          <label className="block text-sm text-secondary mb-1.5">Skills</label>
          <div className="flex flex-wrap gap-2">
            {profile?.skills.map((skill) => (
              <Badge key={skill} variant="secondary" className="gap-1">
                {skill}
                <button className="ml-1 hover:text-primary">
                  <X className="h-3 w-3" />
                </button>
              </Badge>
            ))}
            <button className="inline-flex items-center gap-1 px-2 py-1 text-xs text-accent hover:text-accent-hover">
              <Plus className="h-3 w-3" />
              Add
            </button>
          </div>
        </div>

        {/* Goals */}
        <div>
          <label className="block text-sm text-secondary mb-1.5">Goals</label>
          <ul className="space-y-2">
            {profile?.goals.map((goal, index) => (
              <li key={index} className="flex items-start gap-2 text-sm text-primary">
                <span className="text-muted mt-1">•</span>
                <span>{goal}</span>
              </li>
            ))}
          </ul>
          <button className="inline-flex items-center gap-1 mt-2 text-xs text-accent hover:text-accent-hover">
            <Plus className="h-3 w-3" />
            Add goal
          </button>
        </div>
      </section>

      {/* Resume */}
      <section className="rounded-lg border border-border bg-surface p-6">
        <h3 className="text-sm font-medium text-secondary uppercase tracking-wide mb-4">
          Resume
        </h3>
        {profile?.resume_uploaded ? (
          <div className="flex items-center justify-between p-3 rounded-lg bg-elevated">
            <div>
              <p className="text-sm font-medium text-primary">
                resume_sarah_2024.pdf
              </p>
              <p className="text-xs text-muted">Uploaded Jan 1</p>
            </div>
            <div className="flex items-center gap-2">
              <Button variant="ghost" size="sm">
                <Upload className="h-4 w-4 mr-1" />
                Replace
              </Button>
              <Button variant="ghost" size="sm">
                <Download className="h-4 w-4 mr-1" />
                Download
              </Button>
            </div>
          </div>
        ) : (
          <div className="border-2 border-dashed border-border rounded-lg p-8 text-center">
            <p className="text-sm text-muted mb-2">Drop your resume here</p>
            <Button variant="secondary" size="sm">
              Browse
            </Button>
          </div>
        )}
      </section>
    </div>
  );
}

function PreferencesTab() {
  const profile = mockUser.profile;

  return (
    <div className="space-y-6">
      {/* Job Preferences */}
      <section className="rounded-lg border border-border bg-surface p-6">
        <h3 className="text-sm font-medium text-secondary uppercase tracking-wide mb-4">
          Job Preferences
        </h3>

        <div className="space-y-4">
          {/* Target Roles */}
          <div>
            <label className="block text-sm text-secondary mb-1.5">
              Target Roles
            </label>
            <Input
              value={profile?.target_roles.join(', ') || ''}
              placeholder="Senior Engineer, Staff Engineer"
            />
          </div>

          {/* Minimum Salary */}
          <div>
            <label className="block text-sm text-secondary mb-1.5">
              Minimum Salary
            </label>
            <Input
              value={profile?.salary_min ? `$${profile.salary_min.toLocaleString()}` : ''}
              placeholder="$150,000"
            />
          </div>

          {/* Remote Preference */}
          <div>
            <label className="block text-sm text-secondary mb-2">
              Remote Preference
            </label>
            <div className="flex items-center gap-4">
              {['remote', 'hybrid', 'onsite', 'flexible'].map((option) => (
                <label key={option} className="flex items-center gap-2 cursor-pointer">
                  <input
                    type="radio"
                    name="remote"
                    checked={profile?.remote_preference === option}
                    onChange={() => {}}
                    className="h-4 w-4 text-accent border-border"
                  />
                  <span className="text-sm text-primary capitalize">{option}</span>
                </label>
              ))}
            </div>
          </div>

          {/* Preferred Locations */}
          <div>
            <label className="block text-sm text-secondary mb-1.5">
              Preferred Locations
            </label>
            <Input
              value={profile?.preferred_locations.join(', ') || ''}
              placeholder="San Francisco, New York"
            />
          </div>
        </div>
      </section>

      {/* Company Preferences */}
      <section className="rounded-lg border border-border bg-surface p-6">
        <h3 className="text-sm font-medium text-secondary uppercase tracking-wide mb-4">
          Company Preferences
        </h3>

        {/* Stage */}
        <div className="mb-4">
          <label className="block text-sm text-secondary mb-2">Stage</label>
          <div className="flex flex-wrap gap-2">
            {COMPANY_STAGES.map((stage) => {
              const isSelected = profile?.preferred_stages.includes(stage);
              return (
                <button
                  key={stage}
                  className={`px-3 py-1.5 rounded-md text-sm border transition-colors ${
                    isSelected
                      ? 'border-accent bg-accent/10 text-accent'
                      : 'border-border text-secondary hover:border-accent/50'
                  }`}
                >
                  {stage}
                </button>
              );
            })}
          </div>
        </div>

        {/* Size */}
        <div>
          <label className="block text-sm text-secondary mb-2">Size</label>
          <div className="flex flex-wrap gap-2">
            {COMPANY_SIZES.map((size) => {
              const isSelected = profile?.preferred_sizes.includes(size);
              return (
                <button
                  key={size}
                  className={`px-3 py-1.5 rounded-md text-sm border transition-colors ${
                    isSelected
                      ? 'border-accent bg-accent/10 text-accent'
                      : 'border-border text-secondary hover:border-accent/50'
                  }`}
                >
                  {size}
                </button>
              );
            })}
          </div>
        </div>
      </section>
    </div>
  );
}

function ConnectionsTab() {
  const profile = mockUser.profile;

  return (
    <div className="space-y-6">
      {/* Gmail */}
      <section className="rounded-lg border border-border bg-surface p-6">
        <div className="flex items-start justify-between">
          <div>
            <h3 className="text-base font-medium text-primary mb-1">Gmail</h3>
            {profile?.gmail_connected ? (
              <>
                <div className="flex items-center gap-2 mb-2">
                  <Check className="h-4 w-4 text-success" />
                  <span className="text-sm text-success">Connected</span>
                </div>
                <p className="text-sm text-secondary">{mockUser.email}</p>
                <p className="text-xs text-muted mt-1">
                  Emails will be sent from this account.
                </p>
              </>
            ) : (
              <p className="text-sm text-secondary">
                Connect Gmail to send emails directly from melting.
              </p>
            )}
          </div>
          {profile?.gmail_connected ? (
            <Button variant="ghost" size="sm" className="text-error">
              Disconnect
            </Button>
          ) : (
            <Button>Connect Gmail</Button>
          )}
        </div>
      </section>

      {/* Claude MCP */}
      <section className="rounded-lg border border-border bg-surface p-6">
        <h3 className="text-base font-medium text-primary mb-2">Claude (MCP)</h3>
        <p className="text-sm text-secondary mb-4">
          Connect Claude Desktop to use AI features:
        </p>
        <ul className="space-y-2 mb-4">
          <li className="flex items-center gap-2 text-sm text-secondary">
            <span className="text-accent">•</span>
            Research companies in depth
          </li>
          <li className="flex items-center gap-2 text-sm text-secondary">
            <span className="text-accent">•</span>
            Get personalized job recommendations
          </li>
          <li className="flex items-center gap-2 text-sm text-secondary">
            <span className="text-accent">•</span>
            Generate outreach emails
          </li>
          <li className="flex items-center gap-2 text-sm text-secondary">
            <span className="text-accent">•</span>
            Enhance your profile
          </li>
        </ul>
        <Button variant="secondary">
          Setup Instructions
          <ExternalLink className="h-3 w-3 ml-2" />
        </Button>
      </section>
    </div>
  );
}

function TemplatesTab() {
  const [expandedSequence, setExpandedSequence] = useState<string | null>(
    'initial-outreach'
  );

  return (
    <div className="space-y-6">
      {/* Outreach Sequences */}
      <section>
        <div className="flex items-center justify-between mb-4">
          <div>
            <h3 className="text-sm font-medium text-secondary uppercase tracking-wide">
              Outreach Sequences
            </h3>
            <p className="text-xs text-muted mt-1">
              Default sequences for new contact enrollments.
            </p>
          </div>
          <Button variant="secondary" size="sm">
            <Plus className="h-4 w-4 mr-1" />
            New Sequence
          </Button>
        </div>

        <div className="space-y-3">
          {/* Initial Outreach Sequence */}
          <div className="rounded-lg border border-border bg-surface">
            <button
              className="w-full flex items-center justify-between p-4"
              onClick={() =>
                setExpandedSequence(
                  expandedSequence === 'initial-outreach'
                    ? null
                    : 'initial-outreach'
                )
              }
            >
              <div className="flex items-center gap-3">
                <h4 className="text-sm font-medium text-primary">
                  Initial Outreach (3 steps)
                </h4>
                <Badge variant="default">Default</Badge>
              </div>
              <ChevronDown
                className={`h-4 w-4 text-secondary transition-transform ${
                  expandedSequence === 'initial-outreach' ? 'rotate-180' : ''
                }`}
              />
            </button>

            {expandedSequence === 'initial-outreach' && (
              <div className="border-t border-border p-4 space-y-4">
                {/* Step 1 */}
                <SequenceStep
                  step={1}
                  day={0}
                  subject="Quick question about {{role}} at {{company}}"
                  preview="Hi {{first_name}}, I noticed {{company}} is hiring for {{role}}..."
                />

                {/* Step 2 */}
                <SequenceStep
                  step={2}
                  day={3}
                  subject="Re: Quick question about {{role}}"
                  preview="Hi {{first_name}}, wanted to follow up..."
                />

                {/* Step 3 */}
                <SequenceStep
                  step={3}
                  day={7}
                  subject="Re: Quick question about {{role}}"
                  preview="Hi {{first_name}}, one last note..."
                />

                <button className="inline-flex items-center gap-1 text-xs text-accent hover:text-accent-hover">
                  <Plus className="h-3 w-3" />
                  Add Step
                </button>
              </div>
            )}
          </div>

          {/* Referral Request Sequence */}
          <div className="rounded-lg border border-border bg-surface">
            <button
              className="w-full flex items-center justify-between p-4"
              onClick={() =>
                setExpandedSequence(
                  expandedSequence === 'referral-request'
                    ? null
                    : 'referral-request'
                )
              }
            >
              <div className="flex items-center gap-3">
                <h4 className="text-sm font-medium text-primary">
                  Referral Request (2 steps)
                </h4>
              </div>
              <div className="flex items-center gap-2">
                <Button variant="ghost" size="sm">
                  <Edit2 className="h-3 w-3" />
                </Button>
                <ChevronDown
                  className={`h-4 w-4 text-secondary transition-transform ${
                    expandedSequence === 'referral-request' ? 'rotate-180' : ''
                  }`}
                />
              </div>
            </button>

            {expandedSequence === 'referral-request' && (
              <div className="border-t border-border p-4 space-y-4">
                <SequenceStep
                  step={1}
                  day={0}
                  subject="Would love your perspective on {{company}}"
                  preview="Hi {{first_name}}, I saw you work at {{company}}..."
                />
                <SequenceStep
                  step={2}
                  day={5}
                  subject="Re: Would love your perspective"
                  preview="Hi {{first_name}}, just wanted to bump this..."
                />
              </div>
            )}
          </div>
        </div>
      </section>

      {/* Email Templates */}
      <section>
        <div className="flex items-center justify-between mb-4">
          <div>
            <h3 className="text-sm font-medium text-secondary uppercase tracking-wide">
              Email Templates
            </h3>
            <p className="text-xs text-muted mt-1">
              Standalone templates (not part of sequences).
            </p>
          </div>
          <Button variant="secondary" size="sm">
            <Plus className="h-4 w-4 mr-1" />
            New Template
          </Button>
        </div>

        <div className="space-y-3">
          <div className="rounded-lg border border-border bg-surface p-4 flex items-center justify-between">
            <div>
              <h4 className="text-sm font-medium text-primary">
                Interview Thank You
              </h4>
              <p className="text-xs text-muted mt-0.5">
                Subject: Thank you for the conversation
              </p>
            </div>
            <div className="flex items-center gap-2">
              <Button variant="ghost" size="sm">
                <Edit2 className="h-3 w-3" />
              </Button>
            </div>
          </div>
        </div>
      </section>
    </div>
  );
}

function SequenceStep({
  step,
  day,
  subject,
  preview,
}: {
  step: number;
  day: number;
  subject: string;
  preview: string;
}) {
  return (
    <div className="p-3 rounded-lg bg-elevated">
      <div className="flex items-center justify-between mb-2">
        <span className="text-xs font-medium text-secondary">
          Step {step}: Day {day}
        </span>
        <Button variant="ghost" size="sm">
          <Edit2 className="h-3 w-3" />
        </Button>
      </div>
      <p className="text-sm text-primary mb-1">Subject: {subject}</p>
      <p className="text-xs text-muted">{preview}</p>
    </div>
  );
}
