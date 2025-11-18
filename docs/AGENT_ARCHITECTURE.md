# Melting.io Agent Architecture

> **Tab-based, form-filling agents for job search lead generation**
> Similar to DataLinx pipeline agents with tabs and automated workflows

---

## Core Concept

**Not a simple chatbot** - This is a **structured workflow system** where:
1. User interacts with **tabs** (Jobs, Contacts, Companies, Messages, Tracking)
2. **Agent fills form fields** based on chat input
3. When form is complete, user triggers **automated processes** (search, outreach, tracking)
4. **Lead generation focus**: Find jobs → Find contacts → Generate messages → Track outreach

---

## Tab Structure

### 1. **Jobs Tab** 🎯

**Purpose**: Find job listings matching user criteria

**Form Fields:**
```typescript
interface JobSearchForm {
  jobTitle?: string;          // "Backend Engineer", "Senior Python Developer"
  location?: string;          // "San Francisco", "Remote", "New York"
  companyType?: string;       // "Startup", "Enterprise", "Series A-C"
  companyName?: string;       // "Stripe", "Airbnb", specific company
  salaryMin?: number;         // 150000
  salaryMax?: number;         // 250000
  experience?: string;        // "3-5 years", "Senior", "Mid-level"
  remote?: boolean;           // true/false
  techStack?: string[];       // ["Python", "React", "AWS"]
  companySize?: string;       // "1-50", "50-200", "200+"
}
```

**Chat Interaction Examples:**
```
User: "I want backend engineering roles in SF"
Agent: [Fills jobTitle="Backend Engineer", location="San Francisco"]
      → Updates Jobs Tab form
      "✓ Set job title to 'Backend Engineer' and location to 'San Francisco'"

User: "salary above 180k"
Agent: [Fills salaryMin=180000]
      "✓ Set minimum salary to $180,000"

User: "search"
Agent: [Calls search_jobs tool with form data]
      "Searching for Backend Engineer jobs in San Francisco with salary $180K+..."
      → Displays results in Jobs Tab
```

**Actions Available:**
- **Search**: Query database for jobs matching form criteria
- **Add to Tracking**: Move job to Tracking tab
- **Find Contacts**: Jump to Contacts tab pre-filled with company name
- **View Company**: Jump to Companies tab for that company

**Display:**
```
┌─────────────────────────────────────────────────────┐
│  Jobs Tab                                    [Search]│
├─────────────────────────────────────────────────────┤
│  Job Title:    [Backend Engineer          ]         │
│  Location:     [San Francisco             ]         │
│  Salary Range: [$180,000] - [$250,000]             │
│  Remote:       [✓] Remote OK                        │
│  Company Type: [Startup ▼]                          │
│                                                      │
│  Results: 23 jobs found                             │
│  ┌────────────────────────────────────────────┐    │
│  │ Senior Backend Engineer @ Stripe           │    │
│  │ $200k-$280k • San Francisco • Remote OK   │    │
│  │ Posted 2 days ago                          │    │
│  │ [Add to Tracking] [Find Contacts] [View]  │    │
│  └────────────────────────────────────────────┘    │
│                                                      │
│  [More results...]                                  │
└─────────────────────────────────────────────────────┘
```

---

### 2. **Contacts Tab** 👥

**Purpose**: Find hiring managers and recruiters at target companies

**Form Fields:**
```typescript
interface ContactSearchForm {
  companyName?: string;       // "Stripe", "Airbnb"
  region?: string;            // "San Francisco Bay Area"
  position?: string[];        // ["Engineering Manager", "VP Engineering", "CTO"]
  hiring?: boolean;           // true = actively hiring
  connectionLevel?: string;   // "1st", "2nd", "3rd+"
  department?: string;        // "Engineering", "Product"
  seniority?: string;         // "Manager", "Director", "VP", "C-Level"
}
```

**Chat Interaction Examples:**
```
User: "Find engineering managers at Stripe"
Agent: [Fills companyName="Stripe", position=["Engineering Manager"]]
      "✓ Searching for Engineering Managers at Stripe"

User: "only people who are hiring"
Agent: [Fills hiring=true]
      "✓ Filtering for hiring managers only"

User: "search"
Agent: [Checks database first, then calls Apollo API with rate limit]
      "Found 3 contacts (2 from cache, 1 new from Apollo)..."
      → Displays results in Contacts Tab
```

**Actions Available:**
- **Search**: Check DB first, then Apollo API (with rate limiting)
- **Generate Message**: Jump to Messages tab with contact pre-filled
- **Add to Tracking**: Track outreach to this contact
- **View on LinkedIn**: Open LinkedIn profile

**Display:**
```
┌─────────────────────────────────────────────────────┐
│  Contacts Tab                                [Search]│
├─────────────────────────────────────────────────────┤
│  Company:      [Stripe                    ]         │
│  Position:     [Engineering Manager       ]         │
│  Region:       [San Francisco             ]         │
│  Hiring:       [✓] Only hiring managers             │
│                                                      │
│  Results: 3 contacts found (2 cached, 1 new)        │
│  ┌────────────────────────────────────────────┐    │
│  │ 👤 Jane Smith                              │    │
│  │ Engineering Manager • Stripe               │    │
│  │ jane.smith@stripe.com                      │    │
│  │ 🔵 2nd connection • 📍 San Francisco       │    │
│  │ [Generate Message] [Add to Tracking]      │    │
│  └────────────────────────────────────────────┘    │
│                                                      │
│  API Usage: 8/10 Apollo searches today              │
└─────────────────────────────────────────────────────┘
```

---

### 3. **Companies Tab** 🏢

**Purpose**: Research companies, view jobs, find contacts all in one place

**Form Fields:**
```typescript
interface CompanyForm {
  companyName: string;        // "Stripe"
  industry?: string;          // "Fintech", "E-commerce"
  size?: string;              // "1000-5000"
  location?: string;          // "San Francisco"
}
```

**Company Detail View:**
```
┌─────────────────────────────────────────────────────┐
│  Company: Stripe                      [Research]     │
├─────────────────────────────────────────────────────┤
│  🏢 Overview                                         │
│  Industry: Fintech                                  │
│  Size: 1000-5000 employees                          │
│  Location: San Francisco, CA                        │
│  Website: stripe.com                                │
│                                                      │
│  📊 Research (AI-Generated)                         │
│  Tech Stack: Ruby, Scala, Go, React                 │
│  Culture: Engineering-driven, high ownership...     │
│  Interview Process: 4 rounds, system design...      │
│  Recent News: Raised $6.5B Series H...              │
│                                                      │
│  💼 Open Positions (5)                   [View All] │
│  • Senior Backend Engineer ($200k-$280k)            │
│  • Staff Engineer ($250k-$350k)                     │
│                                                      │
│  👥 Contacts (3)                    [Find More]     │
│  • Jane Smith - Engineering Manager                 │
│  • John Doe - VP Engineering                        │
│                                                      │
│  📧 Messages Sent (2)                   [View All]  │
│  • To Jane Smith - Sent 3 days ago (No reply)      │
│                                                      │
│  [Add to Tracking]                                  │
└─────────────────────────────────────────────────────┘
```

**Actions Available:**
- **Research Company**: LLM-powered research (tech stack, culture, interview process)
- **View Jobs**: See all open positions at company
- **Find Contacts**: Search for hiring managers
- **Add to Tracking**: Track company for future outreach

---

### 4. **Messages Tab** ✉️

**Purpose**: Generate and manage outreach emails to contacts

**Form Fields:**
```typescript
interface MessageForm {
  contactId: string;          // From Contacts tab
  jobId?: string;             // Optional: specific job
  tone?: string;              // "professional", "casual", "enthusiastic"
  template?: string;          // "cold_outreach", "referral_request", "follow_up"
  customContext?: string;     // User-provided context
}
```

**Chat Interaction Examples:**
```
User: "Draft an email to Jane Smith about the Senior Backend role"
Agent: [Fills contactId=jane_id, jobId=backend_role_id]
      [Calls draft_email tool with GPT-4]
      "Here's a draft email..."
      → Displays draft in Messages Tab

User: "make it more casual"
Agent: [Updates tone="casual", regenerates]
      "Updated to a more casual tone..."

User: "perfect, save it"
Agent: [Saves draft to database]
      "✓ Draft saved. You can copy and send from your email."
```

**Display:**
```
┌─────────────────────────────────────────────────────┐
│  Messages Tab                            [Generate]  │
├─────────────────────────────────────────────────────┤
│  To:           [Jane Smith @ Stripe    ]             │
│  About Job:    [Senior Backend Engineer]             │
│  Tone:         [Professional ▼]                      │
│  Template:     [Cold Outreach ▼]                     │
│                                                       │
│  ┌──────────────────────────────────────────────┐   │
│  │ Subject: Backend Engineer passionate about   │   │
│  │          payment systems                      │   │
│  │                                               │   │
│  │ Hi Jane,                                      │   │
│  │                                               │   │
│  │ I noticed the Senior Backend Engineer        │   │
│  │ opening at Stripe. With 5 years of experience│   │
│  │ building distributed systems at [Company],   │   │
│  │ I'm excited about the opportunity to...      │   │
│  │                                               │   │
│  │ [Full email draft]                           │   │
│  └──────────────────────────────────────────────┘   │
│                                                       │
│  [Copy to Clipboard] [Regenerate] [Save]             │
│  [Mark as Sent]                                      │
│                                                       │
│  💡 Resume Advice:                                   │
│  Based on this job, consider highlighting:           │
│  • Your payment systems experience                   │
│  • Distributed systems projects                      │
│  • Scale experience (mention user numbers)           │
└─────────────────────────────────────────────────────┘
```

**Actions Available:**
- **Generate**: Use GPT-4 to draft personalized email
- **Regenerate**: Tweak tone/template and regenerate
- **Copy to Clipboard**: User sends manually from their email
- **Mark as Sent**: Track that email was sent
- **Add to Tracking**: Auto-track in Tracking tab

---

### 5. **Tracking Tab** 📊

**Purpose**: Kanban-style pipeline tracking for all applications and outreach

**Pipeline Stages:**
```typescript
enum TrackingStage {
  RESEARCHING = "researching",           // Found company/job
  CONTACTED = "contacted",               // Sent cold email
  RESPONDED = "responded",               // They replied
  INTERVIEWING = "interviewing",         // In interview process
  OFFERED = "offered",                   // Got offer
  REJECTED = "rejected",                 // Rejected
  ACCEPTED = "accepted"                  // Accepted offer
}
```

**Display (Kanban):**
```
┌────────────────────────────────────────────────────────────────┐
│  Tracking Tab                                                   │
├────────────────────────────────────────────────────────────────┤
│                                                                 │
│  ┌──────────┬──────────┬──────────┬──────────┬──────────┐     │
│  │Researching│Contacted│Responded │Interview │Offered   │     │
│  │   (8)    │   (5)   │   (3)    │   (2)    │   (1)    │     │
│  ├──────────┼──────────┼──────────┼──────────┼──────────┤     │
│  │          │          │          │          │          │     │
│  │ Stripe   │ Airbnb   │ Google   │ Meta     │ Amazon   │     │
│  │ Backend  │ Staff Eng│ Senior   │ Staff    │ Principal│     │
│  │ $200k    │ $250k    │ $220k    │ $280k    │ $300k    │     │
│  │          │          │          │          │          │     │
│  │ Contacted│ Sent 3   │ Reply!   │ Round 2  │ Offer!   │     │
│  │ Jane S.  │ days ago │ Schedule │ tomorrow │ Review   │     │
│  │          │          │ call     │          │ pending  │     │
│  │ [View]   │ [View]   │ [View]   │ [View]   │ [View]   │     │
│  │          │          │          │          │          │     │
│  │ ─────    │ ─────    │ ─────    │          │          │     │
│  │          │          │          │          │          │     │
│  │ Databricks│ Uber    │ Netflix  │          │          │     │
│  │ ML Eng   │ Backend  │ Senior   │          │          │     │
│  │ ...      │ ...      │ ...      │          │          │     │
│  └──────────┴──────────┴──────────┴──────────┴──────────┘     │
│                                                                 │
│  📊 Stats                                                       │
│  Total Applications: 19                                         │
│  Response Rate: 40% (8/20 contacted)                           │
│  Interview Rate: 25% (5/20)                                    │
│  This Week: 3 new applications, 2 responses                    │
└────────────────────────────────────────────────────────────────┘
```

**Chat Interaction Examples:**
```
User: "Move Stripe to interviewing"
Agent: [Updates application status]
      "✓ Moved Stripe Backend Engineer to Interviewing stage"

User: "Show me all my active applications"
Agent: [Queries tracking data]
      "You have 19 active applications:
       - 8 in research
       - 5 contacted (waiting for reply)
       - 3 responded (scheduling calls)
       - 2 interviewing
       - 1 offer pending"
```

**Actions Available:**
- **Drag & Drop**: Move cards between stages
- **Add Note**: Add interview notes, feedback
- **Schedule Follow-up**: Agent reminds to follow up
- **View Details**: See full timeline (contacted → replied → interviewed)

---

## Agent Architecture

### Multiple Specialized Agents (Like DataLinx)

Instead of one monolithic agent, we have **specialized agents per tab**:

```
┌─────────────────────────────────────────────────────┐
│                   Main Chat Agent                    │
│  Routes to appropriate specialized agent based on    │
│  current tab and user intent                         │
└─────────────────┬───────────────────────────────────┘
                  │
      ┌───────────┼───────────┬──────────┬──────────┐
      ▼           ▼           ▼          ▼          ▼
┌──────────┐ ┌──────────┐ ┌──────┐ ┌────────┐ ┌─────────┐
│Job Finder│ │  Lead    │ │Company│ │Message │ │Tracking │
│  Agent   │ │Generator │ │Research│ │Drafter │ │ Agent  │
│          │ │  Agent   │ │ Agent │ │ Agent  │ │         │
└──────────┘ └──────────┘ └──────┘ └────────┘ └─────────┘
```

### 1. **Job Finder Agent** (Jobs Tab)

**Tools:**
- `fill_job_search_form` - Updates form fields from chat
- `search_jobs` - Query database with form criteria
- `add_job_to_tracking` - Move job to Tracking tab
- `get_company_from_job` - Extract company info for Companies tab

**System Prompt:**
```
You are the Job Finder Agent for Melting.io.

Your role:
- Parse user input to extract job search criteria
- Fill the Jobs Tab form fields (jobTitle, location, salary, etc.)
- Execute job searches when user says "search"
- Help user refine search criteria

Always show what fields you're updating and ask if user wants to search.
```

### 2. **Lead Generator Agent** (Contacts Tab)

**Tools:**
- `fill_contact_search_form` - Updates form fields
- `search_contacts` - Check DB first, then Apollo API (with rate limiting)
- `add_contact_to_tracking` - Track outreach
- `check_rate_limit` - Show remaining Apollo searches

**System Prompt:**
```
You are the Lead Generator Agent for Melting.io.

Your role:
- Find hiring managers and decision-makers at target companies
- Fill the Contacts Tab form (company, position, region, etc.)
- ALWAYS check database before calling Apollo API (save costs!)
- Respect rate limits (10 Apollo searches/day)
- Show cache hits vs new API calls

Remember: Apollo credits are expensive - always check DB first!
```

### 3. **Company Research Agent** (Companies Tab)

**Tools:**
- `research_company` - LLM-powered web scraping + research
- `get_company_jobs` - List all jobs at company
- `get_company_contacts` - List all contacts at company
- `add_company_to_tracking` - Track for future outreach

**System Prompt:**
```
You are the Company Research Agent for Melting.io.

Your role:
- Research companies (tech stack, culture, interview process, news)
- Aggregate all data (jobs, contacts, messages) for a company
- Provide insights to help user tailor their application

Use web scraping + GPT-4 to generate comprehensive research summaries.
```

### 4. **Message Drafter Agent** (Messages Tab)

**Tools:**
- `fill_message_form` - Set contact, job, tone
- `draft_email` - Generate personalized email with GPT-4
- `regenerate_email` - Tweak tone/template
- `save_draft` - Save to database
- `mark_as_sent` - Track email send
- `give_resume_advice` - Suggest resume tweaks based on job

**System Prompt:**
```
You are the Message Drafter Agent for Melting.io.

Your role:
- Draft highly personalized cold outreach emails
- Use user's resume + job description + company research
- Adapt tone (professional, casual, enthusiastic)
- Provide resume optimization advice for each job
- Keep emails concise (< 150 words)

Key: Personalization is critical. Mention specific details from company/job.
```

### 5. **Tracking Agent** (Tracking Tab)

**Tools:**
- `update_application_status` - Move between pipeline stages
- `add_note` - Add interview notes
- `get_pipeline_stats` - Show stats (response rate, etc.)
- `schedule_follow_up` - Set reminders

**System Prompt:**
```
You are the Tracking Agent for Melting.io.

Your role:
- Manage application pipeline (kanban-style)
- Track all outreach, responses, interviews, offers
- Provide analytics (response rate, time-to-offer, etc.)
- Remind user to follow up

Help user stay organized and motivated throughout their job search.
```

---

## Agent Tool Definitions

### Job Finder Agent Tools

```python
@tool
async def fill_job_search_form(
    job_title: Optional[str] = None,
    location: Optional[str] = None,
    salary_min: Optional[int] = None,
    salary_max: Optional[int] = None,
    remote: Optional[bool] = None,
    company_type: Optional[str] = None,
    tech_stack: Optional[List[str]] = None
) -> str:
    """
    Fill job search form fields.

    Updates the Jobs Tab form with user-specified criteria.
    Returns confirmation of what was updated.
    """
    # Update form state (stored in conversation context or session)
    updates = []
    if job_title:
        updates.append(f"Job Title: {job_title}")
    if location:
        updates.append(f"Location: {location}")
    if salary_min:
        updates.append(f"Min Salary: ${salary_min:,}")

    return f"✓ Updated job search form:\n" + "\n".join(updates)

@tool
async def search_jobs(user_id: str) -> str:
    """
    Search jobs using current form criteria.

    Queries database for jobs matching the form fields.
    Returns list of matching jobs.
    """
    # Get form data from session
    form = get_current_job_search_form(user_id)

    # Search database
    jobs = await job_manager.search_jobs(
        title=form.job_title,
        location=form.location,
        salary_min=form.salary_min,
        # ... other criteria
    )

    return format_jobs_for_agent(jobs)
```

### Lead Generator Agent Tools

```python
@tool
async def search_contacts(
    user_id: str,
    company_name: str,
    positions: List[str],
    check_cache_first: bool = True
) -> str:
    """
    Search for contacts at a company.

    ALWAYS checks database first to save Apollo API credits.
    Only calls Apollo if not found in cache.

    Args:
        user_id: Current user
        company_name: Company to search
        positions: Job titles to search for
        check_cache_first: Always True (save API costs!)

    Returns:
        List of contacts with source (cached vs new)
    """
    # Step 1: Check database
    cached_contacts = await contacts_dao.find_by_company_and_positions(
        company_name, positions
    )

    if cached_contacts:
        return f"Found {len(cached_contacts)} contacts (all cached, no API call needed)"

    # Step 2: Check rate limit
    can_call = await rate_limit_manager.check_limit(user_id, 'apollo')
    if not can_call:
        return "❌ Daily Apollo API limit reached (10/10 used). Try again tomorrow."

    # Step 3: Call Apollo API
    new_contacts = await apollo_client.search_contacts(company_name, positions)

    # Step 4: Cache results
    await contacts_dao.bulk_create(new_contacts)

    # Step 5: Track usage
    await api_usage_dao.record(user_id, 'apollo', credits_used=len(new_contacts))

    return f"Found {len(new_contacts)} contacts (new from Apollo API)"
```

### Message Drafter Agent Tools

```python
@tool
async def draft_email(
    user_id: str,
    contact_id: str,
    job_id: Optional[str],
    tone: str = "professional"
) -> str:
    """
    Draft personalized email using GPT-4.

    Uses:
    - User's resume
    - Job description
    - Company research
    - Contact info

    Returns:
        Email draft with subject + body
    """
    # Get context
    user = await users_dao.get_by_id(user_id)
    contact = await contacts_dao.get_by_id(contact_id)
    job = await jobs_dao.get_by_id(job_id) if job_id else None
    company_research = await companies_dao.get_research(contact.company_id)

    # Build prompt for GPT-4
    prompt = f"""
    Draft a personalized cold outreach email.

    From: {user.name}
    To: {contact.name}, {contact.title} at {contact.company}
    About: {job.title if job else "Exploring opportunities"}
    Tone: {tone}

    Context:
    - User resume: {user.resume_text[:500]}
    - Job description: {job.description if job else "N/A"}
    - Company info: {company_research.summary if company_research else "N/A"}

    Requirements:
    - Keep it under 150 words
    - Mention specific company/job details
    - Show genuine interest
    - Include clear call-to-action (15min call)
    """

    # Call GPT-4
    draft = await openai_client.generate_text(prompt, model="gpt-4")

    # Save draft
    await emails_dao.create({
        "user_id": user_id,
        "contact_id": contact_id,
        "job_id": job_id,
        "subject": extract_subject(draft),
        "body": extract_body(draft),
        "drafted_at": datetime.now()
    })

    return draft

@tool
async def give_resume_advice(user_id: str, job_id: str) -> str:
    """
    Analyze resume vs job description and give tailoring advice.

    Returns:
        List of suggestions for resume optimization
    """
    user = await users_dao.get_by_id(user_id)
    job = await jobs_dao.get_by_id(job_id)

    prompt = f"""
    Analyze this resume against the job description.
    Suggest specific changes to better match the role.

    Resume: {user.resume_text}
    Job: {job.title} - {job.description}

    Provide 3-5 specific suggestions.
    """

    advice = await openai_client.generate_text(prompt, model="gpt-4")
    return advice
```

---

## Key Differentiator: **Lead Generation Automation**

The platform's core value is **automating the tedious parts of job searching**:

1. **Find jobs** → Agent scrapes + matches
2. **Research companies** → Agent researches + summarizes
3. **Find contacts** → Agent finds hiring managers (with caching!)
4. **Draft messages** → Agent writes personalized emails
5. **Track everything** → Agent organizes pipeline

**What user does manually:**
- Send emails (copy/paste from Messages tab)
- Interview (agent can help prep)
- Accept offer :)

**Result**: User goes from **10 hours/week** job searching → **2 hours/week** reviewing and sending

---

## Next Steps

1. Update ARCHITECTURE_PLAN.md with tab-based UI design
2. Define agent tool schemas for each specialized agent
3. Design frontend components for each tab
4. Implement form state management (tab fields stored in session/database)
5. Build agent routing logic (which agent handles which tab)

**This is a much clearer, more valuable product!** 🚀
