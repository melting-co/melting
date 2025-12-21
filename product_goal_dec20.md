# Melting Intelligence Platform - Product Vision

**Date:** December 20, 2024

## The Big Idea

Transform Melting from a manual job search tool into an **autonomous job hunting platform**. When a user adds a company to their list, the system automatically:

1. Finds all matched jobs at that company
2. Discovers contacts worth reaching out to
3. Generates personalized outreach messages
4. Optionally auto-sends or queues drafts for review

Beyond automation, provide **conversational AI assistants** that help users:
- Discover opportunities in the market
- Research companies deeply
- Craft and manage outreach
- Prepare for interviews with mock simulations

---

## System Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                   INDUSTRY SCOUT AGENT                       │
│  Discovery & Market Intelligence                             │
│  • "What AI startups raised Series A this month?"           │
│  • "Any hackathons in SF focused on developer tools?"       │
│  • "Who's hiring for ML engineers right now?"               │
├─────────────────────────────────────────────────────────────┤
│                          ↓                                   │
│              User discovers & TRACKS COMPANY                 │
├─────────────────────────────────────────────────────────────┤
│                          ↓                                   │
│              HUNT WORKFLOW (Automated Script)                │
│         Jobs → Contacts → Scoring → Drafts                  │
│         (Deterministic pipeline + targeted LLM calls)       │
├─────────────────────────────────────────────────────────────┤
│                          ↓                                   │
│                 COMPANY EXPERT AGENT                         │
│  Deep Company Context (pre-loaded from Hunt)                │
│  • Research mode - answer questions about company           │
│  • Outreach mode - send messages, update strategy           │
│  • Interview prep - mock interviews for specific jobs       │
└─────────────────────────────────────────────────────────────┘
```

---

## Component 1: Industry Scout Agent

**Purpose:** Broad market intelligence and company discovery

**Persona:** A well-connected insider who knows what's happening in tech

**Capabilities:**
- Find recently funded companies (by stage, industry, location)
- Identify companies hiring in specific domains (AI, fintech, climate, etc.)
- Surface networking events, hackathons, conferences
- Track industry trends and emerging players
- Recommend companies based on user's interests and background

**Example Conversations:**
```
User: "What fintech companies raised Series A in the last 3 months?"
Scout: "Here are 8 fintech companies that raised Series A recently:
        1. Ramp - $150M for corporate cards
        2. Mercury - $120M for startup banking
        ..."

User: "Any AI hackathons in SF this month?"
Scout: "Found 3 upcoming events:
        1. AGI House Hackathon - Jan 15
        2. Anthropic Developer Day - Jan 20
        ..."

User: "Tell me more about Ramp"
Scout: "Want me to switch you to Company Expert mode for Ramp?
        I can help you research, reach out, or prep for interviews."
```

**Data Sources:**
- Funding news (Crunchbase, TechCrunch, RSS feeds)
- Aggregated job market data (from our scraped companies)
- Event platforms (Luma, Eventbrite, Meetup)
- Tech news feeds

**Handoff:** Transitions user to Company Expert Agent when they want to pursue a specific company

---

## Component 2: Hunt Workflow (Automated)

**Purpose:** Automated pipeline that runs when user tracks a company

**Trigger:** `JobHuntManager.track_company()` fires async background task

**Key Design Decision:** This is a **deterministic script**, not an agent. LLM is only used for specific tasks (scoring, personalization, email writing). This makes it:
- Predictable and debuggable
- Much cheaper (no reasoning tokens)
- Faster (can parallelize non-LLM steps)
- Easy to retry individual steps

**Pipeline:**

```
User tracks company (returns immediately)
         │
         ▼ (async background)
┌────────────────────────────────┐
│  1. Discover Jobs              │
│     • Check cache (7-day fresh)│
│     • Try Greenhouse/Lever/Ashby
│     • Queue career scrape if needed
└────────────────────────────────┘
         │
         ▼
┌────────────────────────────────┐
│  2. Discover Contacts          │
│     • Apollo people search     │
│     • Free operation (no credits)
└────────────────────────────────┘
         │
         ▼
┌────────────────────────────────┐
│  3. Rule-Based Filtering       │  ← No LLM (fast)
│     • Title keywords           │
│     • Seniority matching       │
│     • Location proximity       │
└────────────────────────────────┘
         │
         ▼
┌────────────────────────────────┐
│  4. LLM Scoring (Top N only)   │  ← LLM call
│     • Relevance to user        │
│     • Personalization hooks    │
│     • "Mention their work on X"│
└────────────────────────────────┘
         │
         ▼
┌────────────────────────────────┐
│  5. Message Generation         │  ← LLM call
│     • Personalized subject     │
│     • Personalized body        │
│     • Uses hooks from step 4   │
└────────────────────────────────┘
         │
         ▼
┌────────────────────────────────┐
│  6. Create Drafts or Send      │
│     • Based on user preferences│
│     • auto_draft: save for review
│     • auto_send: send immediately
└────────────────────────────────┘
```

**User Preferences** (stored in `users.details` JSONB):
```json
{
  "hunt_preferences": {
    "auto_discover": true,
    "auto_draft": true,
    "auto_send": false,
    "max_contacts_per_company": 3,
    "contact_seniority_filter": ["manager", "director"],
    "target_roles": ["recruiter", "engineering_manager"]
  }
}
```

---

## Component 3: Company Expert Agent

**Purpose:** Deep assistance for pursuing a specific company opportunity

**Persona:** A knowledgeable career coach who knows everything about the target company

**Pre-loaded Context:**
- Company profile (from Apollo enrichment)
- All job listings (from hunt workflow)
- Contact list with match scores
- User's resume and preferences
- Draft messages already created
- Personalization hooks identified
- Previous conversation history

### Mode 1: Research

**Purpose:** Answer questions about the company, explain fit, provide insights

**Example Conversations:**
```
User: "What's the engineering culture like at Ramp?"
Expert: "Based on their job postings and public info:
        - They emphasize speed and ownership
        - Tech stack: Python, TypeScript, Postgres
        - Remote-first with NYC hub
        - Your background in fintech APIs is a strong match..."

User: "Which role should I apply for?"
Expert: "Looking at your resume and their openings:
        1. Senior Backend Engineer (92% match) - your payments experience
        2. Staff Engineer (78% match) - requires more system design
        I'd recommend the Senior role. Want me to draft outreach?"
```

### Mode 2: Outreach

**Purpose:** Manage messaging strategy, send emails, craft responses

**Tools Available:**
- `send_email` - Send a message
- `update_draft` - Modify existing draft
- `update_outreach_plan` - Change strategy for this company
- `search_contacts` - Find specific contacts by criteria

**Example Conversations:**
```
User: "Send that email to the recruiter"
Expert: [Sends email, updates contact status]
        "Sent! I've marked Sarah as 'waiting_for_response'.
        I'll notify you when she replies."

User: "She replied asking for my availability"
Expert: "Great response! Here's a draft reply with your calendar link.
        Want me to send it, or would you like to edit first?"
```

### Mode 3: Interview Prep

**Purpose:** Mock interviews tailored to the specific job and company

**Context Used:**
- Job description (requirements, responsibilities)
- Company values and culture
- User's resume (to tailor questions)
- Role level (adjust difficulty)

**Capabilities:**
- **Behavioral questions** tailored to company values
- **Technical questions** based on job requirements
- **Company-specific questions** ("Why Ramp?")
- **Feedback on answers** with improvement suggestions

**Example Session:**
```
User: "Mock interview me for the Senior SWE role at Ramp"
Expert: "I'll conduct a 30-minute mock interview covering:
        - 2 behavioral questions (Ramp values ownership and speed)
        - 2 technical questions (API design, since that's the role focus)
        - 1 'Why Ramp?' question

        Ready to begin?

        First question: Tell me about a time you had to ship
        something fast without sacrificing quality. What tradeoffs
        did you make?"

User: [Answers]

Expert: "Good answer! You showed clear decision-making. To strengthen it:
        - Quantify the timeline ('shipped in 3 days vs 2 weeks')
        - Connect to Ramp's value of speed
        - Mention what you'd do differently

        Next question: Design an API for..."
```

---

## Agent Handoff Pattern

The two agents can seamlessly transition:

```
┌─────────────────────────────────────────────────────────────┐
│ INDUSTRY SCOUT                                               │
├─────────────────────────────────────────────────────────────┤
│ User: "What AI companies just raised Series A?"             │
│                                                              │
│ Scout: "Here are 5 AI companies that raised Series A:       │
│         1. Anthropic - $450M                                │
│         2. Mistral - $400M                                  │
│         3. Cohere - $270M                                   │
│         ..."                                                │
│                                                              │
│ User: "Tell me more about Anthropic"                        │
│                                                              │
│ Scout: "Want me to switch you to Company Expert mode?       │
│         I can help you research, reach out, or prep for     │
│         interviews at Anthropic."                           │
│                                                              │
│ User: "Yes"                                                 │
├─────────────────────────────────────────────────────────────┤
│ [HANDOFF - Context passed to Company Expert]                │
├─────────────────────────────────────────────────────────────┤
│ COMPANY EXPERT (Anthropic)                                  │
├─────────────────────────────────────────────────────────────┤
│ Expert: "I've loaded Anthropic's profile. They have 12      │
│          open engineering roles. Based on your resume,      │
│          3 are strong matches:                              │
│          1. Senior Software Engineer - API (94% match)      │
│          2. Research Engineer (82% match)                   │
│          3. Infrastructure Engineer (78% match)             │
│                                                              │
│          I also found 4 contacts worth reaching out to.     │
│                                                              │
│          What would you like to do?                         │
│          • Research the company more                        │
│          • Review outreach drafts                           │
│          • Start interview prep"                            │
└─────────────────────────────────────────────────────────────┘
```

---

## Technical Implementation

### New Files Needed

```
src/melting/core/
├── hunt/
│   ├── job_hunt_manager.py          # Modify: add hunt trigger
│   └── company_hunt_orchestrator.py # NEW: workflow orchestration
│
├── matching/
│   ├── matching_manager.py          # Modify: implement real scoring
│   ├── rule_matcher.py              # NEW: fast rule-based filtering
│   └── llm_scorer.py                # NEW: LLM scoring + personalization
│
├── outreach/
│   └── message_generator.py         # NEW: LLM email generation
│
└── dao/
    └── hunt_runs_dao.py             # NEW: track hunt executions

src/melting/agents/
├── company_expert_agent.py          # Modify: add modes, context loading
├── company_expert_tools.py          # Modify: add interview tools
├── industry_scout_agent.py          # NEW: market intelligence agent
└── industry_scout_tools.py          # NEW: funding, events, trends tools
```

### Database Changes

New table for tracking hunt executions:
```sql
CREATE TABLE hunt_runs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES users(id),
    company_id UUID NOT NULL REFERENCES companies(id),
    status VARCHAR(20) DEFAULT 'running',  -- running, completed, failed
    started_at TIMESTAMP DEFAULT NOW(),
    completed_at TIMESTAMP,
    jobs_discovered INT DEFAULT 0,
    contacts_discovered INT DEFAULT 0,
    contacts_matched INT DEFAULT 0,
    drafts_created INT DEFAULT 0,
    messages_sent INT DEFAULT 0,
    error_message TEXT,
    created_at TIMESTAMP DEFAULT NOW()
);
```

---

## Implementation Timeline

| Phase | Component | Effort | Dependencies |
|-------|-----------|--------|--------------|
| 1 | Hunt Workflow | 3-4 days | Foundation for everything |
| 2 | Company Expert Refactor | 2-3 days | Needs hunt context |
| 3 | Interview Prep Mode | 2-3 days | Part of Company Expert |
| 4 | Industry Scout Agent | 5-7 days | Independent, can parallelize |

**Total: ~2-3 weeks**

### Phase 1: Hunt Workflow (Foundation)
- HuntRunsDAO + database migration
- CompanyHuntOrchestrator skeleton
- RuleMatcher implementation
- LLMScorer implementation
- MessageGenerator implementation
- Wire into track_company() trigger
- User preferences in JSONB

### Phase 2: Company Expert Refactor
- Add mode concept (research/outreach/interview)
- Context pre-loading from hunt results
- Modify system prompt for mode-aware behavior

### Phase 3: Interview Prep Mode
- Mock interview simulation logic
- Question generation based on JD + company
- Answer feedback and scoring
- Add to Company Expert as mode

### Phase 4: Industry Scout Agent
- New agent with market intelligence persona
- Funding data integration (Crunchbase or scraping)
- Events integration (Luma/Eventbrite)
- Handoff mechanism to Company Expert

---

## Why This Can Be Built Fast

The existing codebase provides:

| Component | Status | Reuse |
|-----------|--------|-------|
| 3-layer architecture | ✅ | Add new managers, same pattern |
| Job/contact discovery | ✅ | Hunt workflow calls existing methods |
| Apollo integration | ✅ | Contact enrichment ready |
| LLM patterns | ✅ | `llm_extractor.py` as template |
| Agent infrastructure | ✅ | LangChain + tools ready |
| Email drafts/send | ✅ | Hunt plugs right in |
| Background tasks | ✅ | APScheduler pattern |
| User preferences | ✅ | JSONB details column |

**The foundation is solid.** Most new work is orchestration and LLM services, not infrastructure.

---

## Success Metrics

1. **Hunt Automation**
   - Time from "track company" to "drafts ready": < 60 seconds
   - Match accuracy: users send >50% of generated drafts

2. **Company Expert**
   - User engagement: average 5+ messages per company session
   - Interview prep: users rate mock interviews as "helpful"

3. **Industry Scout**
   - Discovery: users track 30%+ of companies Scout recommends
   - Retention: users return to Scout weekly for market updates

---

---

# Community Vision: Career Platform for Young People in Tech

Beyond automation, Melting becomes a **community hub** connecting young professionals with opportunities, mentors, and each other.

## Community Pillars

```
┌─────────────────────────────────────────────────────────────┐
│                      MELTING COMMUNITY                       │
├─────────────────────────────────────────────────────────────┤
│                                                              │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐          │
│  │  COMMUNITY  │  │   EVENTS    │  │ MENTORSHIP  │          │
│  │    HUB      │  │             │  │    HUB      │          │
│  ├─────────────┤  ├─────────────┤  ├─────────────┤          │
│  │ Discussion  │  │ Hackathons  │  │ Find mentors│          │
│  │ Job sharing │  │ Hiring events│ │ Book sessions│         │
│  │ Wins/losses │  │ Workshops   │  │ Industry Q&A│          │
│  │ Advice      │  │ Networking  │  │ Career advice│         │
│  └─────────────┘  └─────────────┘  └─────────────┘          │
│                                                              │
│  ┌─────────────────────────────────────────────────────┐    │
│  │              STARTUP ↔ TALENT MATCHING               │    │
│  ├─────────────────────────────────────────────────────┤    │
│  │ Early-stage startups post opportunities             │    │
│  │ Young developers discover exciting projects         │    │
│  │ Founders find hungry, talented builders             │    │
│  └─────────────────────────────────────────────────────┘    │
│                                                              │
└─────────────────────────────────────────────────────────────┘
```

---

## Pillar 1: Community Hub

**Purpose:** A space for young professionals to connect, share, and support each other

**Features:**
- **Discussion forums** by topic (AI/ML, fintech, first job, interviews)
- **Job sharing** - "My company is hiring, DM me for referral"
- **Wins & losses** - Celebrate offers, commiserate rejections, learn from both
- **Advice threads** - Resume reviews, salary negotiations, career pivots
- **Discord integration** - Real-time chat, voice channels for mock interviews

**Why Discord?**
- Young people already live there
- Real-time engagement
- Voice channels for mock interviews, study groups
- Bot integration with Melting (notifications, updates)

**Community Channels:**
```
#general
#job-hunting-tips
#resume-review
#interview-prep
#wins-and-offers 🎉
#rejections-support
#salary-negotiation
#industry-ai-ml
#industry-fintech
#industry-climate
#startup-life
#mentorship-requests
```

---

## Pillar 2: Events

**Purpose:** Curated events that directly help careers - not generic networking

### Event Types

**Hiring Events**
- Partner with companies for exclusive hiring sessions
- "Ramp is hiring - live Q&A with their engineering team"
- Fast-track applications for attendees

**Industry Hackathons**
- AI/ML hackathons with real prizes
- Fintech builders weekend
- Climate tech sprint
- Partnered with startups who sponsor and recruit from winners

**Workshops**
- "System Design Interview Masterclass"
- "How I Got Into FAANG" panels
- Resume roasts (live feedback)
- Salary negotiation role-play

**Networking (with purpose)**
- Small-group coffee chats with hiring managers
- "Meet founders building in X space"
- Alumni meetups by school/bootcamp

**Integration with Scout Agent:**
```
Scout: "There's a fintech hackathon this weekend sponsored by Mercury.
        They're hiring 3 engineers and winners get fast-tracked.
        Want me to register you?"
```

---

## Pillar 3: Mentorship Hub

**Purpose:** Connect young people with experienced mentors in their target industries

### How It Works

**For Mentees (Young Professionals):**
1. Complete profile (goals, interests, background)
2. Browse mentors by industry, role, company
3. Request mentorship (intro message required)
4. Book sessions (30-min or 60-min)
5. Build ongoing relationships

**For Mentors (Industry Veterans):**
1. Apply to be a mentor (vetted for experience)
2. Set availability and session types offered
3. Choose mentees to work with
4. Track impact and give back

**Session Types:**
- **Career advice** - General guidance, industry insights
- **Resume review** - Detailed feedback on materials
- **Mock interview** - Practice with real interviewer
- **Portfolio review** - For engineers, designers
- **Negotiation prep** - Salary, offer evaluation

**Mentor Profiles Include:**
- Current role and company
- Career path (where they started)
- Industries they know
- What they can help with
- Availability and session types
- Reviews from past mentees

**Example Flow:**
```
User browses mentors → Finds "Sarah, Staff Engineer at Stripe"
User: "I want to break into fintech from a non-finance background"
Sarah's profile: "I transitioned from healthcare tech to fintech.
                  Happy to share how I positioned my experience."
User requests session → Sarah accepts → They meet
```

---

## Pillar 4: Startup ↔ Talent Matching

**Purpose:** Connect early-stage startups with hungry young builders

### The Problem
- **Startups:** Hard to find young talent willing to take risks
- **Young devs:** Hard to discover exciting early-stage opportunities

### The Solution

**For Startups:**
- Post opportunities (roles, projects, equity)
- Describe the mission and tech
- Browse young talent profiles
- Reach out directly

**For Young Talent:**
- Discover startups by industry, stage, tech stack
- See founder backgrounds and mission
- Express interest or apply directly
- Get matched based on skills and interests

**Startup Profiles Include:**
- Company name and mission
- Stage (pre-seed, seed, Series A)
- Funding and runway
- Tech stack
- Team size and culture
- Open roles and equity ranges
- Founder backgrounds

**Why Young Devs Love This:**
- More ownership and learning than big tech
- Equity upside potential
- Direct access to founders
- Build something from scratch

**Why Startups Love This:**
- Access to motivated talent
- Lower salary expectations (equity trade-off)
- Fresh perspectives and energy
- Community vetting

**Integration with Agents:**
```
Scout: "I found 3 early-stage AI startups that match your interests:
        1. Anthropic competitor with ex-Google founders
        2. AI coding tool, just raised $2M seed
        3. AI for healthcare, founded by Stanford PhD

        These aren't on job boards yet - they're in our startup network.
        Want intros?"
```

---

## Community + AI Agents Integration

The community features enhance the AI agents:

| Agent | Community Integration |
|-------|----------------------|
| **Industry Scout** | Surfaces events, hackathons, startup opportunities |
| **Company Expert** | "3 community members work at Ramp - want intros?" |
| **Interview Prep** | Connects with mentors for real mock interviews |

**Examples:**
```
Scout: "The fintech hackathon you attended - Mercury is now hiring.
        Want me to reach out? You have a warm connection from the event."

Expert: "Preparing for your Stripe interview? Sarah (Staff Engineer)
         is a mentor on Melting. She offered to do a mock interview."

Expert: "You just got the offer! The community has a #negotiation channel.
         Want me to post anonymously for advice on the comp package?"
```

---

## Community Growth Strategy

### Phase 1: Seed (MVP)
- Discord server with core channels
- Invite-only for early users
- Manual event curation
- 10-20 founding mentors (personal network)

### Phase 2: Grow
- Open registration with lightweight vetting
- Partner with bootcamps, university clubs
- First sponsored hackathon
- Mentor matching algorithm

### Phase 3: Scale
- In-app community features (not just Discord)
- Self-serve event creation
- Startup partnership program
- Mentor certification and rewards

---

## Revenue Opportunities

| Stream | Model |
|--------|-------|
| **Premium mentorship** | $X/month for unlimited sessions |
| **Startup posting** | Fee for featured startup profiles |
| **Sponsored events** | Companies pay to host hiring events |
| **Job board premium** | Startups pay for promoted listings |
| **Recruiter access** | Recruiters pay for talent pool access |

---

## Future Ideas (Post-MVP)

1. **Auto-Apply Integration**
   - Partner with browser extension for ATS form filling
   - Or build simple integrations for Greenhouse/Lever apply APIs

2. **Network Intelligence**
   - "You have 2nd-degree connections at this company"
   - LinkedIn integration for warm intros
   - Community connections ("3 members work here")

3. **Response Coach**
   - Real-time help drafting responses to recruiter emails
   - Negotiation assistance for offers

4. **Calendar Integration**
   - Auto-schedule mock interviews before real ones
   - Interview prep reminders
   - Mentor session booking

5. **Multi-Company Strategy**
   - "You're talking to 5 companies - here's your pipeline"
   - Prioritization recommendations based on fit + stage

6. **Alumni Network**
   - Track where community members end up
   - Facilitate referrals back to new members
   - "Pay it forward" culture
