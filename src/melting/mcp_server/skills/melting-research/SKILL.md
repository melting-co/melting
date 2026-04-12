---
name: melting-research
description: Generates a comprehensive research report on a company using Melting MCP tools and web search. Activates when the user wants to research a company, learn about a company, get a company report, or prepare for an interview at a company. Searches the web for current information and saves a structured report covering leadership, products, funding, culture, and strategic outlook.
---

# Company Research

Generate a comprehensive research report on a target company. Search the web for current information, structure findings, and save the report.

## Phase 1: Identify the Company

1. If the user provided a company name: call `search_companies(query="<name>")`
   - One clear match: use it
   - Multiple results: pick the best match
   - No results: call `search_companies(query="<name>", include_apollo=True)`
   - Still no results: ask the user for the domain, then call `create_company(domain=...)`

2. If the user provided a company ID directly: use it

## Phase 2: Check for Existing Report

1. Call `get_company_report(company_id)` to check for an existing report
2. **If a report exists**: Show the report to the user. Ask if they want to use it or regenerate.
   - If they want to keep it: done
   - If they want to regenerate: continue to Phase 3
3. **If no report exists**: Continue to Phase 3

## Phase 3: Generate Report

1. Call `get_company_report_prompt(company_id)` to get the research prompt template
2. Execute the research — use web search to gather current information about the company
3. Structure findings in JSON format:

```json
{
  "executive_summary": "2-3 paragraph overview",
  "key_facts": {
    "founded": "Year",
    "headquarters": "Location",
    "employees": "Approximate count",
    "funding_total": "Total funding",
    "revenue": "Revenue or ARR if known"
  },
  "leadership": "Key executives and founders with backgrounds",
  "products_technology": "Products, tech stack, technical differentiators",
  "funding_investors": "Funding history, key investors, recent rounds",
  "customers_use_cases": "Notable customers and target market",
  "market_competition": "Competitive landscape and market position",
  "culture": "Company culture, values, perks, work environment",
  "strategic_outlook": "Recent news, strategic direction, growth trajectory",
  "sources": ["URLs used for research"]
}
```

4. Call `save_company_report(company_id, report)` to save

## Phase 4: Extract & Save Signals

While researching, you likely found funding rounds, leadership hires, or major news. Save these as signals so other skills (outreach, discover) can use them.

For each actionable finding from the research:

| What You Found | Signal Category | Signal Type | Data Fields |
|----------------|-----------------|-------------|-------------|
| Funding round | `funding` | `funding_round` | `{"amount": "$50M", "round": "Series B", "investors": ["a16z"]}` |
| Major hire (VP+) | `hiring` | `leadership_hire` | `{"person": "Jane Doe", "role": "VP Engineering"}` |
| Product launch | `news` | `product_launch` | `{"product": "Name", "details": "..."}` |
| Expansion/new office | `news` | `expansion` | `{"location": "NYC", "details": "..."}` |
| Partnership/acquisition | `news` | `partnership` | `{"partner": "Company", "details": "..."}` |

For each signal, call `create_signal(company_id, company_name, category, signal_type, source, source_url, title, signal_date, data)`.

**Only save signals with a specific date and source URL.** Skip vague or undated findings. Duplicates are auto-deduplicated by `source_url`.

Print: `Signals — Saved N signals (funding, hiring, news)`

## Phase 5: Auto-Discover Contacts

After saving the report, check if the company has contacts:

1. Call `get_company_contacts(company_id)`
2. **If count is 0**: Call `get_user_profile` to get target roles, then call `discover_contacts(company_id, title_keywords=[...])` using keywords derived from the user's target roles
   - Print: `Contacts — Discovered N contacts`
3. **If contacts already exist**: Print: `Contacts — N contacts already on file`

This saves the user from having to run a separate discovery step after research.

## Phase 6: Generate Email Hooks

Based on the research report and any signals found, generate 3 ready-to-use outreach angles. These are saved in the report for `melting-outreach` to use later.

Structure as a `email_hooks` field appended to the report JSON:

```json
{
  "email_hooks": [
    {
      "type": "signal",
      "hook": "Congrats on the Series B — scaling engineering teams at this stage is exciting, and I've done exactly that at [previous company].",
      "best_for": "Engineering leaders, VPs"
    },
    {
      "type": "product",
      "hook": "The approach to [specific product detail] is really smart. I built something similar at [company] and would love to compare notes.",
      "best_for": "Technical contacts, product leads"
    },
    {
      "type": "culture",
      "hook": "Your focus on [specific value/practice] resonates — I thrive in that kind of environment and bring [relevant skill].",
      "best_for": "Recruiters, hiring managers"
    }
  ]
}
```

**Rules for good hooks:**
- Reference something **specific** from the research — never generic ("I admire your company")
- Tie it back to the user's experience (call `get_user_profile` if not already loaded)
- Each hook should target a different contact type (exec, technical, recruiter)
- Keep each hook to 1-2 sentences max

Call `save_company_report(company_id, report)` again with the `email_hooks` field added.

Print the hooks:
```
Email hooks generated:
  1. [Signal] "Congrats on the Series B..." → best for engineering leaders
  2. [Product] "The approach to..." → best for technical contacts
  3. [Culture] "Your focus on..." → best for recruiters
```

## Phase 7: Present Report

Print the report in a readable format:

### Company Name — Research Report

**Executive Summary:** [summary]

**Key Facts:** Founded [year] | HQ: [location] | ~[N] employees | [funding]

**Leadership:** [key people]

**Products & Technology:** [products and tech]

**Funding & Investors:** [funding history]

**Customers & Market:** [customers and use cases]

**Competition:** [competitive landscape]

**Culture:** [culture and values]

**Outlook:** [strategic direction]

**Signals:** [N signals saved — list types]

**Contacts:** [N discovered or already on file]

**Email Hooks:**
1. [Signal] "..." → best for [audience]
2. [Product] "..." → best for [audience]
3. [Culture] "..." → best for [audience]

## Execution Guidelines

- **Use current information**: Search the web for up-to-date data. Don't rely on stale knowledge.
- **Be specific**: Include specific numbers, dates, and names where available.
- **Note uncertainty**: If information is uncertain or unavailable, say so rather than guessing.
- **Focus on relevance**: Prioritize information useful for someone considering working at this company.
- **Check existing first**: Always check `get_company_report` before generating — don't regenerate unnecessarily.
- **Save the report**: Always save via `save_company_report` so it's available for other workflows.
- **Save signals**: Extract actionable signals (funding, hires, news) during research and save them — other skills depend on these.
- **Auto-discover contacts**: Always check and trigger contact discovery if the company has none — saves the user a step.
- **Generate hooks**: Every report should end with 3 email hooks ready for outreach. Specific beats generic.
