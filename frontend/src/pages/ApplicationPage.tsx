import { useState, type FormEvent } from 'react';
import { useToast } from '@/contexts/ToastContext';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Textarea } from '@/components/ui/textarea';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Spinner } from '@/components/ui/spinner';
import { API_ENDPOINTS } from '@/lib/constants';

interface ApplicationPageProps {
  onBackToLanding: () => void;
}

interface FormData {
  email: string;
  name: string;
  linkedin_url: string;
  why_join: string;
  current_activities: string;
  background: string;
  looking_for: string;
  job_search_process: string;
  job_priorities: string;
}

export function ApplicationPage({ onBackToLanding }: ApplicationPageProps) {
  const { toast } = useToast();

  const [formData, setFormData] = useState<FormData>({
    email: '',
    name: '',
    linkedin_url: '',
    why_join: '',
    current_activities: '',
    background: '',
    looking_for: '',
    job_search_process: '',
    job_priorities: '',
  });
  const [isLoading, setIsLoading] = useState(false);
  const [isSubmitted, setIsSubmitted] = useState(false);

  const updateField = (field: keyof FormData) => (
    e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement>
  ) => {
    setFormData(prev => ({ ...prev, [field]: e.target.value }));
  };

  const isFormValid = () => {
    return (
      formData.email.trim() &&
      formData.name.trim() &&
      formData.why_join.trim() &&
      formData.current_activities.trim() &&
      formData.background.trim() &&
      formData.looking_for.trim() &&
      formData.job_search_process.trim() &&
      formData.job_priorities.trim()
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
          why_join: formData.why_join.trim(),
          current_activities: formData.current_activities.trim(),
          background: formData.background.trim(),
          looking_for: formData.looking_for.trim(),
          job_search_process: formData.job_search_process.trim(),
          job_priorities: formData.job_priorities.trim(),
        }),
      });

      const data = await response.json();

      if (response.ok) {
        setIsSubmitted(true);
        toast({
          title: 'Application submitted!',
          description: 'We\'ll review your application and get back to you soon.',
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
            <Button
              type="button"
              variant="outline"
              className="w-full"
              onClick={onBackToLanding}
            >
              Back to Home
            </Button>
          </CardContent>
        </Card>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-background py-8 px-4">
      <div className="max-w-2xl mx-auto">
        <Card>
          <CardHeader className="text-center">
            <CardTitle className="text-2xl">Apply for Access</CardTitle>
            <CardDescription>
              Tell us about yourself and your job search. We're in private beta and reviewing applications on a rolling basis.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <form onSubmit={handleSubmit} className="space-y-6">
              {/* Basic Info */}
              <div className="space-y-4">
                <h3 className="text-sm font-medium text-primary">Basic Information</h3>
                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  <Input
                    label="Full Name"
                    type="text"
                    placeholder="Jane Doe"
                    value={formData.name}
                    onChange={updateField('name')}
                    disabled={isLoading}
                    required
                  />
                  <Input
                    label="Email"
                    type="email"
                    placeholder="jane@example.com"
                    value={formData.email}
                    onChange={updateField('email')}
                    disabled={isLoading}
                    required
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

              {/* About You */}
              <div className="space-y-4">
                <h3 className="text-sm font-medium text-primary">About You</h3>
                <div>
                  <label className="block text-sm font-medium text-primary mb-1.5">
                    What's your professional background?
                  </label>
                  <Textarea
                    placeholder="Tell us about your career so far - your experience, skills, and what you're best at..."
                    value={formData.background}
                    onChange={updateField('background')}
                    disabled={isLoading}
                    rows={3}
                    required
                  />
                </div>
                <div>
                  <label className="block text-sm font-medium text-primary mb-1.5">
                    What are you currently working on?
                  </label>
                  <Textarea
                    placeholder="Are you employed, freelancing, studying, or taking time off? What's keeping you busy?"
                    value={formData.current_activities}
                    onChange={updateField('current_activities')}
                    disabled={isLoading}
                    rows={2}
                    required
                  />
                </div>
              </div>

              {/* Job Search */}
              <div className="space-y-4">
                <h3 className="text-sm font-medium text-primary">Your Job Search</h3>
                <div>
                  <label className="block text-sm font-medium text-primary mb-1.5">
                    What type of role are you looking for?
                  </label>
                  <Textarea
                    placeholder="What job titles, industries, or company types interest you? Remote, hybrid, or in-office?"
                    value={formData.looking_for}
                    onChange={updateField('looking_for')}
                    disabled={isLoading}
                    rows={2}
                    required
                  />
                </div>
                <div>
                  <label className="block text-sm font-medium text-primary mb-1.5">
                    What matters most to you in your next role?
                  </label>
                  <Textarea
                    placeholder="Compensation, growth opportunities, culture, mission, work-life balance, etc..."
                    value={formData.job_priorities}
                    onChange={updateField('job_priorities')}
                    disabled={isLoading}
                    rows={2}
                    required
                  />
                </div>
                <div>
                  <label className="block text-sm font-medium text-primary mb-1.5">
                    How are you currently approaching your job search?
                  </label>
                  <Textarea
                    placeholder="What's working? What's frustrating? How much time are you spending on it?"
                    value={formData.job_search_process}
                    onChange={updateField('job_search_process')}
                    disabled={isLoading}
                    rows={2}
                    required
                  />
                </div>
              </div>

              {/* Why Melting */}
              <div className="space-y-4">
                <h3 className="text-sm font-medium text-primary">Why Melting?</h3>
                <div>
                  <label className="block text-sm font-medium text-primary mb-1.5">
                    Why do you want to use Melting?
                  </label>
                  <Textarea
                    placeholder="What drew you to Melting? What are you hoping to get out of it?"
                    value={formData.why_join}
                    onChange={updateField('why_join')}
                    disabled={isLoading}
                    rows={3}
                    required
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
                <Button
                  type="button"
                  variant="ghost"
                  className="w-full"
                  onClick={onBackToLanding}
                >
                  Back to Home
                </Button>
              </div>
            </form>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
