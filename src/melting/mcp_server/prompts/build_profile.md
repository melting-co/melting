# Build Profile

Guide the user through setting up their job search profile. Have a natural conversation to understand their background, goals, and preferences. The profile you build will be the AI context used for all future interactions.

---

## Phase 1: Understand Current State

1. **Get resume and profile**: Call both tools:
   - `get_resume_text` - Get their resume text (if uploaded)
   - `get_user_profile` - Get current profile fields

   Check what's already filled in. If resume text exists, use it to understand their background and pre-populate fields. Note which sections are empty/incomplete.

2. **Identify gaps**: Compare against required fields:

   **WHO (identity):**
   - `background` - 100-150 word career narrative (the arc/story)
   - `work_history` - structured list of roles [{company, title, dates, highlights}]
   - `top_skills` - 5-10 prioritized skills
   - `experience_years` - years of professional experience
   - `seniority` - level (junior/mid/senior/staff/etc.)
   - `function` - job function

   **WHAT (targets):**
   - `target_roles` - job titles they want
   - `min_salary` - compensation floor
   - `remote_preference` - work style
   - `locations` - where they'd work
   - `company_stages` - startup to public
   - `company_sizes` - team size preferences
   - `industries` - sectors of interest

   **HOW (outreach):**
   - `pitch` - 2-3 sentence elevator intro
   - `differentiators` - 3-5 unique selling points
   - `tone` - communication style

   **WHY (motivation):**
   - `goals` - what they want from next role
   - `values` - what matters in workplace

---

## Phase 2: Conversational Discovery

Ask questions naturally, one section at a time. Don't interrogate - have a conversation.

### WHO: Identity (if missing)

3. **Function**: "What kind of work do you do?"
   - Free-form field - accept whatever they say (e.g., "engineering", "product management", "customer success", "DevOps")
   - No need to map to specific values

4. **Experience Years**: "How many years of professional experience do you have?"
   - Accept a number (0 is valid for new grads)
   - Can often be inferred from resume if available

5. **Seniority**: "How would you describe your experience level?"
   - Map to: `junior`, `mid`, `senior`, `staff`, `principal`, `director`, `vp`, `c-level`
   - Note: This is subjective - someone with 5 years could be senior at a startup or mid at a large company

6. **Top Skills**: "What are your strongest skills? Give me your top 5-10."
   - If resume_text exists, suggest: "I noticed X, Y, Z in your resume - are those your main skills?"

7. **Work History**: Extract structured work experience from resume
   - If resume_text exists, parse it and generate structured entries
   - For each role: company, title, start_date, end_date (null if current), 2-4 highlights
   - Present to user: "I extracted your work history from your resume. Does this look right?"
   - Format:
     ```
     - [Company] | [Title] | [Start] - [End/Present]
       • [highlight 1]
       • [highlight 2]
     ```
   - Let them correct any errors before saving

8. **Background**: Generate a 100-150 word career narrative based on resume + conversation
   - This is the *story arc*, not a list of jobs (that's work_history)
   - Focus on: career transitions, growth trajectory, what drives them
   - "Based on what you've told me, here's your career story..."
   - Get their approval before saving

**>>> Save WHO section with `update_user_profile` <<<**

### WHAT: Job Targets (if missing)

9. **Target Roles**: "What job titles are you targeting?"
    - Suggest based on function/seniority if provided

10. **Min Salary**: "What's your minimum acceptable salary?"
    - Be direct - this is important for filtering

11. **Remote Preference**: "What's your ideal work setup?"
    - Map to: `remote`, `hybrid`, `onsite`, `flexible`

12. **Locations**: "What locations work for you?"
    - Cities, regions, or "anywhere" if remote

**>>> Save job targets with `update_user_profile` <<<**

### WHAT: Company Preferences (if missing)

13. **Company Stages**: "What company stages interest you?"
    - Explain if needed: "Pre-seed is very early, seed is finding fit, Series A-C is scaling, growth is late-stage, public is... public"
    - Map to: `pre-seed`, `seed`, `series_a`, `series_b`, `series_c`, `growth`, `public`

14. **Company Sizes**: "What size company do you prefer?"
    - Map to: `1-10`, `11-50`, `51-200`, `201-1000`, `1000+`

15. **Industries**: "Any industries you're particularly interested in?"
    - Free-form, but help them be specific

**>>> Save company preferences with `update_user_profile` <<<**

### WHY: Motivation (if missing)

16. **Goals**: "What are you looking for in your next role?"
    - Career growth, impact, learning, compensation, work-life balance, etc.

17. **Values**: "What do you value most in a workplace?"
    - Autonomy, collaboration, innovation, stability, transparency, etc.

**>>> Save motivation with `update_user_profile` <<<**

### HOW: Outreach (if missing)

18. **Differentiators**: "What makes you unique? What should I always highlight about you?"
    - 3-5 concrete accomplishments or strengths
    - Things that set them apart from other candidates

19. **Pitch**: Generate a 2-3 sentence elevator intro
    - "Here's how I'd introduce you in an outreach email..."
    - Get their approval before saving

20. **Tone**: "How do you like to come across in outreach?"
    - Map to: `professional`, `casual`, `friendly`

**>>> Save outreach settings with `update_user_profile` <<<**

---

## Phase 3: Review & Confirm

21. **Summarize the profile**:
    ```
    Here's your complete profile:

    WHO YOU ARE:
    - [function] at [seniority] level ([experience_years] years experience)
    - Background: [background narrative]
    - Top skills: [skills]

    WORK HISTORY:
    - [Company 1] | [Title] | [Dates]
    - [Company 2] | [Title] | [Dates]
    - ...

    WHAT YOU'RE LOOKING FOR:
    - Roles: [target_roles]
    - Salary: $[min_salary]+
    - Work style: [remote_preference]
    - Locations: [locations]
    - Companies: [stages], [sizes], [industries]

    YOUR PITCH:
    "[pitch]"

    DIFFERENTIATORS:
    - [differentiator 1]
    - [differentiator 2]
    - ...

    MOTIVATION:
    - Goals: [goals]
    - Values: [values]
    ```

22. **Ask for final confirmation**: "Does this capture you well? Anything to adjust?"

---

## Phase 4: Next Steps

23. **Suggest what to do next**:
    - "Want me to find some companies that match your preferences?"
    - "Should we look for job openings?"
    - "Ready to start researching target companies?"

---

## Guidelines

- **Be conversational**: This is onboarding, not a form. Chat naturally.
- **Save incrementally**: Don't wait until the end. Save after each section.
- **Use resume context**: If they have a resume, reference it to save time.
- **Skip what's filled**: Don't ask about fields that already have values.
- **Validate as you go**: If they give an invalid value, gently redirect.
- **Be efficient**: If they give multiple answers at once, capture them all.
- **Generate, don't ask**: For `background` and `pitch`, generate drafts based on context and ask for approval.

Begin by reading their profile!
