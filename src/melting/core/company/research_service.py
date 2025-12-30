"""
Company Research Service using Claude Web Search.

Generates comprehensive company research reports on-demand
using Claude's native web search capabilities.
"""
import json
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field

from melting.core.auth.user_context import get_current_user_id
from melting.core.exceptions import SystemOperationException
from melting.core.infrastructure.logging import app_logger
from melting.core.llm.llm_manager import LLMManager, LLMMessage
from melting.core.llm.providers.anthropic_provider import AnthropicProvider

# =============================================================================
# Pydantic Models for Structured Report
# =============================================================================


class KeyFacts(BaseModel):
    """Structured key facts about a company."""

    founded: Optional[str] = None
    headquarters: Optional[str] = None
    team_size: Optional[str] = None
    funding_total: Optional[str] = None
    funding_stage: Optional[str] = None
    key_customers: List[str] = Field(default_factory=list)
    industry: Optional[str] = None


class CompanyResearchReport(BaseModel):
    """Structured company research report."""

    executive_summary: str = ""
    key_facts: KeyFacts = Field(default_factory=KeyFacts)
    leadership: str = ""
    products_technology: str = ""
    funding_investors: str = ""
    customers_use_cases: str = ""
    market_competition: str = ""
    culture: str = ""
    strategic_outlook: str = ""
    sources: List[str] = Field(default_factory=list)


# =============================================================================
# Research Service
# =============================================================================


class CompanyResearchService:
    """
    Service for generating company research reports using Claude web search.
    """

    def __init__(self):
        # Create an LLMManager with Anthropic provider for web search
        self._anthropic_provider = AnthropicProvider(
            enable_web_search=True,
            max_web_searches=10,
        )
        self._llm_manager = LLMManager(provider=self._anthropic_provider)

    async def generate(
        self,
        company_name: str,
        company_domain: Optional[str],
        company_website: Optional[str],
    ) -> Dict[str, Any]:
        """
        Generate a research report for a company using Claude web search.

        Args:
            company_name: Company name
            company_domain: Company domain (e.g., 'stripe.com')
            company_website: Company website URL

        Returns:
            Structured report dict matching CompanyResearchReport schema
        """
        user_id = get_current_user_id()

        # Build context about the company
        company_info = f"Company: {company_name}"
        if company_domain:
            company_info += f"\nDomain: {company_domain}"
        if company_website:
            company_info += f"\nWebsite: {company_website}"

        system_prompt = """You are a company research analyst. Your task is to research a company thoroughly using web search and produce a comprehensive research report.

Use web search extensively to find:
- Company background and founding story
- Leadership team and founder bios
- Products, technology, and differentiators
- Funding history and investors
- Notable customers and use cases
- Competitors and market positioning
- Company culture and values
- Recent news and strategic direction

Be thorough but concise. Include specific facts, numbers, and examples where available.
Cite your sources by including the URLs you found information from in the sources array."""

        user_prompt = f"""{company_info}

Research this company thoroughly and provide a comprehensive report. Return your response as a JSON object with exactly this structure:

{{
  "executive_summary": "2-3 sentences summarizing the company",
  "key_facts": {{
    "founded": "year or null",
    "headquarters": "location or null",
    "team_size": "range like '50-100' or null",
    "funding_total": "amount like '$50M' or null",
    "funding_stage": "stage like 'Series B' or null",
    "key_customers": ["customer1", "customer2"],
    "industry": "industry or null"
  }},
  "leadership": "Markdown content about founders and key executives with their backgrounds",
  "products_technology": "Markdown content about what they build, tech stack, key differentiators",
  "funding_investors": "Markdown content about funding rounds, amounts, investors",
  "customers_use_cases": "Markdown content about notable customers, case studies, metrics",
  "market_competition": "Markdown content about key competitors, market positioning",
  "culture": "Markdown content about values, work environment, employee perspectives",
  "strategic_outlook": "Markdown content about growth strategy, challenges, opportunities",
  "sources": ["url1", "url2", "..."]
}}

Important:
- Use markdown formatting (headers, bullet points, bold) within each section
- Include specific facts, numbers, and quotes where available
- List all URLs you used as sources in the sources array
- Return ONLY the JSON object, no other text"""

        app_logger.info(f"Generating research report for: {company_name}")

        response = await self._llm_manager.chat(
            user_id=user_id,
            messages=[
                LLMMessage(role="system", content=system_prompt),
                LLMMessage(role="user", content=user_prompt),
            ],
            model="claude-sonnet-4-20250514",  # Sonnet is 5x cheaper than Opus
            context_label="COMPANY_RESEARCH",
            temperature=0.3,
            estimated_tokens=100000,  # Web search returns lots of tokens
        )

        # Parse JSON response
        try:
            content = response.message.content

            # Extract JSON from response (handle markdown code blocks)
            if "```json" in content:
                content = content.split("```json")[1].split("```")[0]
            elif "```" in content:
                parts = content.split("```")
                if len(parts) >= 2:
                    content = parts[1]

            report = json.loads(content.strip())

            # Validate structure with Pydantic
            validated = CompanyResearchReport.model_validate(report)
            return validated.model_dump()

        except json.JSONDecodeError as e:
            app_logger.error(f"Failed to parse research report JSON: {e}")
            app_logger.debug(f"Raw content: {response.message.content[:500]}")
            raise SystemOperationException("Failed to parse research report", e)
        except Exception as e:
            app_logger.error(f"Failed to generate research report: {e}")
            raise SystemOperationException("Failed to generate research report", e)


# Singleton instance
company_research_service = CompanyResearchService()
