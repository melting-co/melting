"""
MCP Workflow Prompts

Multi-step workflow prompts that guide the AI through complex operations.
"""

from fastmcp.prompts import Message

from melting.mcp_server.app import mcp
from melting.mcp_server.prompts.loader import load_prompt


@mcp.prompt
def pursue_company(
    company_name: str,
    target_roles: str = "engineering manager, senior engineer, staff engineer",
    interest_level: str = "priority",
) -> list:
    """
    Full company pursuit workflow: research, discover, and set up outreach.

    Args:
        company_name: Name of the company to pursue
        target_roles: Comma-separated job titles for contact discovery
        interest_level: Tracking priority (priority/interested/paused)
    """
    prompt_text = load_prompt(
        "pursue_company",
        company_name=company_name,
        target_roles=target_roles,
        interest_level=interest_level,
        company_id="{company_id}",  # Placeholder - AI will fill after search
    )

    return [
        Message(prompt_text, role="user"),
        Message(
            f"I'll help you pursue {company_name}. Let me start by searching for the company...",
            role="assistant",
        ),
    ]


@mcp.prompt
def draft_outreach(
    contact_id: str,
    contact_name: str = "",
) -> list:
    """
    Craft a personalized outreach email for a specific contact.

    Gathers context from contact details, company research, and user profile
    to draft a targeted, specific email. Presents draft for review before sending.

    Args:
        contact_id: UUID of the contact to reach out to
        contact_name: Display name for the contact (optional, will be fetched)
    """
    display_name = contact_name or "this contact"
    prompt_text = load_prompt(
        "draft_outreach",
        contact_id=contact_id,
        contact_name=display_name,
        contact_email="{contact_email}",  # Placeholder - AI will fill after lookup
    )

    return [
        Message(prompt_text, role="user"),
        Message(
            f"I'll help you craft a personalized outreach email. Let me gather context on {display_name}...",
            role="assistant",
        ),
    ]


@mcp.prompt
def enrich_job(
    job_url: str,
    job_id: str,
    job_title: str = "",
) -> list:
    """
    Browse a job posting URL and extract details to save to the database.

    Claude will visit the job URL, extract structured data (description,
    requirements, salary, skills, etc.), and save it using update_job_details.

    Args:
        job_url: Full URL of the job posting to browse
        job_id: UUID of the job in the database to update
        job_title: Display name for the job (optional)
    """
    display_title = job_title or "this job"
    prompt_text = load_prompt(
        "enrich_job",
        job_url=job_url,
        job_id=job_id,
        job_title=display_title,
    )

    return [
        Message(prompt_text, role="user"),
        Message(
            f"I'll browse the job posting and extract the details. Opening {job_url}...",
            role="assistant",
        ),
    ]


@mcp.prompt
def build_profile() -> list:
    """
    Guide the user through setting up their job search profile.

    Has a natural conversation to understand background, goals, and preferences.
    Saves incrementally as each section is completed.
    """
    prompt_text = load_prompt("build_profile")

    return [
        Message(prompt_text, role="user"),
        Message(
            "I'll help you set up your job search profile. Let me first check what we already have...",
            role="assistant",
        ),
    ]


@mcp.prompt
def discover_company_news(
    company_id: str,
    company_name: str = "",
) -> list:
    """
    Find and summarize recent news/blog articles for a company.

    Discovers the company's blog or news page, fetches recent articles,
    generates TLDRs, and saves them to the database.

    Args:
        company_id: UUID of the company
        company_name: Display name (optional, for context)
    """
    display_name = company_name or "this company"
    prompt_text = load_prompt(
        "discover_company_news",
        company_id=company_id,
        company_name=display_name,
    )

    return [
        Message(prompt_text, role="user"),
        Message(
            f"I'll find and summarize recent news for {display_name}. Let me check what's already saved...",
            role="assistant",
        ),
    ]
