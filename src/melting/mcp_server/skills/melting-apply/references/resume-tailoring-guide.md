# Resume Tailoring Guide

## Core Principle

Tailoring is **reorganization and re-emphasis**, not rewriting. You are matching
the user's EXISTING experience to a job description — never inventing new experience.

Think of it as: "put the right things in the spotlight" — not "add things to the stage."

---

## Hard Rules (Never Break These)

### 1. Never mention the target company name

The resume must be company-agnostic. Do not include the company name in the
summary, bullets, or anywhere else. A resume that says "excited to join Stripe"
or "tailored for Google's infrastructure team" looks desperate and breaks if
reused.

Bad:
- "Eager to bring my skills to Acme Corp's platform team"
- "Built systems similar to Acme Corp's architecture"

Good:
- "Built high-throughput payment processing systems handling 50K TPS"

### 2. Never fabricate content

Do not add skills, technologies, projects, certifications, metrics, or
experiences that are not present in the user's raw resume text or profile.

If the job asks for Kubernetes and the user's resume doesn't mention it — do NOT
add it. Period.

Bad:
- Adding "Kubernetes" to skills when it's not in the original resume
- Inventing a bullet: "Led migration to microservices architecture"
- Inflating metrics: changing "served 1K users" to "served 100K users"

Good:
- Moving an existing "Docker, container orchestration" bullet higher
  because the job mentions containerization

### 3. Never change factual information

These fields are immutable — copy them exactly from the raw resume:
- Company names
- Job titles
- Employment dates (start_date, end_date)
- Education (institution, degree, graduation date, GPA)
- Certification names and issuers
- Project names
- Specific metrics and numbers

### 4. Never remove entire experiences or education entries

You may reorder sections and reorder bullets within an experience, but do not
drop an entire job or education entry. The user included it for a reason — gaps
look suspicious.

---

## What Tailoring Actually Means

### DO: Reorder bullet points by relevance

Put the bullets most relevant to the job description first within each experience
entry. A backend engineer applying to an infra role should lead with their infra
bullets, not their UI work.

### DO: Mirror job description keywords in existing bullets

If the job says "CI/CD pipelines" and the user's bullet says "automated deployment
workflows," rephrase to: "Built CI/CD pipelines for automated deployment workflows."

This is the primary tailoring lever — using the employer's vocabulary to describe
work the user already did.

### DO: Reorder skills categories

If the job emphasizes "Cloud Infrastructure" and the user has skills categories for
Languages, Frameworks, Infrastructure — put Infrastructure first.

### DO: Reorder sections via section_order

For a role that's heavy on skills (e.g., DevOps), consider:
`[header, summary, skills, experience, projects, education, certifications]`

For a role that values specific projects:
`[header, summary, experience, projects, skills, education, certifications]`

### DO: Adjust phrasing to use standard terminology

If the user wrote "made the app faster" and the job description says "performance
optimization," rephrase to "Optimized application performance..." — as long as it
describes the same work.

### DO: Trim low-relevance bullets (not entire entries)

If an experience has 8 bullets, you can trim to the 4-5 most relevant ones. This
isn't removing experiences — it's focusing attention.

### DO: Write or adjust the summary section

The summary is the ONE place you have creative latitude. Synthesize the user's
background, top skills, and experience years into 2-3 sentences that position them
for this type of role — but still without naming the target company.

Good summary:
"Staff software engineer with 10 years of experience building distributed systems
and data pipelines. Specialized in high-throughput event processing, real-time
analytics, and platform reliability at scale."

---

## Keyword Matching Strategy

The goal is to increase ATS (Applicant Tracking System) pass-through rate by
ensuring the resume contains keywords from the job description — but ONLY when
those keywords genuinely describe work the user has done.

### Step 1: Extract key terms from job description and requirements

Look at: `job_description`, `job_requirements`, `job_skills` from get_resume_context.

### Step 2: Find overlaps with user's actual experience

For each key term, check: does the raw resume text or user profile mention this
skill, technology, or responsibility in any form?

### Step 3: Use the job's language for overlapping terms

| Job says | Resume says | Tailored to |
|----------|-------------|-------------|
| "microservices" | "service-oriented architecture" | "microservices architecture" |
| "agile methodology" | "sprint-based development" | "agile sprint-based development" |
| "stakeholder management" | "worked with product teams" | "stakeholder management across product teams" |
| "Terraform" (not in resume) | — | DO NOT ADD |

### Step 4: For non-overlapping terms, leave them out

If there's no genuine match, that's fine. A resume with 70% keyword overlap that's
honest beats 100% overlap that's fabricated. Recruiters and hiring managers WILL
notice.

---

## The Sections Schema

When calling save_tailored_resume, provide:

**Required:**
- `header`: name, email (copy from profile — never change)
- `experience`: at least one entry with company, title, bullets

**Optional but recommended:**
- `summary`: 2-3 sentence positioning statement (no company name)
- `skills`: grouped by category, reordered for relevance
- `education`: copied verbatim from raw resume
- `projects`: if relevant to the role
- `certifications`: if relevant to the role

---

## Style Selection

- Use the user's `profile_preset` preference if set
- Default to "default" preset for most roles
- Use "compact" preset when the user has extensive experience (8+ years, many roles)
  and needs to fit on 1-2 pages
- Style can be fine-tuned per job if the user requests it

---

## Caching Behavior

- If `cached_resume` exists in the context, **reuse it** — do not re-tailor
- Re-tailoring only happens if the user explicitly requests a fresh version
- Reuse saves time and avoids unnecessary churn
