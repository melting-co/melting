"""
MCP Tool Helpers

Pure formatting functions for the few MCP tool responses that need
real transformation (enrichment extraction, name concatenation, salary
formatting). Everything else should return entities directly.
"""

from datetime import datetime
from typing import Any, Dict, List, Optional


def format_salary_range(
    salary_min: Optional[int],
    salary_max: Optional[int],
    currency: str = "USD",
) -> Optional[str]:
    """Format salary range as human-readable string."""
    if not salary_min and not salary_max:
        return None

    if salary_min and salary_max:
        return f"{currency} {salary_min:,} - {salary_max:,}"
    elif salary_min:
        return f"{currency} {salary_min:,}+"
    else:
        return f"Up to {currency} {salary_max:,}"


def format_date(dt: Optional[datetime | str]) -> Optional[str]:
    """Format datetime as YYYY-MM-DD date string."""
    if dt is None:
        return None
    if isinstance(dt, str):
        return dt[:10]
    return dt.strftime("%Y-%m-%d")


def truncate(text: Optional[str], max_length: int = 100) -> Optional[str]:
    """Truncate text to max length with ellipsis."""
    if text is None:
        return None
    if len(text) <= max_length:
        return text
    return text[:max_length - 3] + "..."


def contact_name(first_name: Optional[str], last_name: Optional[str]) -> str:
    """Concatenate first + last name, fallback to 'Unknown'."""
    first = first_name or ""
    last = last_name or ""
    return f"{first} {last}".strip() or "Unknown"


def extract_phone(enrichment: Optional[Dict[str, Any]]) -> Optional[str]:
    """Extract primary phone number from contact enrichment JSONB."""
    if not enrichment or not isinstance(enrichment, dict):
        return None
    if "phone_numbers" in enrichment and enrichment["phone_numbers"]:
        first_phone = enrichment["phone_numbers"][0]
        if "number" in first_phone:
            return first_phone["number"]
    if "phone" in enrichment:
        return enrichment["phone"]
    return None



def format_job_summary(job, company_name: str) -> dict:
    """Format a Job entity for list views. Formats salary range."""
    return {
        "job_id": job.id,
        "title": job.title,
        "company": company_name,
        "company_id": job.company_id,
        "location": job.location,
        "remote_policy": job.remote_policy,
        "seniority": job.seniority,
        "salary_range": format_salary_range(
            job.salary_min, job.salary_max, job.salary_currency or "USD"
        ),
        "application_url": job.application_url,
        "discovered_at": format_date(job.discovered_at),
    }


def format_job_summary_from_tracked_dict(data: Dict[str, Any]) -> dict:
    """Format a tracked job dict for list views."""
    return {
        "job_id": data["job_id"],
        "title": data["title"],
        "company": data["company_name"],
        "company_id": data["company_id"],
        "location": data.get("location"),
        "remote_policy": data.get("remote_policy"),
        "seniority": data.get("seniority"),
        "salary_range": format_salary_range(
            data.get("salary_min"), data.get("salary_max")
        ),
        "application_url": data["application_url"],
        "discovered_at": format_date(data.get("discovered_at")),
        "status": data.get("status"),
        "applied_at": format_date(data.get("applied_at")),
    }


def format_job_detail(job) -> dict:
    """Format a FullTrackedJob for single-job views. Extracts enrichment."""
    description = None
    requirements: List[str] = []
    if job.enrichment:
        description = job.enrichment.get("description")
        if "requirements" in job.enrichment:
            requirements = job.enrichment["requirements"]

    return {
        "job_id": job.id,
        "title": job.title,
        "company": job.company.name,
        "company_id": job.company_id,
        "location": job.location,
        "remote_policy": job.remote_policy,
        "seniority": job.seniority,
        "department": job.department,
        "salary_range": format_salary_range(
            job.salary_min, job.salary_max, job.salary_currency or "USD"
        ),
        "application_url": job.application_url,
        "description": description,
        "requirements": requirements,
        "status": job.tracking.status,
        "applied_at": job.tracking.applied_at[:10] if job.tracking.applied_at else None,
        "notes": job.tracking.notes,
        "offer": job.tracking.offer_details,
        "interview_count": len(job.interviews),
        "next_interview": next(
            (
                {"id": i.id, "scheduled_at": i.scheduled_at, "type": i.interview_type}
                for i in job.interviews
                if i.status in ("scheduled", "rescheduled")
            ),
            None,
        ),
    }



def format_company_detail(company) -> dict:
    """Format a Company for single-company views. Extracts enrichment."""
    enrichment = company.enrichment or {}
    employee_count = enrichment.get("estimated_num_employees")
    funding_stage = enrichment.get("latest_funding_stage")

    tech_stack = []
    if enrichment.get("technologies"):
        tech_stack = [
            t.get("name") for t in enrichment["technologies"] if t.get("name")
        ][:10]

    return {
        "company_id": company.id,
        "name": company.name,
        "domain": company.domain,
        "website": company.website,
        "career_page_url": company.career_page_url,
        "logo_url": company.logo_url,
        "description": company.description,
        "industry": company.industry,
        "size": company.company_size,
        "location": company.location,
        "employee_count": employee_count,
        "funding_stage": funding_stage,
        "tech_stack": tech_stack,
    }



def format_contact_summary_from_tracked(contact) -> dict:
    """Format a TrackedContactListItem for list views."""
    return {
        "contact_id": contact.contact_id,
        "name": contact_name(contact.first_name, contact.last_name),
        "title": contact.title,
        "company": contact.company_name,
        "company_id": contact.company_id,
        "email": contact.email,
        "temperature": contact.temperature or "cold",
        "starred": contact.is_starred or False,
        "tags": contact.tags or [],
    }


def format_contact_summary(contact, company_name: str) -> dict:
    """Format a Contact entity for list views."""
    return {
        "contact_id": contact.id,
        "name": contact_name(contact.first_name, contact.last_name),
        "title": contact.title,
        "company": company_name,
        "company_id": contact.company_id,
        "email": contact.email,
        "discovered_at": format_date(contact.discovered_at),
    }


def format_contact_detail_from_tracked(contact) -> dict:
    """Format a TrackedContactWithDetails for single-contact views."""
    return {
        "contact_id": contact.id,
        "name": contact_name(contact.first_name, contact.last_name),
        "title": contact.title,
        "company": contact.company.name,
        "company_id": contact.company.id,
        "email": contact.email,
        "linkedin_url": contact.linkedin_url,
        "temperature": contact.tracking.warmth or "cold",
        "notes": contact.tracking.notes,
        "last_contact": contact.tracking.last_contact_at,
        "last_response": contact.tracking.last_response_at,
        "enrolled": contact.tracking.is_enrolled,
        "enrollment_status": contact.tracking.status if contact.tracking.is_enrolled else None,
    }


def format_contact_detail(contact, company_name: str) -> dict:
    """Format a Contact entity for single-contact views. Extracts phone from enrichment."""
    return {
        "contact_id": contact.id,
        "name": contact_name(contact.first_name, contact.last_name),
        "title": contact.title,
        "company": company_name,
        "company_id": contact.company_id,
        "email": contact.email,
        "phone": extract_phone(contact.enrichment),
        "linkedin_url": contact.linkedin_url,
    }



def format_template_summary(template) -> dict:
    """Format an OutreachTemplate for list views. Truncates subject."""
    return {
        "template_id": template.id,
        "name": template.name,
        "channel": template.channel,
        "category": template.category,
        "subject_preview": truncate(template.subject, 60),
        "times_used": template.times_used,
    }


def format_pending_draft(draft) -> dict:
    """Format a PendingDraft for approval list. Extracts nested contact/sequence info."""
    return {
        "draft_id": draft.id,
        "contact_id": draft.contact_id,
        "contact_name": contact_name(draft.contact.first_name, draft.contact.last_name),
        "company": draft.contact.company_name,
        "subject": draft.subject,
        "sequence_name": draft.sequence.name,
        "step_number": draft.sequence.step,
        "total_steps": draft.sequence.total_steps,
    }



def build_user_profile(
    first_name: Optional[str],
    last_name: Optional[str],
    gmail_email: Optional[str],
    phone_number: Optional[str] = None,
    profile: Optional[Dict[str, Any]] = None,
) -> dict:
    """Build user profile dict from multiple sources."""
    return {
        "name": contact_name(first_name, last_name),
        "gmail_email": gmail_email,
        "phone_number": phone_number,
        "profile": profile,
    }
