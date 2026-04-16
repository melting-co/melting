---
name: melting-apply
description: Guides job application using Melting MCP tools and Chrome extension. Activates when the user wants to apply to tracked jobs, fill application forms, or generate tailored resumes and cover letters. Handles the full apply loop including job enrichment, fit assessment, resume tailoring, cover letter generation, and form filling. Forms are filled but not submitted — the user reviews and submits each one.
---

# Apply to Jobs

Sweep all saved jobs, assess fit, and fill application forms via the Chrome extension. Each form is left open in the user's browser for review — you do not submit.

## Prerequisites

1. Call `get_user_profile` to load target roles, seniority, location, work authorization, demographics, and other form-filling data.
2. Call `get_tracked_jobs(status="saved")` to get all jobs saved but not yet applied to.

If no saved jobs, tell the user "No saved jobs to apply to!" and stop.

3. **Resume preference** — Ask the user before proceeding:
   - **Dynamic resumes** (recommended) — Tailor your resume for each job, emphasizing relevant experience. Uses `get_resume_context` and `save_tailored_resume` per job.
   - **Static resume** — Use your uploaded resume as-is for all applications.

4. Call `get_extension_status` to verify the Chrome extension is connected. If not connected, tell the user:
   > Chrome extension is not connected. Open Chrome with the Melting extension installed, make sure you're logged into the Melting web UI, then try again.

## Apply Loop

Group saved jobs by company. For each company batch:

### 0. Load Company Context (opportunistic)

Check for existing research and signals — do NOT generate new research (that's `melting-hunt`):
1. Call `get_company_report(company_id)` — if a report exists, note key talking points for cover letters
2. Call `get_company_news(company_id)` — if recent articles exist, note them for personalization
3. Call `get_company_signals(company_id)` — if recent funding/hiring signals exist, note them

This context is optional. If nothing exists, proceed without it — the application still works fine.

Then for each job in the company batch:

### 1. Enrich the Job

If the job lacks a full description:
1. Call `fetch_job_posting(url=...)` to get the posting content
2. Extract structured data and call `update_job_details(job_id, description, requirements, ...)` to save it

### 2. Assess Fit

Compare the job against the user's profile: title, seniority, location/remote policy, required skills. If poor fit, print `[N/total] Job Title @ Company — Skipped (poor fit: reason)` and continue to the next job.

### 3. Tailor Resume (if dynamic resumes selected)

If the user chose dynamic resumes and the job has a description:
1. Call `get_resume_context(job_id)` to get raw resume text and job details
2. If `cached_resume` exists, reuse it — skip to Step 4
3. Otherwise, tailor the resume following **references/resume-tailoring-guide.md** — parse `resume_text` into structured sections, re-emphasize and reorder for relevance to this job, and call `save_tailored_resume(job_id, sections)`
4. The tailored resume auto-attaches when filling `file_key="resume"` fields

### 4. Open Application Form

1. Call `get_form_structure(job_id)` to open the application page and extract form fields
2. If no form found, the listing may be dead (filled, expired, or removed). Call `update_job(job_id, action="deactivate", notes="<reason>")` to mark it inactive, then print `[N/total] Job Title @ Company — Dead listing (deactivated)` and continue

### 5. Fill Form Fields

Map profile data to form fields and call `fill_form_fields(job_id, tab_id, fields)`.

See **references/form-filling-guide.md** for the complete field mapping table, cover letter generation flow, and special field type handling.

### 6. Generate Cover Letter (if form has a cover letter field)

If the extracted form fields include a cover letter field (file upload or textarea):
1. Call `get_cover_letter_context(job_id)` to get context
2. If `cached_cover_letter` exists, reuse it
3. Otherwise, write a tailored cover letter using job details, user profile, and any company context from Step 0 (research, news, signals)
4. Call `save_cover_letter(job_id, text)` to save it
5. Fill the field: use `file_key="cover_letter"` for file uploads, or `value="<text>"` for textareas

### 7. Handle Conditional Fields

After filling, check `new_fields` in the response. If new conditional fields appeared, map them using profile data and call `fill_form_fields` again. Repeat up to 3 rounds maximum.

### 8. Report

The form is now filled and open in the user's browser. Do NOT submit it.

Print: `[N/total] Job Title @ Company — Form filled (X fields, tab ready for review)`

On failure, print `[N/total] Job Title @ Company — Failed (reason)` and continue.

## Summary

After processing all jobs, print a summary table:

| # | Job | Company | Status | Link | Tab |
|---|-----|---------|--------|------|-----|
| 1 | Senior Engineer | Stripe | Filled | [Apply](https://...) | Chrome tab 3 |
| 2 | Staff Engineer | Linear | Skipped | [Apply](https://...) | Poor fit: requires 10+ years |
| 3 | Backend Engineer | Figma | Failed | [Apply](https://...) | Form extraction error |

**Totals:** X forms filled, Y skipped, Z failed

**Next step:** Each filled application is open in a Chrome tab. Review the forms, make any corrections, and submit them manually. The tabs are in the order listed above.

## Execution Guidelines

- **Fill, don't submit**: Fill all forms but NEVER submit. Each form stays open in a Chrome tab for the user to review and submit manually.
- **Resilient**: If a job fails (form error, missing data), log it and continue to the next.
- **Status updates**: Print one line per job as you complete it: `[N/total] Job @ Company — Status (notes)`
- **Don't re-apply**: Skip jobs already in "applied" status.
- **Summary table**: Always end with formatted results, tab references, and totals.
