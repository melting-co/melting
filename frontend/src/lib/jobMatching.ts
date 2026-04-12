import type { Job } from '@/types';
import type { UserProfile } from '@/hooks/useProfile';

export const MAX_MATCH_CRITERIA = 6;

export function scoreJobMatch(job: Job, profile: UserProfile | undefined): number {
  if (!profile) return 0;
  let score = 0;

  // Title matches any target role keyword
  if (profile.target_roles?.length && job.title) {
    const titleLower = job.title.toLowerCase();
    if (profile.target_roles.some((role) => titleLower.includes(role.toLowerCase()))) {
      score++;
    }
  }

  // Department matches user's function
  if (profile.function && job.department) {
    if (job.department.toLowerCase().includes(profile.function.toLowerCase())) {
      score++;
    }
  }

  // Seniority exact match
  if (profile.seniority && job.seniority) {
    if (job.seniority.toLowerCase() === profile.seniority.toLowerCase()) {
      score++;
    }
  }

  // Remote policy match
  if (profile.remote_preference && job.remote_policy) {
    if (job.remote_policy.toLowerCase() === profile.remote_preference.toLowerCase()) {
      score++;
    }
  }

  // Location match
  if (profile.locations?.length && job.location) {
    const locationLower = job.location.toLowerCase();
    if (profile.locations.some((loc) => locationLower.includes(loc.toLowerCase()))) {
      score++;
    }
  }

  // Salary match: job's max salary >= user's min salary
  if (profile.min_salary && job.salary_max) {
    if (job.salary_max >= profile.min_salary) {
      score++;
    }
  }

  return score;
}
