# Melting.io Product Roadmap
## The "Clay.ai for Job Searchers"

> **Vision**: Build the all-in-one job search automation platform that combines data enrichment, AI personalization, and workflow automation - specifically for job seekers.

---

## Core Value Proposition

**What Clay does for B2B sales, Melting does for job searching:**
- **Data enrichment** from multiple sources (Apollo, LinkedIn, job boards)
- **AI-powered personalization** (GPT-4 email drafting, company research)
- **Workflow automation** (multi-step sequences with no-code interface)
- **Aggressive caching** to minimize API costs
- **Lead generation system** for job searching

**Time savings**: 10 hours/week → 2 hours/week on job search tasks

---

## Clay.ai Concepts → Melting.io Equivalents

| Clay Feature | Melting.io Equivalent | Status |
|-------------|----------------------|---------|
| **Tables with records** | Tabs with entities (Jobs, Contacts, Companies) | ✅ Built |
| **Data enrichment integrations** | Apollo.io for contacts, web scraping for companies | ⏳ Next |
| **AI columns (GPT)** | Message drafting, company research, resume advice | ⏳ Phase 10-11 |
| **Workflow automation** | Agent-powered workflows per tab | ⏳ Phase 12-14 |
| **Aggressive caching** | DB-first strategy to save API costs | ✅ Planned |
| **Cost tracking** | Rate limiting + usage tracking | ⏳ Phase 18 |
| **Email sequences** | Tracking pipeline + follow-ups | ⏳ Phase 11 |

---

## Product Architecture Overview

### Tab-Based Structure (Similar to Clay's Tables)

1. **Jobs Tab** 🎯 - Find job listings matching criteria
2. **Contacts Tab** 👥 - Find hiring managers at target companies
3. **Companies Tab** 🏢 - Research companies, view all data in one place
4. **Messages Tab** ✉️ - Generate personalized outreach emails
5. **Tracking Tab** 📊 - Kanban pipeline for application tracking

### Specialized Agents (Like Clay's AI Columns)

1. **Job Finder Agent** - Parses input, fills form, searches jobs
2. **Lead Generator Agent** - Finds hiring managers with aggressive caching
3. **Company Research Agent** - LLM-powered company intelligence
4. **Message Drafter Agent** - Generates personalized emails with GPT-4
5. **Tracking Agent** - Manages pipeline, provides analytics

---

## Complete Build Roadmap

### ✅ **Phases 1-7: Jobs & Companies Infrastructure (COMPLETED)**

- Database schema (companies, jobs tables)
- Pydantic models (Company, Job)
- DAOs (CompaniesDAO, JobsDAO)
- Managers (CompanyManager, JobManager)
- API routes (companies.py, jobs.py)
- Module tests + E2E tests
- **Result**: 97 tests passing (32 E2E + 65 module)

---

### 🔄 **Phase 8: Scraper Module (NEXT)**
*Populate job listings from company career pages*

**Architecture:**
- Independent scraper module (background jobs with Celery)
- Scrapes company career pages
- Uses `bulk_upsert` to insert/update jobs
- Deactivates jobs no longer on career page
- Stores raw HTML/markdown in TEXT fields (S3 migration later)

**Deliverables:**
- `src/melting/scraper/` module
- Job scraper for common ATS platforms (Greenhouse, Lever, Ashby)
- Generic HTML scraper with fallbacks
- Scheduler for daily/weekly scraping
- Tests for scraper logic

**Files to Create:**
- `src/melting/scraper/base_scraper.py`
- `src/melting/scraper/greenhouse_scraper.py`
- `src/melting/scraper/lever_scraper.py`
- `src/melting/scraper/generic_scraper.py`
- `src/melting/scraper/scheduler.py`

---

### ⏳ **Phase 9: Contacts Domain**
*Apollo.io integration with aggressive caching*

**Database Schema:**
```sql
CREATE TABLE contacts (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    company_id UUID REFERENCES companies(id),

    -- Contact info
    first_name VARCHAR(100),
    last_name VARCHAR(100),
    email VARCHAR(255),
    title VARCHAR(255),

    -- LinkedIn data
    linkedin_url TEXT,
    connection_level VARCHAR(10),  -- "1st", "2nd", "3rd+"

    -- Apollo metadata
    apollo_id VARCHAR(100),
    is_hiring BOOLEAN DEFAULT FALSE,

    -- Source tracking
    source VARCHAR(50),  -- "apollo", "linkedin", "manual"

    -- Timestamps
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);

CREATE INDEX idx_contacts_company_id ON contacts(company_id);
CREATE INDEX idx_contacts_email ON contacts(email);
CREATE UNIQUE INDEX idx_contacts_apollo_id ON contacts(apollo_id);
```

**Infrastructure:**
1. Contacts DAO with caching logic
2. Contact Manager with Apollo API integration
3. Rate limiting (10 Apollo searches/day per user)
4. API routes for contact search
5. Module + E2E tests

**Key Pattern - DB-First Caching:**
```python
async def search_contacts(user_id, company_id, positions):
    # Step 1: Check database first (save API costs!)
    cached = await contacts_dao.find_by_company_and_positions(
        company_id, positions
    )

    if cached:
        return {
            "contacts": cached,
            "source": "cache",
            "api_call_made": False
        }

    # Step 2: Check rate limit
    if not await rate_limit_manager.check_limit(user_id, 'apollo'):
        raise ValidationException("Daily Apollo API limit reached")

    # Step 3: Call Apollo API
    results = await apollo_client.search_contacts(...)

    # Step 4: Cache results permanently
    await contacts_dao.bulk_create(results)

    # Step 5: Track usage
    await api_usage_dao.record(user_id, 'apollo', len(results))

    return {
        "contacts": results,
        "source": "apollo_api",
        "api_call_made": True
    }
```

**Cost Optimization:**
- Cache contacts **forever** (never expire)
- ALWAYS check DB before calling Apollo
- Expected savings: 80-90% reduction in API calls

---

### ⏳ **Phase 10: Messages Domain**
*GPT-4 powered email drafting*

**Database Schema:**
```sql
CREATE TABLE emails (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID REFERENCES users(id),
    contact_id UUID REFERENCES contacts(id),
    job_id UUID REFERENCES jobs(id),

    -- Email content
    subject VARCHAR(500),
    body TEXT,
    tone VARCHAR(50),  -- "professional", "casual", "enthusiastic"
    template VARCHAR(50),  -- "cold_outreach", "referral_request", "follow_up"

    -- Status
    status VARCHAR(50) DEFAULT 'draft',  -- "draft", "sent", "bounced", "replied"

    -- Tracking
    drafted_at TIMESTAMP DEFAULT NOW(),
    sent_at TIMESTAMP,
    opened_at TIMESTAMP,
    replied_at TIMESTAMP,

    -- Timestamps
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);

CREATE INDEX idx_emails_user_id ON emails(user_id);
CREATE INDEX idx_emails_contact_id ON emails(contact_id);
CREATE INDEX idx_emails_status ON emails(status);
```

**Infrastructure:**
1. Emails DAO
2. Message Manager with GPT-4 integration
3. OpenAI rate limiting (100 messages/day per user)
4. Resume advice generation
5. API routes for message drafting
6. Module + E2E tests

**Key Features:**
- Draft personalized emails using: user resume + job description + company research + contact info
- Multiple tones: professional, casual, enthusiastic
- Resume optimization advice per job
- Email templates: cold outreach, referral request, follow-up
- Keep emails concise (< 150 words)

**Example Tool:**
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

    Uses: user resume + job description + company research + contact info
    Returns: Email draft with subject + body
    """
    # Get context
    user = await users_dao.get_by_id(user_id)
    contact = await contacts_dao.get_by_id(contact_id)
    job = await jobs_dao.get_by_id(job_id) if job_id else None
    company = await companies_dao.get_by_id(contact.company_id)

    # Build prompt for GPT-4
    prompt = f"""
    Draft a personalized cold outreach email.

    From: {user.name}
    To: {contact.name}, {contact.title} at {company.name}
    About: {job.title if job else "Exploring opportunities"}
    Tone: {tone}

    Context:
    - User resume: {user.resume_text[:500]}
    - Job description: {job.description if job else "N/A"}
    - Company info: {company.description}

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
        "tone": tone,
        "drafted_at": datetime.now()
    })

    return draft
```

---

### ⏳ **Phase 11: Tracking Domain**
*Kanban pipeline for application tracking*

**Database Schema:**
```sql
CREATE TABLE applications (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID REFERENCES users(id),
    job_id UUID REFERENCES jobs(id),
    company_id UUID REFERENCES companies(id),
    contact_id UUID REFERENCES contacts(id),

    -- Pipeline stage
    stage VARCHAR(50) DEFAULT 'researching',
    -- "researching", "contacted", "responded", "interviewing", "offered", "rejected", "accepted"

    -- Timeline
    researched_at TIMESTAMP,
    contacted_at TIMESTAMP,
    responded_at TIMESTAMP,
    interviewing_at TIMESTAMP,
    offered_at TIMESTAMP,
    rejected_at TIMESTAMP,
    accepted_at TIMESTAMP,

    -- Notes
    notes TEXT,

    -- Timestamps
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE application_notes (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    application_id UUID REFERENCES applications(id),
    user_id UUID REFERENCES users(id),

    -- Note content
    note_type VARCHAR(50),  -- "interview", "follow_up", "general"
    content TEXT,

    -- Timestamps
    created_at TIMESTAMP DEFAULT NOW()
);

CREATE INDEX idx_applications_user_id ON applications(user_id);
CREATE INDEX idx_applications_stage ON applications(stage);
CREATE INDEX idx_applications_company_id ON applications(company_id);
```

**Infrastructure:**
1. Applications DAO
2. Tracking Manager (pipeline logic)
3. API routes for tracking
4. Analytics (response rate, time-to-offer)
5. Module + E2E tests

**Pipeline Stages:**
```typescript
enum TrackingStage {
  RESEARCHING = "researching",      // Found company/job
  CONTACTED = "contacted",           // Sent cold email
  RESPONDED = "responded",           // They replied
  INTERVIEWING = "interviewing",     // In interview process
  OFFERED = "offered",               // Got offer
  REJECTED = "rejected",             // Rejected
  ACCEPTED = "accepted"              // Accepted offer
}
```

**Analytics Features:**
- Response rate: % of contacted → responded
- Interview rate: % of responded → interviewing
- Time to offer: Days from contact → offer
- Best performing companies/job types
- This week stats: new applications, responses

---

### ⏳ **Phase 12: Agent Tools Layer**
*LangChain tools that wrap domain managers*

**File Structure:**
```
src/melting/agents/
├── tools/
│   ├── __init__.py
│   ├── job_tools.py           # Job search tools
│   ├── contact_tools.py       # Contact search tools
│   ├── company_tools.py       # Company research tools
│   ├── message_tools.py       # Email drafting tools
│   └── tracking_tools.py      # Pipeline tracking tools
└── prompts/
    ├── job_finder_prompt.txt
    ├── lead_generator_prompt.txt
    ├── company_research_prompt.txt
    ├── message_drafter_prompt.txt
    └── tracking_agent_prompt.txt
```

**Example Tools:**

**Job Tools:**
```python
# agents/tools/job_tools.py
from langchain.tools import tool

@tool
async def fill_job_search_form(
    job_title: Optional[str] = None,
    location: Optional[str] = None,
    salary_min: Optional[int] = None,
    remote: Optional[bool] = None
) -> str:
    """
    Updates Jobs Tab form fields from user input.
    Returns confirmation of what was updated.
    """
    updates = []
    if job_title:
        updates.append(f"Job Title: {job_title}")
    if location:
        updates.append(f"Location: {location}")
    if salary_min:
        updates.append(f"Min Salary: ${salary_min:,}")

    return f"✓ Updated job search form:\n" + "\n".join(updates)

@tool
async def search_jobs_tool(user_id: str) -> str:
    """
    Searches jobs using current form criteria.
    Queries database for jobs matching the form fields.
    """
    from melting.core.jobs import job_manager

    # Get form data from session
    form = get_current_job_search_form(user_id)

    # Search database
    result = await job_manager.search_jobs(
        title=form.job_title,
        location=form.location,
        salary_min=form.salary_min,
        is_active=True
    )

    return format_jobs_for_agent(result["jobs"])
```

**Contact Tools:**
```python
# agents/tools/contact_tools.py
@tool
async def search_contacts_tool(
    user_id: str,
    company_name: str,
    positions: List[str]
) -> str:
    """
    Search for contacts at a company.

    ALWAYS checks database first to save Apollo API credits.
    Only calls Apollo if not found in cache.
    """
    from melting.core.contacts import contact_manager

    result = await contact_manager.search_contacts(
        user_id=user_id,
        company_name=company_name,
        positions=positions
    )

    if result["source"] == "cache":
        return f"✓ Found {len(result['contacts'])} contacts (cached, no API call)"
    else:
        return f"✓ Found {len(result['contacts'])} contacts (new from Apollo API)"

@tool
async def check_rate_limit_tool(user_id: str, api_name: str) -> str:
    """Check remaining API calls for today."""
    from melting.core.rate_limiting import rate_limit_manager

    usage = await rate_limit_manager.get_usage(user_id, api_name)
    limit = await rate_limit_manager.get_limit(api_name)

    return f"API Usage: {usage}/{limit} {api_name} calls used today"
```

**Message Tools:**
```python
# agents/tools/message_tools.py
@tool
async def draft_email_tool(
    user_id: str,
    contact_id: str,
    job_id: Optional[str] = None,
    tone: str = "professional"
) -> str:
    """
    Draft personalized email using GPT-4.
    Uses user resume + job description + company research.
    """
    from melting.core.messages import message_manager

    draft = await message_manager.draft_email(
        user_id=user_id,
        contact_id=contact_id,
        job_id=job_id,
        tone=tone
    )

    return draft

@tool
async def give_resume_advice_tool(user_id: str, job_id: str) -> str:
    """
    Analyze resume vs job description and give tailoring advice.
    """
    from melting.core.messages import message_manager

    advice = await message_manager.give_resume_advice(
        user_id=user_id,
        job_id=job_id
    )

    return advice
```

---

### ⏳ **Phase 13: Specialized Agents**
*One agent per tab with custom system prompts*

**1. Job Finder Agent**
```python
# agents/job_finder_agent.py
from langchain.agents import AgentExecutor
from langchain_anthropic import ChatAnthropic

class JobFinderAgent:
    """Agent for Jobs Tab - searches and filters jobs"""

    def __init__(self):
        self.llm = ChatAnthropic(model="claude-sonnet-4")
        self.tools = [
            fill_job_search_form,
            search_jobs_tool,
            add_job_to_tracking_tool
        ]
        self.system_prompt = load_prompt("job_finder_prompt.txt")

    async def run(self, user_input: str, user_id: str) -> str:
        """Process user input for Jobs Tab"""
        executor = AgentExecutor(
            agent=create_agent(self.llm, self.tools, self.system_prompt),
            tools=self.tools
        )
        return await executor.arun(user_input)
```

**System Prompt:**
```
You are the Job Finder Agent for Melting.io.

Your role:
- Parse user input to extract job search criteria
- Fill the Jobs Tab form fields (jobTitle, location, salary, etc.)
- Execute job searches when user says "search"
- Help user refine search criteria

Always show what fields you're updating and ask if user wants to search.

Examples:
User: "I want backend engineering roles in SF"
You: ✓ Set job title to 'Backend Engineer' and location to 'San Francisco'
     Ready to search? Say 'search' to find matching jobs.

User: "salary above 180k"
You: ✓ Set minimum salary to $180,000
     Current search: Backend Engineer in San Francisco, $180K+ salary
     Say 'search' to find matching jobs.
```

**2. Lead Generator Agent**
```python
# agents/lead_generator_agent.py
class LeadGeneratorAgent:
    """Agent for Contacts Tab - finds hiring managers"""

    def __init__(self):
        self.llm = ChatAnthropic(model="claude-sonnet-4")
        self.tools = [
            fill_contact_search_form,
            search_contacts_tool,
            check_rate_limit_tool,
            add_contact_to_tracking_tool
        ]
        self.system_prompt = load_prompt("lead_generator_prompt.txt")
```

**System Prompt:**
```
You are the Lead Generator Agent for Melting.io.

Your role:
- Find hiring managers and decision-makers at target companies
- Fill the Contacts Tab form (company, position, region, etc.)
- ALWAYS check database before calling Apollo API (save costs!)
- Respect rate limits (10 Apollo searches/day)
- Show cache hits vs new API calls

CRITICAL: Apollo credits are expensive ($0.50-$1 per contact).
ALWAYS check the database first before calling Apollo API.

Examples:
User: "Find engineering managers at Stripe"
You: ✓ Searching for Engineering Managers at Stripe
     [Checks database first]
     Found 3 contacts (all cached, no API call needed)
     - Jane Smith, Engineering Manager
     - John Doe, VP Engineering
     - Sarah Lee, Director of Engineering

     API Usage: 7/10 Apollo searches used today

User: "Find contacts at Airbnb"
You: ✓ Searching for contacts at Airbnb
     [Database check: no results]
     [Checking rate limit: 7/10 used]
     [Calling Apollo API...]
     Found 2 contacts (new from Apollo API)
     - Mike Johnson, Engineering Manager
     - Lisa Chen, Senior Engineering Manager

     API Usage: 9/10 Apollo searches used today
```

**3. Company Research Agent**
```python
# agents/company_research_agent.py
class CompanyResearchAgent:
    """Agent for Companies Tab - researches companies"""

    def __init__(self):
        self.llm = ChatAnthropic(model="claude-sonnet-4")
        self.tools = [
            research_company_tool,
            get_company_jobs_tool,
            get_company_contacts_tool,
            add_company_to_tracking_tool
        ]
        self.system_prompt = load_prompt("company_research_prompt.txt")
```

**4. Message Drafter Agent**
```python
# agents/message_drafter_agent.py
class MessageDrafterAgent:
    """Agent for Messages Tab - drafts emails"""

    def __init__(self):
        self.llm = ChatAnthropic(model="claude-sonnet-4")
        self.tools = [
            fill_message_form,
            draft_email_tool,
            regenerate_email_tool,
            save_draft_tool,
            mark_as_sent_tool,
            give_resume_advice_tool
        ]
        self.system_prompt = load_prompt("message_drafter_prompt.txt")
```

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

Examples:
User: "Draft an email to Jane Smith about the Senior Backend role at Stripe"
You: [Drafts personalized email using resume + job description + company research]

     Subject: Backend Engineer passionate about payment systems

     Hi Jane,

     I noticed the Senior Backend Engineer opening at Stripe. With 5 years
     of experience building distributed systems at [Company], I'm excited
     about the opportunity to work on payment infrastructure at scale.

     I recently built a system handling 100K transactions/second, and I'm
     particularly interested in Stripe's approach to API reliability.

     Would you have 15 minutes next week to discuss the role?

     Best,
     [User]

     ---
     💡 Resume Advice for this job:
     - Highlight your payment systems experience
     - Mention specific scale numbers (100K TPS)
     - Add any fintech or API design projects
```

**5. Tracking Agent**
```python
# agents/tracking_agent.py
class TrackingAgent:
    """Agent for Tracking Tab - manages pipeline"""

    def __init__(self):
        self.llm = ChatAnthropic(model="claude-sonnet-4")
        self.tools = [
            update_application_status_tool,
            add_note_tool,
            get_pipeline_stats_tool,
            schedule_follow_up_tool
        ]
        self.system_prompt = load_prompt("tracking_agent_prompt.txt")
```

---

### ⏳ **Phase 14: Main Router Agent**
*Routes user input to appropriate specialized agent*

```python
# agents/router_agent.py
class MainRouterAgent:
    """
    Main agent that routes to specialized agents based on:
    - Current tab context
    - User intent from message
    """

    def __init__(self):
        self.agents = {
            "jobs": JobFinderAgent(),
            "contacts": LeadGeneratorAgent(),
            "companies": CompanyResearchAgent(),
            "messages": MessageDrafterAgent(),
            "tracking": TrackingAgent()
        }

    async def route(
        self,
        message: str,
        current_tab: str,
        user_id: str
    ) -> str:
        """Route to appropriate agent"""

        # Determine intent (use LLM for complex routing)
        intent = await self.determine_intent(message, current_tab)

        # Route to specialized agent
        if intent["tab"] == "jobs":
            return await self.agents["jobs"].run(message, user_id)
        elif intent["tab"] == "contacts":
            return await self.agents["contacts"].run(message, user_id)
        # ... etc

    async def determine_intent(self, message: str, current_tab: str):
        """Use LLM to determine which agent should handle this"""
        prompt = f"""
        User is on the {current_tab} tab and said: "{message}"

        Which agent should handle this?
        - jobs: Job searching and filtering
        - contacts: Finding hiring managers
        - companies: Company research
        - messages: Email drafting
        - tracking: Pipeline management

        Return JSON: {{"tab": "...", "reason": "..."}}
        """

        result = await self.llm.generate(prompt)
        return json.loads(result)
```

---

### ⏳ **Phase 15: Frontend - Tab-Based UI**
*React/Next.js with form-based tabs*

**Tech Stack:**
- Next.js 14 (App Router)
- TypeScript
- Tailwind CSS
- Shadcn/ui components
- React Query for data fetching
- Zustand for state management

**File Structure:**
```
frontend/
├── app/
│   ├── (dashboard)/
│   │   ├── jobs/
│   │   │   └── page.tsx
│   │   ├── contacts/
│   │   │   └── page.tsx
│   │   ├── companies/
│   │   │   └── page.tsx
│   │   ├── messages/
│   │   │   └── page.tsx
│   │   └── tracking/
│   │       └── page.tsx
│   └── layout.tsx
├── components/
│   ├── tabs/
│   │   ├── JobsTab.tsx
│   │   ├── ContactsTab.tsx
│   │   ├── CompaniesTab.tsx
│   │   ├── MessagesTab.tsx
│   │   └── TrackingTab.tsx
│   ├── chat/
│   │   ├── ChatInterface.tsx
│   │   └── ChatMessage.tsx
│   └── shared/
│       ├── TabLayout.tsx
│       └── FormField.tsx
└── lib/
    ├── api.ts
    └── store.ts
```

**Tab Layout Pattern:**
```typescript
// Each tab follows this pattern
interface TabProps {
  userId: string;
}

export function JobsTab({ userId }: TabProps) {
  return (
    <TabLayout>
      {/* Top: Form Fields */}
      <FormSection>
        <FormField label="Job Title" name="jobTitle" />
        <FormField label="Location" name="location" />
        <FormField label="Salary Min" name="salaryMin" type="number" />
        <Button onClick={handleSearch}>Search</Button>
      </FormSection>

      {/* Bottom: Results */}
      <ResultsSection>
        {jobs.map(job => (
          <JobCard key={job.id} job={job} />
        ))}
      </ResultsSection>

      {/* Right Sidebar: Chat */}
      <ChatInterface
        currentTab="jobs"
        onMessage={handleAgentMessage}
      />
    </TabLayout>
  );
}
```

**Key Components:**

**1. JobsTab.tsx**
```typescript
export function JobsTab({ userId }: TabProps) {
  const [form, setForm] = useState<JobSearchForm>({});
  const [jobs, setJobs] = useState<Job[]>([]);

  const handleSearch = async () => {
    const results = await api.searchJobs(form);
    setJobs(results.jobs);
  };

  return (
    <div className="grid grid-cols-[1fr_400px] gap-4">
      <div>
        {/* Form + Results */}
        <JobSearchForm form={form} onChange={setForm} />
        <JobResults jobs={jobs} />
      </div>

      <ChatInterface
        currentTab="jobs"
        onFormUpdate={setForm}
        onSearch={handleSearch}
      />
    </div>
  );
}
```

**2. ContactsTab.tsx**
```typescript
export function ContactsTab({ userId }: TabProps) {
  const [form, setForm] = useState<ContactSearchForm>({});
  const [contacts, setContacts] = useState<Contact[]>([]);
  const [rateLimit, setRateLimit] = useState({ used: 0, limit: 10 });

  const handleSearch = async () => {
    const results = await api.searchContacts(form);
    setContacts(results.contacts);
    setRateLimit(results.rateLimit);
  };

  return (
    <div className="grid grid-cols-[1fr_400px] gap-4">
      <div>
        <ContactSearchForm form={form} onChange={setForm} />
        <ContactResults
          contacts={contacts}
          source={results.source}
        />
        <RateLimitBanner used={rateLimit.used} limit={rateLimit.limit} />
      </div>

      <ChatInterface currentTab="contacts" />
    </div>
  );
}
```

**3. TrackingTab.tsx (Kanban Board)**
```typescript
export function TrackingTab({ userId }: TabProps) {
  const [applications, setApplications] = useState<Application[]>([]);

  const stages = [
    'researching',
    'contacted',
    'responded',
    'interviewing',
    'offered'
  ];

  return (
    <div className="grid grid-cols-[1fr_400px] gap-4">
      <div>
        {/* Kanban Board */}
        <div className="grid grid-cols-5 gap-4">
          {stages.map(stage => (
            <KanbanColumn
              key={stage}
              stage={stage}
              applications={applications.filter(a => a.stage === stage)}
              onDrop={handleDrop}
            />
          ))}
        </div>

        <PipelineStats applications={applications} />
      </div>

      <ChatInterface currentTab="tracking" />
    </div>
  );
}
```

---

### ⏳ **Phase 16: Session/State Management**
*Track form state and conversation context*

**Backend Session Storage:**
```python
# src/melting/core/session/session_manager.py
class SessionManager:
    """Manages user session state across tabs"""

    async def get_session(self, user_id: str) -> UserSession:
        """Get or create user session"""
        session = await redis_client.get(f"session:{user_id}")
        if not session:
            session = UserSession(user_id=user_id)
            await self.save_session(session)
        return session

    async def update_form(
        self,
        user_id: str,
        tab: str,
        form_data: dict
    ):
        """Update form data for a specific tab"""
        session = await self.get_session(user_id)
        session.forms[tab] = form_data
        await self.save_session(session)
```

**Session Schema:**
```python
from pydantic import BaseModel
from typing import Dict, List, Optional

class Message(BaseModel):
    role: str  # "user" or "assistant"
    content: str
    timestamp: datetime

class JobSearchForm(BaseModel):
    job_title: Optional[str] = None
    location: Optional[str] = None
    salary_min: Optional[int] = None
    salary_max: Optional[int] = None
    remote: Optional[bool] = None
    company_type: Optional[str] = None

class ContactSearchForm(BaseModel):
    company_name: Optional[str] = None
    positions: List[str] = []
    region: Optional[str] = None
    hiring: Optional[bool] = None

class MessageForm(BaseModel):
    contact_id: Optional[str] = None
    job_id: Optional[str] = None
    tone: str = "professional"
    template: str = "cold_outreach"

class UserSession(BaseModel):
    user_id: str
    current_tab: str = "jobs"
    forms: Dict[str, Any] = {
        "jobs": JobSearchForm(),
        "contacts": ContactSearchForm(),
        "messages": MessageForm()
    }
    conversation_history: List[Message] = []
    created_at: datetime = datetime.now()
    updated_at: datetime = datetime.now()
```

**Redis Storage:**
- Store sessions in Redis with 7-day TTL
- Update on every form change or agent interaction
- Frontend polls session state every 500ms

---

### ⏳ **Phase 17: Company Research Module**
*LLM-powered web scraping + research*

**Data Sources:**
- Crunchbase (funding, stage, investors)
- LinkedIn (employee count, growth rate)
- Glassdoor (culture, interview difficulty)
- Blind (real employee sentiment)
- GitHub (tech stack, activity)
- Stack Overflow Jobs (tech stack)
- Built With (website tech stack)

**Database Schema:**
```sql
CREATE TABLE company_research (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    company_id UUID REFERENCES companies(id),

    -- Funding data
    funding_stage VARCHAR(50),
    total_funding DECIMAL,
    investors TEXT[],

    -- Growth metrics
    employee_count INTEGER,
    growth_rate DECIMAL,
    hiring_velocity INTEGER,  -- Engineers hired per month

    -- Tech stack
    tech_stack TEXT[],

    -- Culture
    glassdoor_rating DECIMAL,
    interview_difficulty DECIMAL,
    culture_summary TEXT,

    -- Response patterns
    response_rate DECIMAL,  -- % of cold emails that get replies
    best_contact_time VARCHAR(50),  -- "Tuesday-Thursday mornings"

    -- AI-generated insights
    summary TEXT,
    talking_points TEXT[],

    -- Timestamps
    researched_at TIMESTAMP DEFAULT NOW(),
    created_at TIMESTAMP DEFAULT NOW()
);
```

**Research Pipeline:**
```python
# src/melting/research/company_researcher.py
class CompanyResearcher:
    """Researches companies using multiple sources + LLM"""

    async def research_company(self, company_id: str) -> CompanyResearch:
        """
        Full research pipeline:
        1. Scrape company website
        2. Query external APIs (Crunchbase, LinkedIn)
        3. Analyze with GPT-4
        4. Generate summary and talking points
        """
        company = await companies_dao.get_by_id(company_id)

        # Parallel data collection
        results = await asyncio.gather(
            self.scrape_company_website(company.website),
            self.get_crunchbase_data(company.name),
            self.get_glassdoor_data(company.name),
            self.analyze_github_activity(company.name)
        )

        # Combine data
        combined = self.combine_research_data(results)

        # Generate AI summary
        summary = await self.generate_summary(combined)

        # Save to database
        return await company_research_dao.create({
            "company_id": company_id,
            **combined,
            "summary": summary
        })

    async def generate_summary(self, data: dict) -> str:
        """Use GPT-4 to generate insights"""
        prompt = f"""
        Analyze this company data and provide insights for a job seeker:

        Company: {data['name']}
        Funding: {data['funding_stage']} (${data['total_funding']})
        Tech Stack: {data['tech_stack']}
        Culture: {data['culture_summary']}
        Interview: {data['interview_process']}

        Provide:
        1. Key talking points for cold outreach
        2. What to highlight in resume
        3. Interview preparation tips
        4. Culture fit assessment
        """

        return await openai_client.generate_text(prompt, model="gpt-4")
```

**Output Example:**
```json
{
  "company": "Stripe",
  "funding_stage": "Series H ($6.5B)",
  "growth_trajectory": "🔥 Hypergrowth (40% YoY)",
  "employee_count": 8000,
  "hiring_velocity": 20,
  "tech_stack": ["Ruby", "Scala", "Go", "React"],
  "glassdoor_rating": 4.5,
  "interview_difficulty": 4.2,
  "culture_summary": "High ownership, move fast, written communication",
  "response_rate": 0.40,
  "best_contact_time": "Tuesday-Thursday 10am-12pm",
  "summary": "Stripe is in hypergrowth mode, aggressively hiring engineers...",
  "talking_points": [
    "Recent API v2 launch shows focus on developer experience",
    "Expanding to APAC markets - infrastructure scaling challenges",
    "Investing heavily in ML for fraud detection",
    "Engineering blog shows strong technical culture"
  ]
}
```

---

### ⏳ **Phase 18: Cost Optimization**
*Aggressive caching for expensive APIs*

**Rate Limiting Infrastructure:**
```sql
CREATE TABLE rate_limits (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID REFERENCES users(id),
    api_name VARCHAR(50),  -- "apollo", "openai", "crunchbase"

    -- Limits
    daily_limit INTEGER,

    -- Usage tracking
    used_today INTEGER DEFAULT 0,
    last_reset TIMESTAMP DEFAULT NOW(),

    -- Timestamps
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW(),

    UNIQUE(user_id, api_name)
);

CREATE TABLE api_usage (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID REFERENCES users(id),
    api_name VARCHAR(50),

    -- Usage details
    endpoint VARCHAR(255),
    credits_used INTEGER,
    cost_usd DECIMAL(10, 4),

    -- Context
    request_data JSONB,
    response_summary TEXT,

    -- Timestamps
    created_at TIMESTAMP DEFAULT NOW()
);
```

**Cost Tracking:**
```python
# src/melting/core/rate_limiting/rate_limit_manager.py
class RateLimitManager:
    """Manages API rate limits and cost tracking"""

    async def check_limit(self, user_id: str, api_name: str) -> bool:
        """Check if user has remaining API calls"""
        limit = await rate_limits_dao.get_limit(user_id, api_name)

        # Reset daily counter if needed
        if limit.last_reset.date() < datetime.now().date():
            await rate_limits_dao.reset_daily_usage(user_id, api_name)
            limit.used_today = 0

        return limit.used_today < limit.daily_limit

    async def record_usage(
        self,
        user_id: str,
        api_name: str,
        credits_used: int,
        cost_usd: float
    ):
        """Record API usage and cost"""
        await rate_limits_dao.increment_usage(user_id, api_name, credits_used)
        await api_usage_dao.create({
            "user_id": user_id,
            "api_name": api_name,
            "credits_used": credits_used,
            "cost_usd": cost_usd
        })
```

**Default Limits (MVP):**
- **Apollo.io**: 10 contact searches/day per user (~$10/day max)
- **OpenAI**: 100 chat messages/day per user (~$5/day max)
- **Crunchbase**: 20 company lookups/day (~$2/day max)

**Caching Strategy:**
```python
# ALWAYS check cache first for expensive APIs

# Apollo contacts - cache FOREVER
async def search_contacts(company_id, positions):
    # Check DB first
    cached = await contacts_dao.find_by_company(company_id)
    if cached:
        return cached  # No API call!

    # Call API only if not cached
    results = await apollo_client.search(...)
    await contacts_dao.bulk_create(results)  # Cache permanently
    return results

# Company research - cache for 30 days
async def research_company(company_id):
    cached = await company_research_dao.get(company_id)
    if cached and cached.age_days < 30:
        return cached

    # Refresh if stale
    fresh = await researcher.research(company_id)
    return fresh
```

**Expected Cost Savings:**
- **Apollo**: 80-90% reduction (most contacts cached after first search)
- **OpenAI**: 60-70% reduction (email drafts cached, templates reused)
- **Overall**: $17/day → $3-5/day per active user

---

### ⏳ **Phase 19: Analytics & Insights**
*Help user optimize their job search*

**Database Schema:**
```sql
CREATE TABLE user_analytics (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID REFERENCES users(id),

    -- Funnel metrics
    jobs_viewed INTEGER DEFAULT 0,
    contacts_found INTEGER DEFAULT 0,
    emails_drafted INTEGER DEFAULT 0,
    emails_sent INTEGER DEFAULT 0,
    responses_received INTEGER DEFAULT 0,
    interviews_scheduled INTEGER DEFAULT 0,
    offers_received INTEGER DEFAULT 0,

    -- Performance metrics
    response_rate DECIMAL,  -- responses / emails_sent
    interview_rate DECIMAL,  -- interviews / responses
    offer_rate DECIMAL,  -- offers / interviews

    -- Timing metrics
    avg_time_to_response_hours INTEGER,
    avg_time_to_interview_days INTEGER,
    avg_time_to_offer_days INTEGER,

    -- Cost metrics
    total_cost_usd DECIMAL(10, 2),
    cost_per_response_usd DECIMAL(10, 2),
    cost_per_interview_usd DECIMAL(10, 2),

    -- Best performing
    best_company_type VARCHAR(100),
    best_email_template VARCHAR(100),
    best_contact_day VARCHAR(20),
    best_contact_time VARCHAR(20),

    -- Weekly snapshots
    week_start DATE,

    -- Timestamps
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);
```

**Analytics Manager:**
```python
# src/melting/core/analytics/analytics_manager.py
class AnalyticsManager:
    """Calculates and tracks user analytics"""

    async def calculate_metrics(self, user_id: str) -> UserAnalytics:
        """Calculate all metrics for user"""

        # Get applications
        apps = await applications_dao.get_by_user(user_id)

        # Calculate funnel
        total_apps = len(apps)
        contacted = len([a for a in apps if a.contacted_at])
        responded = len([a for a in apps if a.responded_at])
        interviewed = len([a for a in apps if a.interviewing_at])
        offered = len([a for a in apps if a.offered_at])

        # Calculate rates
        response_rate = responded / contacted if contacted > 0 else 0
        interview_rate = interviewed / responded if responded > 0 else 0
        offer_rate = offered / interviewed if interviewed > 0 else 0

        # Calculate timing
        avg_time_to_response = self.calculate_avg_time(
            apps, 'contacted_at', 'responded_at'
        )

        # Get costs
        costs = await api_usage_dao.get_total_cost(user_id)
        cost_per_response = costs / responded if responded > 0 else 0

        # Find best performers
        best_performers = await self.analyze_best_performers(user_id)

        return UserAnalytics(
            user_id=user_id,
            total_applications=total_apps,
            response_rate=response_rate,
            interview_rate=interview_rate,
            offer_rate=offer_rate,
            avg_time_to_response_hours=avg_time_to_response,
            total_cost_usd=costs,
            cost_per_response_usd=cost_per_response,
            **best_performers
        )

    async def analyze_best_performers(self, user_id: str) -> dict:
        """Identify what's working best"""

        # Query applications grouped by various dimensions
        by_company_type = await applications_dao.group_by_response_rate(
            user_id, 'company_type'
        )
        by_template = await emails_dao.group_by_response_rate(
            user_id, 'template'
        )
        by_day = await emails_dao.group_by_response_rate(
            user_id, 'day_of_week'
        )
        by_time = await emails_dao.group_by_response_rate(
            user_id, 'hour_of_day'
        )

        return {
            "best_company_type": max(by_company_type, key=lambda x: x['rate']),
            "best_email_template": max(by_template, key=lambda x: x['rate']),
            "best_contact_day": max(by_day, key=lambda x: x['rate']),
            "best_contact_time": max(by_time, key=lambda x: x['rate'])
        }
```

**Dashboard Display:**
```typescript
interface DashboardStats {
  thisMonth: {
    jobsApplied: number;
    contactsReached: number;
    responseRate: number;
    interviewRate: number;
    offers: number;
  };
  costs: {
    apollo: number;
    openai: number;
    total: number;
    costPerResponse: number;
  };
  bestPerforming: {
    companyType: string;
    emailTemplate: string;
    bestDay: string;
    bestTime: string;
  };
  trends: {
    weeklyApplications: number[];
    weeklyResponses: number[];
  };
}
```

---

### ⏳ **Phase 20: Polish & Launch**
*Final touches before v1.0*

**1. Onboarding Flow**
```typescript
// New user onboarding steps
const onboardingSteps = [
  {
    step: 1,
    title: "Upload Resume",
    description: "We'll use this to personalize your outreach",
    action: "upload_resume"
  },
  {
    step: 2,
    title: "Set Job Preferences",
    description: "What kind of roles are you looking for?",
    action: "set_preferences"
  },
  {
    step: 3,
    title: "Connect Apollo.io",
    description: "Optional: Connect your Apollo account for more contacts",
    action: "connect_apollo"
  },
  {
    step: 4,
    title: "Start Searching!",
    description: "Let's find your next opportunity",
    action: "complete"
  }
];
```

**2. Email Integration (Optional)**
```python
# Gmail API integration for tracking
# - Track email opens (tracking pixel)
# - Track link clicks
# - Auto-update application status when reply detected
```

**3. Mobile Responsive UI**
- Responsive design for all tabs
- Mobile-optimized chat interface
- Touch-friendly Kanban board

**4. Export Features**
```python
# Export application history
@router.get("/api/tracking/export")
async def export_applications(user_id: str, format: str = "csv"):
    """Export applications to CSV/Excel"""
    apps = await applications_dao.get_by_user(user_id)

    if format == "csv":
        return generate_csv(apps)
    elif format == "excel":
        return generate_excel(apps)
```

**5. Webhooks/Notifications**
```python
# Remind user to follow up
@scheduled_task(interval="daily")
async def send_follow_up_reminders():
    """Send reminders for applications needing follow-up"""

    # Find applications waiting for reply > 3 days
    apps = await applications_dao.get_pending_follow_ups()

    for app in apps:
        await notifications.send_email(
            user_id=app.user_id,
            subject="Time to follow up with {app.company_name}",
            body=f"You contacted {app.company_name} 3 days ago..."
        )
```

---

## Phase 21-30: Advanced Clay-Like Features

### ⏳ **Phase 21: Workflow Builder**
*Visual workflow automation like Clay*

**Concept:**
```
User creates workflows like:
1. Find jobs at YC startups
2. Research each company
3. Find hiring manager
4. Draft personalized email
5. Add to tracking
6. Schedule follow-up in 3 days
```

**UI:**
- Drag-and-drop workflow builder
- Pre-built workflow templates
- Schedule workflows to run daily/weekly
- Monitor workflow execution

**Implementation:**
```python
# src/melting/workflows/workflow_engine.py
class WorkflowEngine:
    """Executes user-defined workflows"""

    async def run_workflow(self, workflow_id: str, user_id: str):
        """Execute a workflow"""
        workflow = await workflows_dao.get(workflow_id)

        for step in workflow.steps:
            result = await self.execute_step(step, user_id)

            # Pass result to next step
            context = {**context, **result}
```

---

### ⏳ **Phase 22: Multi-Source Job Aggregation**
*Like Clay's multiple data sources*

**Job Sources:**
- ✅ Company career pages (direct scraping)
- LinkedIn Jobs API
- Indeed API
- AngelList/Wellfound
- Y Combinator job board
- Hacker News "Who's Hiring?"
- RemoteOK
- We Work Remotely

**Unified Schema:**
```python
class JobSource:
    """Abstraction for different job sources"""

    async def scrape(self, filters: dict) -> List[Job]:
        """Each source implements this"""
        pass

# Sources:
sources = [
    LinkedInJobSource(),
    IndeedJobSource(),
    CareerPageScraper(),
    YCJobBoardSource(),
    HackerNewsSource()
]
```

---

### ⏳ **Phase 23: Advanced Filtering & Scoring**
*Clay's powerful filtering + AI scoring*

**AI-Powered Job Matching:**
```python
async def calculate_match_score(job: Job, user: User) -> float:
    """
    Calculate how well a job matches the user.

    Factors:
    - Skills match (user resume vs job requirements)
    - Company culture fit (user preferences vs company culture)
    - Salary match
    - Career growth potential
    - Response likelihood (based on historical data)
    """

    prompt = f"""
    Rate how well this job matches the candidate (0-100):

    Job: {job.title} at {job.company}
    Requirements: {job.requirements}

    Candidate Resume: {user.resume_text}
    Preferences: {user.preferences}

    Return JSON: {{"score": 0-100, "reasons": ["...", "..."]}}
    """

    result = await openai_client.generate(prompt)
    return result["score"]
```

**Smart Filtering:**
```typescript
interface SmartFilters {
  matchScore: number;  // > 80%
  companyStage: string[];  // ["Series A", "Series B"]
  hasHiringManager: boolean;  // Only jobs where we found contact
  responseLikelihood: "high" | "medium" | "low";
  salaryMatch: boolean;  // Within user's range
}
```

---

### ⏳ **Phase 24: Contact Enrichment Pipeline**
*Clay's waterfall enrichment strategy*

**Multi-Source Contact Finding:**
```python
# Try multiple sources in order
async def find_contact(company: str, position: str):
    # 1. Check database (cached)
    cached = await contacts_dao.find(company, position)
    if cached:
        return cached

    # 2. Try Apollo.io
    apollo_result = await apollo_client.search(company, position)
    if apollo_result:
        await contacts_dao.create(apollo_result)
        return apollo_result

    # 3. Try Hunter.io (email finder)
    hunter_result = await hunter_client.find_email(company, position)
    if hunter_result:
        await contacts_dao.create(hunter_result)
        return hunter_result

    # 4. Try LinkedIn scraping
    linkedin_result = await linkedin_scraper.find(company, position)
    if linkedin_result:
        await contacts_dao.create(linkedin_result)
        return linkedin_result

    # 5. Try company website scraping
    website_result = await website_scraper.find_contact(company, position)
    return website_result
```

**Email Verification:**
```python
# Verify emails before sending
async def verify_email(email: str) -> bool:
    """Use NeverBounce or ZeroBounce to verify"""
    result = await email_verifier.verify(email)
    return result.deliverable
```

---

### ⏳ **Phase 25: Smart Sequences**
*Clay's email sequences + follow-ups*

**Sequence Example:**
```python
class EmailSequence:
    """Multi-step email sequence"""

    steps = [
        {
            "day": 0,
            "template": "initial_cold_email",
            "subject": "Backend Engineer passionate about {company_value_prop}"
        },
        {
            "day": 3,
            "template": "follow_up_different_angle",
            "subject": "Quick question about {specific_project}",
            "condition": "no_reply"
        },
        {
            "day": 7,
            "template": "final_follow_up_value_add",
            "subject": "Thought you'd find this interesting",
            "condition": "no_reply",
            "attachment": "relevant_article"
        },
        {
            "day": 14,
            "action": "mark_no_response",
            "condition": "no_reply"
        }
    ]
```

**AI-Powered Optimization:**
- A/B test subject lines
- Test different email templates
- Learn from response patterns
- Adjust timing based on response rates

---

### ⏳ **Phase 26: Company Intelligence Layer**
*Deep company insights like Clay's enrichment*

**Data Sources:**
- Crunchbase (funding, stage, investors)
- LinkedIn (employee count, growth rate)
- Glassdoor (culture, interview difficulty)
- Blind (real employee sentiment)
- GitHub (tech stack, activity)
- Stack Overflow Jobs (tech stack)
- Built With (website tech stack)
- Google News (recent news)

**AI-Generated Insights:**
```json
{
  "company": "Stripe",
  "funding": {
    "stage": "Series H",
    "amount": "$6.5B",
    "investors": ["Sequoia", "a16z", "Tiger Global"]
  },
  "growth": {
    "trajectory": "🔥 Hypergrowth (40% YoY)",
    "employee_count": 8000,
    "hiring_velocity": 20
  },
  "engineering": {
    "tech_stack": ["Ruby", "Scala", "Go", "React"],
    "eng_blog_activity": "Very active (3 posts/month)",
    "github_activity": "High (500+ commits/week)",
    "oss_projects": ["Stripe CLI", "Veneur", "Sorbet"]
  },
  "culture": {
    "glassdoor_rating": 4.5,
    "interview_difficulty": 4.2,
    "summary": "High ownership, move fast, written communication",
    "blind_sentiment": "Generally positive, good WLB"
  },
  "outreach": {
    "response_rate": 0.40,
    "best_time": "Tuesday-Thursday 10am-12pm",
    "avg_time_to_response": "48 hours"
  },
  "talking_points": [
    "Recent API v2 launch shows focus on developer experience",
    "Expanding to APAC - infrastructure scaling challenges",
    "Investing in ML for fraud detection",
    "Strong technical blog culture"
  ]
}
```

---

### ⏳ **Phase 27: Analytics Dashboard**
*Clay's powerful reporting + insights*

**Dashboard Sections:**

**1. Funnel Analytics**
```
Jobs Found: 150
  ↓ Applied: 47 (31%)
    ↓ Contacted: 35 (74%)
      ↓ Responded: 14 (40%)
        ↓ Interviewed: 7 (50%)
          ↓ Offered: 2 (29%)
```

**2. Cost Analysis**
```
Total API Costs: $10.80
  - Apollo: $8.50 (17 contacts @ $0.50 each)
  - OpenAI: $2.30 (47 emails @ $0.05 each)

Cost per Response: $0.77
Cost per Interview: $1.54
Cost per Offer: $5.40
```

**3. Performance Insights**
```
Best Performing:
🏆 Company Type: Series B startups (60% response rate)
🏆 Email Template: "Casual + project mention" (52% response)
🏆 Contact Day: Tuesday (65% open rate)
🏆 Contact Time: 10am-12pm (58% response rate)

Recommendations:
• Focus on Series B startups (3x better response rate)
• Send emails Tuesday mornings for best results
• Use "casual + project" template (proven highest response)
```

**4. Time Analysis**
```
Average Time to:
  - First Response: 48 hours
  - Interview: 7 days
  - Offer: 21 days

Fastest Company: Stripe (14 days to offer)
Slowest Company: Google (45 days to offer)
```

---

### ⏳ **Phase 28: Team Collaboration**
*Share workflows and templates*

**Features:**
- **Template Library**: Community-shared email templates
- **Workflow Marketplace**: Pre-built workflows (e.g., "YC Startup Outreach")
- **Shared Company Research**: Everyone benefits from cached research
- **Public Stats**: Aggregate response rates per company
- **Template Ratings**: Users rate templates by effectiveness

**Example:**
```typescript
interface SharedTemplate {
  id: string;
  name: string;
  category: "cold_outreach" | "follow_up" | "referral_request";
  subject: string;
  body: string;
  tone: string;
  author: string;

  // Performance metrics
  timesUsed: number;
  avgResponseRate: number;
  rating: number;
  reviews: number;
}
```

---

### ⏳ **Phase 29: Chrome Extension**
*Clay's browser extension for quick actions*

**Features:**

**1. LinkedIn Integration**
- Click button on job posting → Add to Melting.io
- Hover over name → See cached contact info
- One-click add contact to outreach list

**2. Quick Contact Lookup**
```javascript
// Inject button on LinkedIn profiles
if (isLinkedInProfile()) {
  const button = createButton("Add to Melting.io");
  button.onClick = async () => {
    const profile = extractProfileData();
    await api.addContact(profile);
    showToast("Contact added!");
  };
}
```

**3. One-Click Apply**
- From any job board → Add to pipeline
- Auto-extract job details
- Find hiring manager automatically

**4. Email Tracking**
- Track opens/clicks when sending from Gmail
- Auto-update application status
- Show tracking pixel in drafts

---

### ⏳ **Phase 30: AI Career Coach**
*Beyond Clay - personalized coaching*

**Features:**

**1. Interview Prep**
```python
@tool
async def generate_interview_questions(job_id: str) -> List[str]:
    """Generate likely interview questions based on job description"""
    job = await jobs_dao.get_by_id(job_id)

    prompt = f"""
    Generate 10 interview questions for this role:

    Job: {job.title}
    Company: {job.company}
    Requirements: {job.requirements}

    Include:
    - Technical questions
    - Behavioral questions
    - Company-specific questions
    """

    questions = await openai_client.generate(prompt)
    return questions
```

**2. Salary Negotiation**
```python
@tool
async def analyze_offer(
    offer_amount: int,
    job_title: str,
    location: str
) -> dict:
    """Analyze offer vs market data"""

    # Get market data
    market_data = await get_market_salary(job_title, location)

    # Calculate percentile
    percentile = calculate_percentile(offer_amount, market_data)

    return {
        "offer": offer_amount,
        "market_median": market_data.median,
        "market_p75": market_data.p75,
        "percentile": percentile,
        "recommendation": "accept" if percentile > 60 else "negotiate",
        "talking_points": [
            f"Market median is ${market_data.median}",
            f"Top performers earn ${market_data.p90}",
            "Consider total comp (equity, bonus, etc.)"
        ]
    }
```

**3. Resume Optimization**
```python
@tool
async def optimize_resume(user_id: str, job_id: str) -> dict:
    """Real-time resume suggestions per job"""

    user = await users_dao.get_by_id(user_id)
    job = await jobs_dao.get_by_id(job_id)

    prompt = f"""
    Analyze resume vs job requirements:

    Resume: {user.resume_text}
    Job: {job.title} - {job.requirements}

    Provide specific suggestions to improve match.
    """

    suggestions = await openai_client.generate(prompt)
    return suggestions
```

**4. Career Path Planning**
```python
@tool
async def plan_career_path(
    current_role: str,
    target_role: str,
    years: int
) -> dict:
    """Generate career progression plan"""

    prompt = f"""
    Create career path from {current_role} to {target_role} in {years} years.

    Include:
    - Skills to develop
    - Projects to build
    - Companies to target
    - Timeline milestones
    """

    plan = await openai_client.generate(prompt)
    return plan
```

**5. Skills Gap Analysis**
```python
@tool
async def analyze_skills_gap(user_id: str, target_jobs: List[str]) -> dict:
    """Identify skill gaps vs target jobs"""

    user = await users_dao.get_by_id(user_id)
    jobs = await jobs_dao.get_by_ids(target_jobs)

    # Extract required skills from jobs
    required_skills = extract_skills(jobs)

    # Extract user's current skills
    user_skills = extract_skills_from_resume(user.resume_text)

    # Find gaps
    gaps = required_skills - user_skills

    return {
        "has_skills": user_skills,
        "needed_skills": gaps,
        "learning_recommendations": [
            {
                "skill": skill,
                "priority": "high" if skill in critical_skills else "medium",
                "resources": get_learning_resources(skill)
            }
            for skill in gaps
        ]
    }
```

---

## Competitive Advantage vs Clay

| Feature | Clay | Melting.io |
|---------|------|------------|
| **Domain** | General B2B sales | Job searching (niche focus) |
| **Target Users** | Sales teams, SDRs | Job seekers |
| **Pricing** | $349/mo (steep) | $29-79/mo (accessible) |
| **Learning Curve** | Steep (power users) | Simple (agent-driven, tab-based) |
| **Personalization** | Generic B2B | Job-specific (resume, interviews, offers) |
| **Job Sources** | None | Multi-source job aggregation |
| **Career Coaching** | None | AI interview prep, salary negotiation |
| **Cost** | High | Low (aggressive caching) |

---

## Monetization Strategy

### **Pricing Tiers:**

**Free Tier:**
- 5 job searches/day
- 3 Apollo contacts/day
- 10 AI email drafts/month
- Basic tracking
- Community templates

**Pro - $29/month:**
- Unlimited job searches
- 10 Apollo contacts/day
- 100 AI drafts/month
- Workflow automation
- Email sequences
- Analytics dashboard
- Chrome extension

**Premium - $79/month:**
- Everything in Pro
- 30 Apollo contacts/day
- Unlimited AI drafts
- AI interview prep
- Salary negotiation coach
- Resume optimization
- Priority support
- Advanced workflows
- Custom integrations

**Enterprise - Custom:**
- Team collaboration
- Shared templates
- White-label
- Custom workflows
- Dedicated support
- API access

---

## Revenue Projections

**Assumptions:**
- 10,000 free users
- 1,000 Pro users ($29/mo)
- 100 Premium users ($79/mo)

**Monthly Revenue:**
- Pro: $29,000
- Premium: $7,900
- **Total MRR**: $36,900

**Annual Revenue:** $442,800

**At Scale (100K users, 5% conversion):**
- 5,000 Pro users → $145K MRR
- 500 Premium users → $39.5K MRR
- **Total MRR**: $184.5K
- **ARR**: $2.2M

**With 10% conversion and enterprise:**
- **ARR**: $5M+

**Clay.ai did $50M ARR** - job search market is bigger!

---

## Technical Stack Summary

### **Backend:**
- Python 3.12
- FastAPI (async API)
- PostgreSQL (structured data)
- Redis (sessions, caching)
- S3 (file storage)
- Celery (background jobs, scraping)

### **AI/ML:**
- LangChain (agent framework)
- Anthropic Claude Sonnet (agent routing, parsing)
- OpenAI GPT-4 (email drafting, research)
- Vector DB (future: semantic job search)

### **Frontend:**
- Next.js 14 (App Router)
- TypeScript
- Tailwind CSS
- Shadcn/ui components
- React Query
- Zustand (state management)

### **External APIs:**
- Apollo.io (contact enrichment)
- Crunchbase (company data)
- Hunter.io (email verification)
- Clearbit (company enrichment)

### **Infrastructure:**
- Docker
- AWS ECS (container orchestration)
- RDS (PostgreSQL)
- ElastiCache (Redis)
- CloudWatch (monitoring)

---

## Success Metrics

### **Product Metrics:**
- **User Activation**: % who complete onboarding
- **Engagement**: Daily/weekly active users
- **Conversion**: Free → Pro → Premium
- **Retention**: Monthly churn rate
- **NPS**: Net Promoter Score

### **Business Metrics:**
- **MRR**: Monthly Recurring Revenue
- **ARR**: Annual Recurring Revenue
- **CAC**: Customer Acquisition Cost
- **LTV**: Lifetime Value
- **LTV/CAC Ratio**: > 3x is healthy

### **Usage Metrics:**
- Jobs searched per user
- Contacts found per user
- Emails drafted per user
- Response rate (how well emails perform)
- Time to first offer

---

## Go-to-Market Strategy

### **Phase 1: MVP Launch (Months 1-3)**
- Target: Tech job seekers (engineers, PMs, designers)
- Channel: Product Hunt, Hacker News, Reddit (r/cscareerquestions)
- Goal: 100 paying users

### **Phase 2: Growth (Months 4-12)**
- Content marketing (SEO for "how to find job", "cold email templates")
- Partnerships with bootcamps (Lambda School, App Academy)
- Referral program (1 month free for referrals)
- Goal: 1,000 paying users

### **Phase 3: Scale (Year 2)**
- Paid ads (Google, LinkedIn)
- Enterprise sales (career services at universities)
- International expansion
- Goal: 10,000 paying users

---

## Why This Will Succeed

**1. Massive Market:**
- 70M+ job seekers in US alone
- Highly motivated buyers (finding job = life-changing)
- Willingness to pay (job search tools are ROI-positive)

**2. Clear Value Prop:**
- Save 8 hours/week on job search
- Find better opportunities (AI matching)
- Get more responses (personalized outreach)

**3. Network Effects:**
- Shared templates improve over time
- Company research benefits all users
- Response rate data improves for everyone

**4. Competitive Moat:**
- Data accumulation (contacts, company research)
- AI models trained on response patterns
- Workflow templates from successful users

**5. Proven Model:**
- Clay.ai did $50M ARR with similar concept
- Job search market is larger than B2B sales
- Lower price point = broader market

---

## Next Steps: Immediate Priorities

### **Week 1-2: Scraper Module (Phase 8)**
Build job scraping infrastructure to populate job listings.

### **Week 3-4: Contacts Domain (Phase 9)**
Apollo.io integration with aggressive caching strategy.

### **Week 5-6: Messages Domain (Phase 10)**
GPT-4 email drafting and resume advice.

### **Week 7-8: Agent Tools (Phase 12)**
LangChain tools that wrap all domain managers.

### **Week 9-12: Frontend (Phase 15)**
React tab-based UI with chat interface.

### **Month 4: Beta Launch**
Invite 10-20 beta users to test full product.

### **Month 5: Public Launch**
Product Hunt launch, start charging.

---

## This Is The Vision 🚀

**Build the Clay.ai for job searchers** - an all-in-one platform that:
- Automates the tedious 80% of job searching
- Uses AI to personalize every interaction
- Provides actionable insights and coaching
- Saves 8+ hours per week
- Dramatically improves job search outcomes

**The market is massive, the problem is real, and the solution is achievable.**

Let's build it! 💪
