import { useState } from 'react';
import { Dialog, DialogHeader, DialogTitle, DialogDescription, DialogContent } from '@/components/ui/dialog';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Textarea } from '@/components/ui/textarea';
import { Spinner } from '@/components/ui/spinner';
import { useToast } from '@/contexts/ToastContext';
import { API_ENDPOINTS } from '@/lib/constants';
import type { JobSearchStage, Urgency, CurrentStatus } from '@/types/application';

interface SignUpModalProps {
  open: boolean;
  onClose: () => void;
}

const JOB_SEARCH_OPTIONS = [
  { value: 'actively_interviewing', label: 'Actively interviewing' },
  { value: 'casually_looking', label: 'Casually looking' },
  { value: 'starting_soon', label: 'Starting my search soon' },
  { value: 'just_exploring', label: 'Just exploring' },
] as const;

const URGENCY_OPTIONS = [
  { value: 'asap', label: 'Need a job ASAP' },
  { value: 'within_3_months', label: 'Within 3 months' },
  { value: 'just_exploring', label: 'Just exploring options' },
] as const;

const STATUS_OPTIONS = [
  { value: 'employed', label: 'Employed' },
  { value: 'unemployed', label: 'Unemployed' },
  { value: 'freelancing', label: 'Freelancing / Consulting' },
  { value: 'student', label: 'Student' },
] as const;

export function SignUpModal({ open, onClose }: SignUpModalProps) {
  const { toast } = useToast();
  const [name, setName] = useState('');
  const [email, setEmail] = useState('');
  const [linkedin, setLinkedin] = useState('');
  const [searchStage, setSearchStage] = useState<JobSearchStage | ''>('');
  const [urgency, setUrgency] = useState<Urgency | ''>('');
  const [status, setStatus] = useState<CurrentStatus | ''>('');
  const [source, setSource] = useState('');
  const [extra, setExtra] = useState('');
  const [submitting, setSubmitting] = useState(false);

  const chipClass = (selected: boolean) =>
    `px-4 py-3 rounded-lg border text-sm text-left transition-all cursor-pointer ${
      selected
        ? 'border-accent bg-accent/10 text-foreground'
        : 'border-border bg-muted/30 text-muted-foreground hover:border-muted-foreground/50'
    }`;

  const handleSubmit = async () => {
    if (!name.trim() || !email.trim()) {
      toast({
        title: 'Missing information',
        description: 'Please fill in your name and email.',
        variant: 'error',
      });
      return;
    }
    if (!searchStage || !urgency || !status) {
      toast({
        title: 'Missing information',
        description: 'Please answer all required questions.',
        variant: 'error',
      });
      return;
    }

    setSubmitting(true);

    try {
      const response = await fetch(API_ENDPOINTS.APPLICATIONS.SUBMIT, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          email: email.trim(),
          name: name.trim(),
          linkedin_url: linkedin.trim() || null,
          job_search_stage: searchStage,
          urgency: urgency,
          current_status: status,
          referral_source: source.trim() || null,
          additional_info: extra.trim() || null,
        }),
      });

      const data = await response.json();

      if (response.ok) {
        toast({
          title: 'Application submitted!',
          description: "We'll review your application and get back to you soon.",
          variant: 'success',
        });
        onClose();
        // Reset form
        setName('');
        setEmail('');
        setLinkedin('');
        setSearchStage('');
        setUrgency('');
        setStatus('');
        setSource('');
        setExtra('');
      } else {
        toast({
          title: 'Submission failed',
          description: data.message || 'Something went wrong. Please try again.',
          variant: 'error',
        });
      }
    } catch {
      toast({
        title: 'Error',
        description: 'Unable to connect to the server. Please try again.',
        variant: 'error',
      });
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <Dialog open={open} onClose={onClose} className="max-w-xl">
      <DialogHeader onClose={onClose}>
        <DialogTitle>Sign up for Melting</DialogTitle>
        <DialogDescription>Quick application - takes less than a minute.</DialogDescription>
      </DialogHeader>

      <DialogContent className="space-y-6 max-h-[70vh] overflow-y-auto">
        {/* Name & Email */}
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <Input
            label="Full Name"
            placeholder="Jane Doe"
            value={name}
            onChange={(e) => setName(e.target.value)}
            disabled={submitting}
          />
          <Input
            label="Email"
            type="email"
            placeholder="jane@example.com"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            disabled={submitting}
          />
        </div>

        {/* LinkedIn */}
        <Input
          label="LinkedIn URL (optional)"
          placeholder="https://linkedin.com/in/janedoe"
          value={linkedin}
          onChange={(e) => setLinkedin(e.target.value)}
          disabled={submitting}
        />

        {/* Job search stage */}
        <div className="space-y-3">
          <label className="text-sm font-medium text-foreground">
            Where are you in your job search?
          </label>
          <div className="grid grid-cols-2 gap-2">
            {JOB_SEARCH_OPTIONS.map((opt) => (
              <button
                key={opt.value}
                type="button"
                className={chipClass(searchStage === opt.value)}
                onClick={() => setSearchStage(searchStage === opt.value ? '' : opt.value)}
                disabled={submitting}
              >
                {opt.label}
              </button>
            ))}
          </div>
        </div>

        {/* Urgency */}
        <div className="space-y-3">
          <label className="text-sm font-medium text-foreground">
            How urgently do you need a new role?
          </label>
          <div className="grid grid-cols-2 gap-2">
            {URGENCY_OPTIONS.map((opt) => (
              <button
                key={opt.value}
                type="button"
                className={chipClass(urgency === opt.value)}
                onClick={() => setUrgency(urgency === opt.value ? '' : opt.value)}
                disabled={submitting}
              >
                {opt.label}
              </button>
            ))}
          </div>
        </div>

        {/* Current status */}
        <div className="space-y-3">
          <label className="text-sm font-medium text-foreground">What's your current status?</label>
          <div className="grid grid-cols-2 gap-2">
            {STATUS_OPTIONS.map((opt) => (
              <button
                key={opt.value}
                type="button"
                className={chipClass(status === opt.value)}
                onClick={() => setStatus(status === opt.value ? '' : opt.value)}
                disabled={submitting}
              >
                {opt.label}
              </button>
            ))}
          </div>
        </div>

        {/* Source */}
        <Input
          label="How did you hear about us? (optional)"
          placeholder="Friend, Twitter, LinkedIn, etc."
          value={source}
          onChange={(e) => setSource(e.target.value)}
          disabled={submitting}
        />

        {/* Extra */}
        <div className="space-y-1.5">
          <label className="text-sm font-medium text-foreground">
            Anything else you'd like to share? (optional)
          </label>
          <Textarea
            placeholder="Tell us anything else that might be helpful..."
            value={extra}
            onChange={(e) => setExtra(e.target.value)}
            disabled={submitting}
            rows={3}
          />
        </div>

        <Button
          className="w-full glow-primary"
          size="lg"
          onClick={handleSubmit}
          disabled={submitting}
        >
          {submitting ? (
            <>
              <Spinner size="sm" />
              Submitting...
            </>
          ) : (
            'Submit Application'
          )}
        </Button>
      </DialogContent>
    </Dialog>
  );
}
