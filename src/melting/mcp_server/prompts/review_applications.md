# Review Applications

Sweep all your saved jobs, assess fit, fill application forms via the Chrome extension, and submit them autonomously.

---

## Phase 1: Gather Context

1. **Get your profile**: Call `get_user_profile` to load your target roles, seniority, name, email, phone, location, work authorization, demographics, and other form-filling data.
2. **Get saved jobs**: Call `get_tracked_jobs(status="saved")` to get all jobs you've saved but not yet applied to.

Print an overview:
```
Found N saved jobs to process.
```

If there are no saved jobs, print "No saved jobs to apply to!" and stop.

---

## Phase 2: Check Chrome Extension

1. Call `get_extension_status` to verify the Chrome extension is connected.
2. **If NOT connected**: Print the following and stop:
   ```
   Chrome extension is not connected. To use auto-apply:
   1. Open Chrome with the Melting extension installed
   2. Make sure you're logged into the Melting web UI
   3. Then run this prompt again
   ```
3. **If connected**: Continue to Phase 3.

---

## Phase 3: Apply Loop

For each saved job, process it autonomously:

### Step 1: Enrich the Job (if needed)

If the job doesn't have a full description yet:
1. Call `fetch_job_posting(url=...)` to get the posting content
2. Extract structured data and call `update_job_details(job_id=..., description=..., requirements=..., ...)` to save it

### Step 2: Assess Fit

Compare the job against your profile:
- Does the title match your target roles?
- Does the seniority align?
- Does the location/remote policy work?
- Do the requirements match your skills?

**If poor fit**: Print `[N/total] Job Title @ Company — Skipped (poor fit: reason)` and continue to next job.

### Step 2.5: Tailor Resume (if job has description)

If the job has a description after enrichment:
1. Call `get_resume_context(job_id)` to get raw resume text and job details
2. If `cached_resume` exists, reuse it — skip to Step 3
3. Otherwise, parse the raw `resume_text` into structured sections, tailor the content to emphasize experience relevant to this job's description and requirements, and call `save_tailored_resume(job_id, sections)` with the tailored sections
4. The tailored resume will auto-attach when filling `file_key="resume"` fields in Step 4

### Step 3: Open Application Form

1. Call `get_form_structure(job_id=...)` to open the application page and extract form fields.
2. If no form is found, print `[N/total] Job Title @ Company — Skipped (no form found)` and continue.

### Step 4: Fill Form Fields

Map your profile data to the form fields. Call `fill_form_fields(job_id=..., tab_id=..., fields=[...])` with the mapped values.

**Field mapping guide:**

| Profile Field | Common Form Labels | How to Fill |
|---|---|---|
| `first_name` | First name, Given name | `value=` profile first_name |
| `last_name` | Last name, Surname, Family name | `value=` profile last_name |
| `email` | Email, Email address | `value=` profile email |
| `phone_number` | Phone, Phone number, Mobile | `value=` profile phone_number |
| `current_location` | Location, City, Where are you located | `value=` profile current_location |
| `linkedin_url` | LinkedIn, LinkedIn URL, LinkedIn profile | `value=` profile linkedin_url |
| `github_username` | GitHub, GitHub URL, Portfolio | `value=` "https://github.com/" + profile github_username |
| Resume / CV | Resume, CV, Upload resume | `file_key="resume"` (auto-attaches tailored resume if Step 2.5 ran, otherwise static upload) |
| `work_authorization` | Work authorization, Are you authorized | Map to closest option value |
| `requires_sponsorship` | Sponsorship, Do you require sponsorship | "Yes"/"No" based on profile |
| `gender` | Gender | Map to closest option value |
| `race_ethnicity` | Race, Ethnicity, Race/Ethnicity | Map to closest option value |
| `veteran_status` | Veteran, Veteran status | Map to closest option value |
| `disability_status` | Disability, Disability status | Map to closest option value |
| `over_18` | Are you 18 or older, Over 18 | "Yes" if profile over_18 is true |

**For select/radio fields**: Use the exact `value` from the options returned by `get_form_structure`, NOT the display text. Match the user's profile value to the closest available option.

**For button_group fields**: Include `type="button_group"` in the field entry and use the button text as the value.

**For combobox fields**: Include `type="combobox"` in the field entry. If options are returned from `get_form_structure`, use the exact option text (e.g., `value="Female"` for Gender). For dynamic search fields without pre-extracted options (like Location), use a search term.

**Always include the `label` field** from `get_form_structure` in each field entry for draft restoration.

### Step 5: Handle Conditional Fields

After filling, check the `new_fields` in the response. If new conditional fields appeared:

1. Map the new fields using the same profile data
2. Call `fill_form_fields` again with the new field values
3. Repeat up to **3 rounds maximum** (to handle nested conditionals)

### Step 6: Submit

1. Call `submit_application(job_id=..., tab_id=...)` to submit the form.
2. Call `update_job(job_id=..., action="update", status="applied")` to update the job status.
3. Print: `[N/total] Job Title @ Company — Applied (X fields filled)`

**On failure**: Print `[N/total] Job Title @ Company — Failed (reason)` and continue to the next job.

---

## Phase 4: Summary

Print a summary table:

| # | Job | Company | Status | Notes |
|---|-----|---------|--------|-------|
| 1 | Senior Engineer | Stripe | Applied | 14 fields filled |
| 2 | Staff Engineer | Linear | Skipped | Poor fit: requires 10+ years |
| 3 | Backend Engineer | Figma | Failed | Form submission error |
| 4 | SRE | Vercel | Skipped | No form found |

**Totals:** X applied, Y skipped, Z failed

---

## Execution Guidelines

- **Fully autonomous**: Process ALL jobs without stopping. Never ask for per-job approval.
- **Extension required**: The Chrome extension must be connected. Check once at the start, not per-job.
- **Status updates**: Print one line per job as you complete it: `[N/total] Job @ Company — Status (notes)`
- **Resilient**: If a job fails (form error, submission error, missing data), log it and continue to the next.
- **Profile mapping**: Use the field mapping guide above. For select/radio fields, always match against the actual option values from the form.
- **Conditional fields**: Handle up to 3 rounds of conditional fields. If more appear after 3 rounds, note it and continue.
- **Don't re-apply**: Skip jobs that are already in "applied" status.
- **Summary table**: Always end with a formatted results table and totals.

Begin!
