# Company Research Report: {company_name}

Generate a comprehensive research report on **{company_name}** ({domain}).

## Instructions

Use web search to gather current information about this company. Structure your findings in the following JSON format:

```json
{
  "executive_summary": "2-3 paragraph overview of the company, what they do, and their current state",

  "key_facts": {
    "founded": "Year founded",
    "headquarters": "Location",
    "employees": "Approximate employee count",
    "funding_total": "Total funding raised (if applicable)",
    "revenue": "Revenue or ARR if public/known"
  },

  "leadership": "Key executives and founders with brief backgrounds",

  "products_technology": "Main products/services, tech stack, and technical differentiators",

  "funding_investors": "Funding history, key investors, and recent rounds",

  "customers_use_cases": "Notable customers, use cases, and target market",

  "market_competition": "Competitive landscape, main competitors, and market position",

  "culture": "Company culture, values, notable perks, and work environment",

  "strategic_outlook": "Recent news, strategic direction, and growth trajectory",

  "sources": [
    "List of URLs used for research"
  ]
}
```

## Important

- Use current, verifiable information from web search
- Include specific details, numbers, and dates where available
- If information is uncertain or unavailable, note that rather than guessing
- Focus on information relevant to someone considering working at or with this company

{existing_context}

After generating the report, use the `save_company_report` tool with company_id="{company_id}" to save it.
