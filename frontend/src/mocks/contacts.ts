import type { TrackedContact, PendingDraft } from '@/types';

export const mockTrackedContacts: TrackedContact[] = [
  {
    id: 'contact-1',
    company_id: 'comp-1',
    first_name: 'Sarah',
    last_name: 'Chen',
    email: 'sarah.chen@stripe.com',
    linkedin_url: 'https://linkedin.com/in/sarahchen',
    title: 'Engineering Manager',
    department: 'Infrastructure',
    seniority: 'Manager',
    location: 'San Francisco, CA',
    created_at: '2025-01-05T00:00:00Z',
    updated_at: '2025-01-08T00:00:00Z',
    company: {
      id: 'comp-1',
      name: 'Stripe',
      domain: 'stripe.com',
    },
    tracking: {
      id: 'ct-1',
      status: 'draft_pending',
      warmth: 'cold',
      sequence_id: 'seq-1',
      sequence_step: 1,
      is_enrolled: true,
    },
    sequence_progress: {
      current_step: 1,
      total_steps: 3,
      sequence_name: 'Initial Outreach',
      last_action: 'Draft generated',
    },
  },
  {
    id: 'contact-2',
    company_id: 'comp-1',
    first_name: 'Mike',
    last_name: 'Rodriguez',
    email: 'mike.r@stripe.com',
    linkedin_url: 'https://linkedin.com/in/mikerodriguez',
    title: 'Technical Recruiter',
    department: 'People',
    seniority: 'Senior',
    location: 'San Francisco, CA',
    created_at: '2025-01-03T00:00:00Z',
    updated_at: '2025-01-06T00:00:00Z',
    company: {
      id: 'comp-1',
      name: 'Stripe',
      domain: 'stripe.com',
    },
    tracking: {
      id: 'ct-2',
      status: 'awaiting_response',
      warmth: 'warm',
      sequence_id: 'seq-1',
      sequence_step: 1,
      is_enrolled: true,
    },
    sequence_progress: {
      current_step: 1,
      total_steps: 3,
      sequence_name: 'Initial Outreach',
      last_action: 'Sent Jan 3',
      next_action_date: '2025-01-06T00:00:00Z',
    },
  },
  {
    id: 'contact-3',
    company_id: 'comp-1',
    first_name: 'Jennifer',
    last_name: 'Wu',
    email: 'jennifer.wu@stripe.com',
    linkedin_url: 'https://linkedin.com/in/jenniferwu',
    title: 'VP Engineering',
    department: 'Engineering',
    seniority: 'VP',
    location: 'San Francisco, CA',
    created_at: '2025-01-01T00:00:00Z',
    updated_at: '2025-01-08T00:00:00Z',
    company: {
      id: 'comp-1',
      name: 'Stripe',
      domain: 'stripe.com',
    },
    tracking: {
      id: 'ct-3',
      status: 'responded',
      warmth: 'hot',
      sequence_id: 'seq-1',
      sequence_step: 1,
      is_enrolled: false,
    },
    sequence_progress: {
      current_step: 1,
      total_steps: 3,
      sequence_name: 'Initial Outreach',
      last_action: 'Replied!',
    },
  },
  {
    id: 'contact-4',
    company_id: 'comp-1',
    first_name: 'David',
    last_name: 'Kim',
    email: 'david.kim@stripe.com',
    linkedin_url: 'https://linkedin.com/in/davidkim',
    title: 'Staff Engineer',
    department: 'Platform',
    seniority: 'Staff',
    location: 'San Francisco, CA',
    created_at: '2025-01-02T00:00:00Z',
    updated_at: '2025-01-02T00:00:00Z',
    company: {
      id: 'comp-1',
      name: 'Stripe',
      domain: 'stripe.com',
    },
    tracking: {
      id: 'ct-4',
      status: 'identified',
      warmth: 'cold',
      is_enrolled: false,
    },
  },
  {
    id: 'contact-5',
    company_id: 'comp-1',
    first_name: 'Lisa',
    last_name: 'Park',
    email: 'lisa.park@stripe.com',
    linkedin_url: 'https://linkedin.com/in/lisapark',
    title: 'Senior Recruiter',
    department: 'People',
    seniority: 'Senior',
    location: 'New York, NY',
    created_at: '2025-01-02T00:00:00Z',
    updated_at: '2025-01-02T00:00:00Z',
    company: {
      id: 'comp-1',
      name: 'Stripe',
      domain: 'stripe.com',
    },
    tracking: {
      id: 'ct-5',
      status: 'identified',
      warmth: 'cold',
      is_enrolled: false,
    },
  },
  // Notion contacts
  {
    id: 'contact-6',
    company_id: 'comp-2',
    first_name: 'Alex',
    last_name: 'Johnson',
    email: 'alex@notion.so',
    linkedin_url: 'https://linkedin.com/in/alexjohnson',
    title: 'Engineering Lead',
    department: 'Collaboration',
    seniority: 'Lead',
    location: 'San Francisco, CA',
    created_at: '2025-01-04T00:00:00Z',
    updated_at: '2025-01-09T00:00:00Z',
    company: {
      id: 'comp-2',
      name: 'Notion',
      domain: 'notion.so',
    },
    tracking: {
      id: 'ct-6',
      status: 'awaiting_response',
      warmth: 'warm',
      sequence_id: 'seq-1',
      sequence_step: 2,
      is_enrolled: true,
    },
    sequence_progress: {
      current_step: 2,
      total_steps: 3,
      sequence_name: 'Initial Outreach',
      last_action: 'Sent follow-up Jan 7',
    },
  },
];

export const mockPendingDrafts: PendingDraft[] = [
  {
    id: 'draft-1',
    contact_id: 'contact-1',
    contact: {
      first_name: 'Sarah',
      last_name: 'Chen',
      email: 'sarah.chen@stripe.com',
      title: 'Engineering Manager',
      company_name: 'Stripe',
    },
    sequence: {
      name: 'Initial Outreach',
      step: 1,
      total_steps: 3,
    },
    subject: 'Quick question about Sr Backend at Stripe',
    body: `Hi Sarah,

I noticed Stripe is hiring for a Senior Backend Engineer on the Infrastructure team. Given your role leading that team, I'd love to learn more about the challenges you're tackling.

I've spent the last 6 years building distributed systems at scale - most recently at Datadog where I led the metrics pipeline team.

Would you have 15 minutes for a quick chat?

Best,
Sarah`,
    created_at: '2025-01-08T00:00:00Z',
  },
];

// Message history for outreach tab
export interface MessageHistoryItem {
  id: string;
  contact_id: string;
  contact_name: string;
  direction: 'inbound' | 'outbound';
  subject: string;
  preview: string;
  date: string;
  sequence_step?: number;
}

export const mockMessageHistory: MessageHistoryItem[] = [
  {
    id: 'msg-1',
    contact_id: 'contact-3',
    contact_name: 'Jennifer Wu',
    direction: 'inbound',
    subject: 'Re: Quick question about VP Engineering at Stripe',
    preview: 'Thanks for reaching out! I\'d be happy to chat...',
    date: '2025-01-08T10:30:00Z',
  },
  {
    id: 'msg-2',
    contact_id: 'contact-2',
    contact_name: 'Mike Rodriguez',
    direction: 'outbound',
    subject: 'Quick question about Sr Backend at Stripe',
    preview: 'Hi Mike, I noticed Stripe is hiring for...',
    date: '2025-01-06T09:00:00Z',
    sequence_step: 1,
  },
  {
    id: 'msg-3',
    contact_id: 'contact-3',
    contact_name: 'Jennifer Wu',
    direction: 'outbound',
    subject: 'Quick question about VP Engineering at Stripe',
    preview: 'Hi Jennifer, I saw your recent talk at...',
    date: '2025-01-05T14:00:00Z',
    sequence_step: 1,
  },
  {
    id: 'msg-4',
    contact_id: 'contact-1',
    contact_name: 'Sarah Chen',
    direction: 'outbound',
    subject: 'Quick question about Sr Backend at Stripe',
    preview: 'Hi Sarah, I noticed Stripe is hiring for...',
    date: '2025-01-03T11:00:00Z',
    sequence_step: 1,
  },
];

// Research data - matches backend CompanyResearchReport schema from research_service.py
export interface KeyFacts {
  founded?: string;
  headquarters?: string;
  team_size?: string;
  funding_total?: string;
  funding_stage?: string;
  key_customers: string[];
  industry?: string;
}

export interface CompanyResearch {
  company_id: string;
  generated_at: string;
  executive_summary: string;
  key_facts: KeyFacts;
  leadership: string; // Markdown
  products_technology: string; // Markdown
  funding_investors: string; // Markdown
  customers_use_cases: string; // Markdown
  market_competition: string; // Markdown
  culture: string; // Markdown
  strategic_outlook: string; // Markdown
  sources: string[];
}

export const mockResearch: Record<string, CompanyResearch> = {
  'comp-1': {
    company_id: 'comp-1',
    generated_at: '2025-01-05T00:00:00Z',
    executive_summary:
      'Stripe is a $95B fintech company founded in 2010 by Patrick and John Collison. They power payments for millions of businesses worldwide. The company has expanded beyond payments into financial infrastructure including billing, treasury, and corporate cards.',
    key_facts: {
      founded: '2010',
      headquarters: 'San Francisco, CA',
      team_size: '8,000+',
      funding_total: '$8.7B',
      funding_stage: 'Series I',
      key_customers: ['Amazon', 'Google', 'Shopify', 'Instacart', 'Lyft'],
      industry: 'Fintech / Payments',
    },
    leadership: `**Patrick Collison** - CEO & Co-founder
- Founded Stripe at age 19 with his brother John
- Previously sold his first company Auctomatic to Live Current Media in 2008
- Known for his intellectual curiosity and long-term thinking

**John Collison** - President & Co-founder
- Youngest self-made billionaire in 2016
- Handles day-to-day operations and partnerships
- Active in Ireland's tech ecosystem

**David Singleton** - CTO
- Joined from Google where he led Android Wear
- Oversees engineering, infrastructure, and security
- Previously at Cambridge University spin-out`,
    products_technology: `### Core Products
- **Stripe Payments** - The flagship payment processing API
- **Stripe Connect** - Multi-party payment platform for marketplaces
- **Stripe Billing** - Subscription and invoicing management
- **Stripe Atlas** - Business incorporation service
- **Stripe Treasury** - Banking-as-a-service APIs
- **Stripe Tax** - Automated tax calculation and filing

### Tech Stack
- **Languages**: Ruby, Go, Scala, Java
- **Frontend**: React, TypeScript
- **Infrastructure**: AWS, bare metal data centers
- **Databases**: Custom distributed database (Sorbet)

### Engineering Culture
- Heavy investment in developer tools and internal infrastructure
- Famous for their rigorous technical interviews
- Strong emphasis on API design and documentation`,
    funding_investors: `### Funding History
| Round | Date | Amount | Valuation |
|-------|------|--------|-----------|
| Series I | Mar 2023 | $6.5B | $50B |
| Series H | Mar 2021 | $600M | $95B |
| Series G | Sep 2019 | $250M | $35B |
| Series F | Sep 2018 | $245M | $20B |

### Key Investors
- **Andreessen Horowitz** - Multiple rounds
- **Sequoia Capital** - Early investor
- **General Catalyst** - Growth investor
- **Thrive Capital** - Late stage
- **Tiger Global** - Growth rounds`,
    customers_use_cases: `### Enterprise Customers
- **Amazon** - Uses Stripe for third-party seller payouts
- **Google** - Powers Google Pay transactions
- **Shopify** - Default payment processor for millions of stores
- **Instacart** - Handles marketplace payments

### Use Cases
1. **E-commerce**: End-to-end payment processing
2. **Marketplaces**: Multi-party payment splitting with Connect
3. **SaaS**: Subscription billing and revenue recognition
4. **Platforms**: Embedded finance via Treasury APIs

### Metrics
- Processes **hundreds of billions** in annual payment volume
- Powers payments for **millions of businesses** globally
- Available in **46+ countries**`,
    market_competition: `### Key Competitors
- **Adyen** - Enterprise-focused, especially strong in Europe
- **PayPal/Braintree** - Consumer brand recognition, owns Venmo
- **Square (Block)** - Strong in SMB and in-person payments
- **Checkout.com** - Growing fast in enterprise segment

### Competitive Advantages
- **Developer Experience**: Industry-leading API design and docs
- **Product Breadth**: Full financial infrastructure stack
- **Global Coverage**: Single API for international payments
- **Innovation Speed**: Rapid new product launches

### Market Position
Stripe is the preferred choice for:
- High-growth startups (developer-first approach)
- Tech companies (API-first integration)
- Platforms/marketplaces (Connect product)`,
    culture: `### Values
- **Users first** - Obsessive focus on developer experience
- **Move fast** - Ship early, iterate quickly
- **Think long-term** - Willing to invest in 10+ year bets
- **Meritocracy** - Ideas win regardless of seniority

### Work Environment
- **Remote-friendly** with hubs in SF, Dublin, Singapore, Seattle
- Strong **writing culture** - memos over meetings
- **High bar** for hiring - known for rigorous interviews
- **Generous equity** - significant upside for employees

### Employee Perspectives
- "Best engineering culture I've experienced" - common sentiment
- High autonomy with clear ownership
- Collaborative and low-politics environment`,
    strategic_outlook: `### Growth Strategy
1. **Geographic Expansion** - Continuing to add countries
2. **Product Expansion** - Financial services beyond payments
3. **Enterprise Push** - Moving upmarket with larger deals
4. **Embedded Finance** - Treasury and issuing products

### Recent Moves
- Acquired **Bridge** for $1.1B (stablecoin infrastructure)
- Launched **Stripe Tax** in 10 new countries
- Expanded **Revenue Recognition** capabilities

### Challenges
- Increasing competition from well-funded rivals
- Regulatory complexity in financial services
- Maintaining culture at 8,000+ employees

### Opportunities
- Massive TAM in global payments (~$2T)
- Embedded finance still early innings
- Strong position in AI/crypto payments innovation`,
    sources: [
      'https://stripe.com/about',
      'https://techcrunch.com/2023/03/stripe-series-i',
      'https://www.bloomberg.com/profile/company/0952220D:US',
      'https://craft.co/stripe',
      'https://www.crunchbase.com/organization/stripe',
    ],
  },
  'comp-2': {
    company_id: 'comp-2',
    generated_at: '2025-01-07T00:00:00Z',
    executive_summary:
      "Notion is a $10B productivity company that has revolutionized how teams collaborate on documents, wikis, and projects. Founded in 2013, they've grown to 800 employees and serve millions of users worldwide.",
    key_facts: {
      founded: '2013',
      headquarters: 'San Francisco, CA',
      team_size: '800+',
      funding_total: '$343M',
      funding_stage: 'Series D',
      key_customers: ['Figma', 'Pixar', 'Nike', 'Spotify', 'Toyota'],
      industry: 'Productivity / SaaS',
    },
    leadership: `**Ivan Zhao** - CEO & Co-founder
- Born in China, studied cognitive science at UBC
- Previously worked at Inkling designing digital textbooks
- Known for his design sensibility and product vision

**Simon Last** - Co-founder
- Met Ivan at Inkling
- Focuses on engineering and infrastructure
- Key architect of Notion's data model`,
    products_technology: `### Core Product
- **Notion Workspace** - All-in-one workspace for notes, docs, wikis, databases
- **Notion AI** - AI assistant integrated throughout the product
- **Notion Projects** - Project management with timelines and roadmaps
- **Notion Sites** - Public website publishing from Notion pages

### Tech Stack
- **Frontend**: React, TypeScript
- **Backend**: Node.js, Kotlin
- **Database**: PostgreSQL, Redis
- **Infrastructure**: AWS

### Key Differentiators
- Block-based editor with unmatched flexibility
- Powerful relational databases
- Strong API and integrations ecosystem
- Beautiful, minimal design aesthetic`,
    funding_investors: `### Funding History
| Round | Date | Amount | Valuation |
|-------|------|--------|-----------|
| Series D | Jan 2025 | $150M | $10B |
| Series C | Oct 2021 | $275M | $10B |
| Series B | Apr 2020 | $50M | $2B |

### Key Investors
- **Sequoia Capital** - Lead investor
- **Index Ventures** - Growth rounds
- **Coatue Management** - Late stage`,
    customers_use_cases: `### Notable Customers
- **Figma** - Company wiki and documentation
- **Pixar** - Creative project management
- **Nike** - Brand guidelines and collaboration
- **Spotify** - Engineering documentation

### Use Cases
1. **Documentation** - Company wikis, knowledge bases
2. **Project Management** - Roadmaps, sprints, tasks
3. **Note-taking** - Personal and team notes
4. **Databases** - CRMs, inventory, any structured data`,
    market_competition: `### Key Competitors
- **Confluence** - Atlassian's wiki product
- **Coda** - Doc-based app builder
- **Monday.com** - Project management
- **Airtable** - Spreadsheet-database hybrid

### Competitive Advantages
- **All-in-one** - Replaces multiple tools
- **Design** - Beautiful, intuitive UI
- **Flexibility** - Blocks work for any use case
- **Community** - Strong template ecosystem`,
    culture: `### Values
- **Craft** - Obsessive attention to detail
- **Design** - Beauty matters in everything
- **Empowerment** - Tools that make users powerful
- **Long-term** - Patient, sustainable growth

### Work Environment
- Design-driven engineering culture
- Small teams with high autonomy
- Strong focus on craft and quality
- SF-based with remote flexibility`,
    strategic_outlook: `### Growth Strategy
1. **Enterprise** - Expanding into larger organizations
2. **AI** - Deep integration of AI throughout product
3. **Platform** - Growing API and integrations
4. **Global** - International expansion

### Opportunities
- Large TAM in productivity software
- AI integration adds significant value
- Strong word-of-mouth growth engine`,
    sources: [
      'https://notion.so/about',
      'https://techcrunch.com/notion-funding',
      'https://www.crunchbase.com/organization/notion-so',
    ],
  },
};
