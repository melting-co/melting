"""
OpenAI API Client

Handles LLM-based operations including domain inference and job board discovery.
"""
import os
from typing import Optional, Dict
from openai import AsyncOpenAI

from melting.core.common.logging import app_logger
from melting.core.exceptions import SystemOperationException


class OpenAIClient:
    """Client for OpenAI API operations"""

    def __init__(self):
        self.api_key = os.getenv("OPENAI_API_KEY")
        self.client = AsyncOpenAI(api_key=self.api_key)

    async def infer_domain(self, company_name: str) -> Optional[str]:
        """
        Infer company domain using GPT-4o with web search.

        Uses gpt-4o-search-preview model to search the web and find the
        company's official domain.

        Args:
            company_name: Company name

        Returns:
            Inferred domain (e.g., "stripe.com") or None if inference fails validation

        Raises:
            SystemOperationException: If API call fails
        """
        try:
            response = await self.client.chat.completions.create(
                model="gpt-4o-search-preview",
                web_search_options={},
                messages=[
                    {
                        "role": "system",
                        "content": (
                            "You are a domain name expert. Given a company name, "
                            "search the web to find the company's official website domain. "
                            "Respond with ONLY the domain name (e.g., 'stripe.com' for 'Stripe'). "
                            "Do not include http://, https://, www., or any explanations. "
                            "Just the domain."
                        )
                    },
                    {
                        "role": "user",
                        "content": f"Company name: {company_name}"
                    }
                ],
                max_tokens=20   # Domain names are short
            )

            domain = response.choices[0].message.content.strip().lower()

            # Basic validation - should look like a domain
            if "." in domain and len(domain) < 100 and " " not in domain:
                app_logger.info(f"OpenAI inferred domain for {company_name}: {domain}")
                return domain
            else:
                app_logger.warning(f"OpenAI returned invalid domain: {domain}")
                return None

        except Exception as e:
            raise SystemOperationException("OpenAI domain inference failed", e)

    async def discover_job_boards(self, company_name: str, company_website: Optional[str] = None) -> Dict[str, Optional[str]]:
        """
        Discover job board URLs for a company using GPT-4o with web search.

        Uses gpt-4o-search-preview to find Greenhouse, Lever, Ashby, and careers page URLs.

        Args:
            company_name: Company name (e.g., "Stripe", "Circle")
            company_website: Optional company website to help with search

        Returns:
            Dict with discovered URLs:
            {
                'greenhouse_url': 'https://job-boards.greenhouse.io/company' or None,
                'lever_url': 'https://jobs.lever.co/company' or None,
                'ashby_url': 'https://jobs.ashbyhq.com/company' or None,
                'careers_page_url': 'https://company.com/careers' or None
            }

        Raises:
            SystemOperationException: If API call fails
        """
        try:
            # Build context for better search
            context = f"Company: {company_name}"
            if company_website:
                context += f"\nWebsite: {company_website}"

            response = await self.client.chat.completions.create(
                model="gpt-4o-search-preview",
                web_search_options={},
                messages=[
                    {
                        "role": "system",
                        "content": (
                            "You are a job board URL finder. Search the web to find where a company posts their jobs.\n\n"
                            "PRIORITY: Look for third-party job board platforms FIRST (Greenhouse, Lever, Ashby). "
                            "These are preferred because they provide structured job data.\n\n"
                            "Job board patterns:\n"
                            "- Greenhouse: https://job-boards.greenhouse.io/COMPANY or https://boards.greenhouse.io/COMPANY\n"
                            "- Lever: https://jobs.lever.co/COMPANY\n"
                            "- Ashby: https://jobs.ashbyhq.com/COMPANY\n"
                            "- Careers page: https://COMPANY.com/careers (only if no third-party board found)\n\n"
                            "Return ONLY the URLs in this exact format (one per line):\n"
                            "greenhouse: <url or none>\n"
                            "lever: <url or none>\n"
                            "ashby: <url or none>\n"
                            "careers: <url or none>\n\n"
                            "Example 1 (has Greenhouse):\n"
                            "greenhouse: https://job-boards.greenhouse.io/gensyn\n"
                            "lever: none\n"
                            "ashby: none\n"
                            "careers: none\n\n"
                            "Example 2 (no third-party board):\n"
                            "greenhouse: none\n"
                            "lever: none\n"
                            "ashby: none\n"
                            "careers: https://company.com/careers"
                        )
                    },
                    {
                        "role": "user",
                        "content": context
                    }
                ],
                max_tokens=200
            )

            content = response.choices[0].message.content.strip()

            # Parse response
            result = {
                'greenhouse_url': None,
                'lever_url': None,
                'ashby_url': None,
                'careers_page_url': None
            }

            for line in content.split('\n'):
                line = line.strip().lower()
                if line.startswith('greenhouse:'):
                    url = line.split(':', 1)[1].strip()
                    if url != 'none' and 'greenhouse.io' in url:
                        result['greenhouse_url'] = url
                elif line.startswith('lever:'):
                    url = line.split(':', 1)[1].strip()
                    if url != 'none' and 'lever.co' in url:
                        result['lever_url'] = url
                elif line.startswith('ashby:'):
                    url = line.split(':', 1)[1].strip()
                    if url != 'none' and 'ashbyhq.com' in url:
                        result['ashby_url'] = url
                elif line.startswith('careers:'):
                    url = line.split(':', 1)[1].strip()
                    if url != 'none' and url.startswith('http'):
                        result['careers_page_url'] = url

            app_logger.info(f"OpenAI discovered job boards for {company_name}: {result}")
            return result

        except Exception as e:
            raise SystemOperationException("OpenAI job board discovery failed", e)


# Singleton instance
openai_client = OpenAIClient()
