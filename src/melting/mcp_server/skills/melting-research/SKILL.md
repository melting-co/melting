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

## Phase 4: Present Report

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

## Execution Guidelines

- **Use current information**: Search the web for up-to-date data. Don't rely on stale knowledge.
- **Be specific**: Include specific numbers, dates, and names where available.
- **Note uncertainty**: If information is uncertain or unavailable, say so rather than guessing.
- **Focus on relevance**: Prioritize information useful for someone considering working at this company.
- **Check existing first**: Always check `get_company_report` before generating — don't regenerate unnecessarily.
- **Save the report**: Always save via `save_company_report` so it's available for other workflows.
