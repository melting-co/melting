"""
OpenAI API Client

Handles LLM-based operations including domain inference and job board discovery.
"""
import asyncio
import json
import os
from typing import Dict, List, Optional

from openai import AsyncOpenAI

from melting.core.auth.user_context import get_current_user_id
from melting.core.exceptions import SystemOperationException
from melting.core.infrastructure.logging import app_logger
from melting.core.usage_tracking.llm_usage_tracker import llm_usage_tracker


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

            # Track LLM usage (fire-and-forget)
            user_id = get_current_user_id()
            if user_id and response.usage:
                asyncio.create_task(
                    llm_usage_tracker.track_usage(
                        operation_type='infer_domain',
                        units_used=response.usage.total_tokens,
                        user_id=user_id,
                        resource_type='company',
                        metadata={
                            'model': 'gpt-4o-search-preview',
                            'prompt_tokens': response.usage.prompt_tokens,
                            'completion_tokens': response.usage.completion_tokens,
                            'company_name': company_name
                        }
                    )
                )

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

            # Track LLM usage (fire-and-forget)
            user_id = get_current_user_id()
            if user_id and response.usage:
                asyncio.create_task(
                    llm_usage_tracker.track_usage(
                        operation_type='discover_job_boards',
                        units_used=response.usage.total_tokens,
                        user_id=user_id,
                        resource_type='company',
                        metadata={
                            'model': 'gpt-4o-search-preview',
                            'prompt_tokens': response.usage.prompt_tokens,
                            'completion_tokens': response.usage.completion_tokens,
                            'company_name': company_name
                        }
                    )
                )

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


    # we are removing this and replacing with extract jobs from markdown file!
    async def extract_jobs_from_career_page(
        self,
        career_url: str,
        company_name: str
    ) -> List[Dict]:
        """
        Extract job listings from a company's career page using GPT-4o with web search.

        Uses gpt-4o-search-preview to visit the career page URL, handle pagination,
        and extract all job listings as structured JSON.

        Args:
            career_url: URL of company's career/jobs page
            company_name: Company name for context

        Returns:
            List of job dictionaries with fields:
            - title: Job title
            - location: Job location (city, state, remote, etc.)
            - description: Brief job description
            - posting_date: When job was posted (if available, else None)
            - job_url: Direct link to job detail page (if available, else None)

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
                            "You are a job listing extraction expert. You will visit career pages "
                            "and extract ALL job listings from them.\n\n"
                            "IMPORTANT INSTRUCTIONS:\n"
                            "1. Visit the provided URL\n"
                            "2. If there is pagination (Load More, Next Page, etc.), click through ALL pages\n"
                            "3. Extract every job listing you find\n"
                            "4. For each job, extract: title, location, description (brief), posting_date (if shown), job_url (direct link)\n\n"
                            "Return ONLY a valid JSON object in this exact format:\n"
                            "{\n"
                            '  "jobs": [\n'
                            "    {\n"
                            '      "title": "Senior Backend Engineer",\n'
                            '      "location": "San Francisco, CA (Remote)",\n'
                            '      "description": "Build scalable APIs and microservices",\n'
                            '      "posting_date": "2025-11-01",\n'
                            '      "job_url": "https://company.com/jobs/12345"\n'
                            "    }\n"
                            "  ]\n"
                            "}\n\n"
                            "Notes:\n"
                            "- If posting_date is not shown, use null\n"
                            "- If job_url is not available, use null\n"
                            "- Keep descriptions brief (1-2 sentences)\n"
                            "- If NO jobs are found, return {\"jobs\": []}\n"
                            "- Return ONLY the JSON, no explanations"
                        )
                    },
                    {
                        "role": "user",
                        "content": f"Company: {company_name}\nCareer Page URL: {career_url}\n\nPlease visit this URL and extract all job listings."
                    }
                ],
                max_tokens=4000  # Allow for many jobs
            )

            content = response.choices[0].message.content.strip()

            # Track LLM usage (fire-and-forget)
            user_id = get_current_user_id()
            if user_id and response.usage:
                asyncio.create_task(
                    llm_usage_tracker.track_usage(
                        operation_type='extract_jobs_from_career_page',
                        units_used=response.usage.total_tokens,
                        user_id=user_id,
                        resource_type='company',
                        metadata={
                            'model': 'gpt-4o-search-preview',
                            'prompt_tokens': response.usage.prompt_tokens,
                            'completion_tokens': response.usage.completion_tokens,
                            'company_name': company_name,
                            'career_url': career_url
                        }
                    )
                )

            app_logger.info(f"OpenAI response content (first 500 chars): {content[:500]}")

            # Strip markdown code fences if present
            if content.startswith("```json"):
                content = content[7:]  # Remove ```json
            elif content.startswith("```"):
                content = content[3:]  # Remove ```

            if content.endswith("```"):
                content = content[:-3]  # Remove closing ```

            content = content.strip()

            # Parse JSON response
            try:
                data = json.loads(content)
                jobs = data.get("jobs", [])

                app_logger.info(f"OpenAI extracted {len(jobs)} jobs from {career_url}")
                return jobs

            except json.JSONDecodeError as e:
                # Log content for debugging (not an error log, just info for troubleshooting)
                app_logger.info(f"Full OpenAI response that failed to parse: {content[:1000]}")
                raise SystemOperationException("OpenAI returned invalid JSON", e)

        except SystemOperationException:
            raise
        except Exception as e:
            raise SystemOperationException("OpenAI job extraction failed", e)


# Singleton instance
openai_client = OpenAIClient()
