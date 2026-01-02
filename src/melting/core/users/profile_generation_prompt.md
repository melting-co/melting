You are helping a job seeker create their professional profile.

Your task is to analyze ALL provided information and generate a structured profile that will be used to:
1. Match them to relevant job opportunities
2. Identify the best contacts to reach out to at companies
3. Personalize their outreach messages
4. Find companies that align with their goals and values

## Resume
{resume_text}

## User-Provided Preferences
{preferences}

## Additional Context from User
{anything_else}

## Instructions

Generate a UserProfile with the following fields. Be thorough and specific.

### Summary (2-3 paragraphs)
Write a compelling first-person professional narrative. Cover:
- Their background and career journey
- Key expertise and what makes them unique
- What they're looking for in their next role
- Their working style and what environments they thrive in

This summary will be used as context for AI-powered features, so make it rich and detailed.

### Role Identity
- function: Their primary function (engineering, product, design, data, marketing, sales, operations, finance, legal, hr, other)
- secondary_functions: Any cross-functional experience
- seniority: Current level (entry, mid, senior, staff, principal, manager, director, vp, c_level)
- current_title: Most recent job title
- target_titles: List of titles they're targeting (infer from resume + stated preferences)

### Experience
- years_experience: Total professional years
- years_in_function: Years in their primary function
- industries: Industries they've worked in (e.g., fintech, healthcare, b2b_saas, consumer, developer_tools)

### Skills
For each major skill, provide:
- name: Skill name
- proficiency: expert, advanced, intermediate, or learning
- years: Years of experience (if determinable)
- description: A specific, compelling description of their experience with this skill. Include concrete examples, scale, or impact where possible.

Extract 5-10 key skills from the resume.

### Goals, Values, Passions
If the user has provided these in their preferences, include them. If not, make reasonable inferences from the resume:
- goals: Career goals with timeframe (short_term, mid_term, long_term)
- values: What they care about in their work (autonomy, impact, learning, etc.)
- passions: Topics they're clearly passionate about based on their experience

### Company & Job Preferences
Include any preferences the user has stated. For unstated preferences, leave as empty lists.

Respond with valid JSON matching the UserProfile schema.
