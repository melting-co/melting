CULTURE_ANALYSIS_PROMPT = """You are analyzing a company's culture based on their public web pages.

Company: {company_name}
Pages scraped:
---
{page_contents}
---

Generate a structured culture review in JSON format:
{{
  "vibe_tags": ["3-6 short tags like remote-friendly, fast-paced, diverse, startup-energy, work-life-balance, mission-driven"],
  "summary": "2-3 paragraphs describing the company culture, work environment, and what it's like to work there",
  "pros": ["3-5 positive aspects of working here"],
  "cons": ["2-4 potential concerns or trade-offs"],
  "confidence_score": 0.0-1.0
}}

Rules:
- Base analysis ONLY on the provided page content
- If limited information is available, lower the confidence_score
- Be balanced and honest in pros/cons
- Use specific details from the pages, not generic statements
- Return ONLY valid JSON, no markdown code blocks"""
