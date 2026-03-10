import { useState, type FormEvent } from 'react';
import { Link } from 'react-router-dom';
import { Check } from 'lucide-react';
import { useToast } from '@/contexts/ToastContext';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Textarea } from '@/components/ui/textarea';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Spinner } from '@/components/ui/spinner';
import { API_ENDPOINTS } from '@/lib/constants';
import type { JobSearchStage, Urgency, CurrentStatus } from '@/types/application';

interface FormData {
  email: string;
  name: string;
  linkedin_url: string;
  job_search_stage: JobSearchStage | '';
  urgency: Urgency | '';
  current_status: CurrentStatus | '';
  referral_source: string;
  additional_info: string;
}

// Option configurations
const JOB_SEARCH_STAGE_OPTIONS: { value: JobSearchStage; label: string }[] = [
  { value: 'actively_interviewing', label: 'Actively interviewing' },
  { value: 'casually_looking', label: 'Casually looking' },
  { value: 'starting_soon', label: 'Starting my search soon' },
  { value: 'just_exploring', label: 'Just exploring' },
];

const URGENCY_OPTIONS: { value: Urgency; label: string }[] = [
  { value: 'asap', label: 'Need a job ASAP' },
  { value: 'within_3_months', label: 'Within 3 months' },
  { value: 'just_exploring', label: 'Just exploring options' },
];

const CURRENT_STATUS_OPTIONS: { value: CurrentStatus; label: string }[] = [
  { value: 'employed', label: 'Employed' },
  { value: 'unemployed', label: 'Unemployed' },
  { value: 'freelancing', label: 'Freelancing / Consulting' },
  { value: 'student', label: 'Student' },
];

interface RadioGroupProps<T extends string> {
  name: string;
  label: string;
  options: { value: T; label: string }[];
  value: T | '';
  onChange: (value: T) => void;
  disabled?: boolean;
}

function RadioGroup<T extends string>({
  name,
  label,
  options,
  value,
  onChange,
  disabled,
}: RadioGroupProps<T>) {
  return (
    <div className="space-y-3">
      <label className="block text-sm font-medium text-foreground">{label}</label>
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
        {options.map((option) => {
          const isSelected = value === option.value;
          return (
            <label
              key={option.value}
              className={`
                relative flex items-center justify-between px-4 py-3 rounded-lg border-2 cursor-pointer transition-all
                ${isSelected
                  ? 'border-accent bg-accent/10'
                  : 'border-border hover:border-muted'
                }
                ${disabled ? 'opacity-50 cursor-not-allowed' : ''}
              `}
            >
              <input
                type="radio"
                name={name}
                value={option.value}
                checked={isSelected}
                onChange={() => onChange(option.value)}
                disabled={disabled}
                className="sr-only"
              />
              <span className={`text-sm ${isSelected ? 'text-foreground font-medium' : 'text-muted-foreground'}`}>
                {option.label}
              </span>
              {isSelected && (
                <Check className="h-4 w-4 text-accent flex-shrink-0" />
              )}
            </label>
          );
        })}
      </div>
    </div>
  );
}

export function ApplyPage() {
  const { toast } = useToast();

  const [formData, setFormData] = useState<FormData>({
    email: '',
    name: '',
    linkedin_url: '',
    job_search_stage: '',
    urgency: '',
    current_status: '',
    referral_source: '',
    additional_info: '',
  });
  const [isLoading, setIsLoading] = useState(false);
  const [isSubmitted, setIsSubmitted] = useState(false);

  const updateField = (field: keyof FormData) => (
    e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement>
  ) => {
    setFormData(prev => ({ ...prev, [field]: e.target.value }));
  };

  const updateRadio = <T extends string>(field: keyof FormData) => (value: T) => {
    setFormData(prev => ({ ...prev, [field]: value }));
  };

  const isFormValid = () => {
    return (
      formData.email.trim() &&
      formData.name.trim() &&
      formData.job_search_stage &&
      formData.urgency &&
      formData.current_status
    );
  };

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setIsLoading(true);

    try {
      const response = await fetch(API_ENDPOINTS.APPLICATIONS.SUBMIT, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          email: formData.email.trim(),
          name: formData.name.trim(),
          linkedin_url: formData.linkedin_url.trim() || null,
          job_search_stage: formData.job_search_stage,
          urgency: formData.urgency,
          current_status: formData.current_status,
          referral_source: formData.referral_source.trim() || null,
          additional_info: formData.additional_info.trim() || null,
        }),
      });

      const data = await response.json();

      if (response.ok) {
        setIsSubmitted(true);
        toast({
          title: 'Application submitted!',
          description: "We'll review your application and get back to you soon.",
          variant: 'success',
        });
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
      setIsLoading(false);
    }
  };

  if (isSubmitted) {
    return (
      <div className="min-h-screen bg-background flex items-center justify-center p-4">
        <Card className="w-full max-w-md">
          <CardHeader className="text-center">
            <CardTitle className="text-2xl">Application Received!</CardTitle>
            <CardDescription>
              Thanks for applying, {formData.name.split(' ')[0]}!
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <p className="text-sm text-muted-foreground text-center">
              We'll review your application and reach out to {formData.email} soon.
            </p>
            <Button variant="outline" className="w-full" asChild>
              <Link to="/">Back to Home</Link>
            </Button>
          </CardContent>
        </Card>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-background py-8 px-4">
      <div className="max-w-xl mx-auto">
        {/* Header with logo */}
        <div className="flex items-center justify-center mb-8">
          <Link to="/" className="flex items-center">
            <img src="/melting-logo.svg" alt="Melting" className="h-8 w-8" />
            <span className="text-xl font-semibold text-foreground -ml-0.5">elting</span>
          </Link>
        </div>

        <Card>
          <CardHeader className="text-center">
            <CardTitle className="text-2xl">Request Access</CardTitle>
            <CardDescription>
              Quick application - takes less than a minute.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <form onSubmit={handleSubmit} className="space-y-6">
              {/* Basic Info */}
              <div className="space-y-4">
                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  <Input
                    label="Full Name"
                    type="text"
                    placeholder="Jane Doe"
                    value={formData.name}
                    onChange={updateField('name')}
                    disabled={isLoading}
                  />
                  <Input
                    label="Email"
                    type="email"
                    placeholder="jane@example.com"
                    value={formData.email}
                    onChange={updateField('email')}
                    disabled={isLoading}
                  />
                </div>
                <Input
                  label="LinkedIn URL (optional)"
                  type="url"
                  placeholder="https://linkedin.com/in/janedoe"
                  value={formData.linkedin_url}
                  onChange={updateField('linkedin_url')}
                  disabled={isLoading}
                />
              </div>

              {/* Multiple Choice Questions */}
              <div className="space-y-6 pt-2">
                <RadioGroup
                  name="job_search_stage"
                  label="Where are you in your job search?"
                  options={JOB_SEARCH_STAGE_OPTIONS}
                  value={formData.job_search_stage}
                  onChange={updateRadio<JobSearchStage>('job_search_stage')}
                  disabled={isLoading}
                />

                <RadioGroup
                  name="urgency"
                  label="How urgently do you need a new role?"
                  options={URGENCY_OPTIONS}
                  value={formData.urgency}
                  onChange={updateRadio<Urgency>('urgency')}
                  disabled={isLoading}
                />

                <RadioGroup
                  name="current_status"
                  label="What's your current status?"
                  options={CURRENT_STATUS_OPTIONS}
                  value={formData.current_status}
                  onChange={updateRadio<CurrentStatus>('current_status')}
                  disabled={isLoading}
                />
              </div>

              {/* Optional Text Fields */}
              <div className="space-y-4 pt-2">
                <Input
                  label="How did you hear about us? (optional)"
                  type="text"
                  placeholder="Friend, Twitter, LinkedIn, etc."
                  value={formData.referral_source}
                  onChange={updateField('referral_source')}
                  disabled={isLoading}
                />
                <div>
                  <label className="block text-sm font-medium text-foreground mb-1.5">
                    Anything else you'd like to share? (optional)
                  </label>
                  <Textarea
                    placeholder="Tell us anything else that might be helpful..."
                    value={formData.additional_info}
                    onChange={updateField('additional_info')}
                    disabled={isLoading}
                    rows={2}
                  />
                </div>
              </div>

              {/* Submit */}
              <div className="pt-4 space-y-3">
                <Button
                  type="submit"
                  className="w-full"
                  disabled={isLoading || !isFormValid()}
                >
                  {isLoading ? (
                    <>
                      <Spinner size="sm" />
                      Submitting...
                    </>
                  ) : (
                    'Submit Application'
                  )}
                </Button>
                <Button variant="ghost" className="w-full" asChild>
                  <Link to="/">Back to Home</Link>
                </Button>
              </div>
            </form>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
