import type { User } from '@/types';

export const mockUser: User = {
  id: 'user-1',
  email: 'sarah@gmail.com',
  first_name: 'Sarah',
  last_name: 'Cohen',
  is_admin: false,
  created_at: '2024-12-01T00:00:00Z',
  profile: {
    summary: 'Senior backend engineer with 6 years of experience building distributed systems at scale.',
    function: 'Engineering',
    seniority: 'Senior',
    years_experience: 6,
    years_in_function: 6,
    skills: ['Python', 'Go', 'Kubernetes', 'PostgreSQL', 'Redis', 'gRPC'],
    goals: ['Move into technical leadership', 'Work on distributed systems'],
    target_roles: ['Senior Engineer', 'Staff Engineer'],
    salary_min: 180000,
    remote_preference: 'hybrid',
    preferred_locations: ['San Francisco', 'New York'],
    preferred_stages: ['Series A', 'Series B', 'Series C'],
    preferred_sizes: ['11-50', '51-200', '201-1000'],
    gmail_connected: true,
    resume_uploaded: true,
  },
};
