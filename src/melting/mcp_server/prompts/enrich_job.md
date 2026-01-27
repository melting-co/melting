# Enrich Job: {job_title}

Fetch the job posting, extract structured details, and save to the database.

**Job URL:** {job_url}
**Job ID:** {job_id}

---

## Step 1: Fetch the Job Posting

Use the `fetch_job_posting` tool to retrieve the job posting content:

```
fetch_job_posting(url="{job_url}")
```

This automatically detects the job board type and uses the most efficient method:
- **Ashby, Greenhouse, Lever, Dover, YC** -> Fast HTTP API (includes structured metadata)
- **Custom career pages** -> Browser rendering (handles JavaScript)

The tool returns:
- `content`: Job description text
- `title`: Job title (if detected)
- `location`: Job location (if detected)
- `source`: Which fetcher was used

From the returned content, look for:

- Full job description
- Requirements and qualifications
- Salary information
- Experience requirements
- Benefits and perks
- Team/department info
- Remote work policy

---

## Step 2: Extract Structured Data

From the job posting, extract the following fields:

### Required:
- **description**: The full job description text (clean, no HTML artifacts)
- **requirements**: List each requirement as a separate item

### If Available:
- **salary_min / salary_max**: Numeric values (e.g., 150000, not "$150k")
- **salary_currency**: USD, EUR, GBP, etc.
- **experience_years_min / experience_years_max**: Years of experience required
- **employment_type**: Full-time, Part-time, Contract, Internship
- **department**: Engineering, Product, Sales, etc.
- **remote_policy**: Remote, Hybrid, On-site, or specific details
- **skills**: List of technical and soft skills mentioned
- **benefits**: List of benefits (health, 401k, PTO, etc.)
- **equity**: true/false if equity compensation is mentioned
- **visa_sponsorship**: true/false if mentioned
- **education**: Required degrees or education level
- **reports_to**: Who this role reports to
- **team_size**: Size of the team if mentioned

---

## Step 3: Save to Database

Call the `update_job_details` tool with:
- job_id: "{job_id}"
- All extracted fields

---

## Step 4: Confirm & Match

After saving, confirm what was extracted:

```
Enrichment Complete for: {job_title}

Extracted:
- Description: [first 100 chars]...
- Requirements: X items
- Salary: $X - $Y
- Experience: X-Y years
- Remote: [policy]
- Skills: [list]
```

Then ask: "Would you like me to analyze how well this job matches your profile?"

---

## Guidelines

- **Be thorough**: Extract everything available, even if some fields are empty
- **Clean text**: Remove HTML artifacts, extra whitespace, formatting issues
- **Normalize salary**: Convert "$150k" to 150000, note the currency
- **List format**: Requirements and skills should be individual list items
- **Don't guess**: If information isn't on the page, leave the field empty

Begin by calling `fetch_job_posting` with the job URL!
