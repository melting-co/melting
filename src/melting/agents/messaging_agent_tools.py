"""Tools for the Messaging Agent

The messaging agent is used in the Personalization Studio to craft
and refine outreach emails. Tools follow the standard response convention:
- Success: {"status": "success", "data": {...}, "message": "..."}
- Failure: {"status": "failed", "message": "..."}

Tools are created as closures with user_id, contact_id, company_id, and
optional job_id bound, so the agent doesn't need to pass these for every call.
"""

from typing import Any, Dict, List, Optional

from langchain_core.tools import tool
from pydantic import BaseModel, Field

from melting.core.infrastructure.logging import app_logger

# =============================================================================
# Input Schemas
# =============================================================================


class UpdateDraftInput(BaseModel):
    """Input schema for update_draft tool"""

    subject: str = Field(
        description="Email subject line (under 60 chars, personalized, no spam words)"
    )
    body: str = Field(
        description="Email body content (under 150 words for initial outreach)"
    )
    hooks_used: List[str] = Field(
        description="List of personalization hooks used in the email. "
        "Valid values: 'shared_school', 'shared_company', 'shared_location', "
        "'recent_news', 'job_specific', 'mutual_connection', 'company_research', "
        "'previous_conversation', 'personal_relationship'"
    )
    include_resume: bool = Field(
        default=False,
        description="Whether to attach the user's resume to this email. "
        "Set to True for job applications, recruiter outreach, or when the contact "
        "is a hiring manager. Leave False for casual networking."
    )
    links: Optional[List[Dict[str, str]]] = Field(
        default=None,
        description="Links to append to the email (e.g., LinkedIn, GitHub, portfolio). "
        "Each link should have 'url' and 'label' keys. Example: "
        "[{'url': 'https://linkedin.com/in/user', 'label': 'LinkedIn'}]. "
        "Include when the contact may want to verify background or see work samples."
    )


class GetEmailThreadHistoryInput(BaseModel):
    """Input schema for get_email_thread_history tool"""

    include_body: bool = Field(
        default=False,
        description="Include full email body (vs 200-char preview only). "
        "Set to True only if you need to reference specific content from past emails.",
    )
    limit: int = Field(
        default=10,
        ge=1,
        le=50,
        description="Maximum number of messages to return (1-50)",
    )


# =============================================================================
# Tool Factory
# =============================================================================


def get_messaging_tools(
    user_id: str,
    contact_id: str,
    company_id: str,
    job_id: Optional[str] = None,
) -> List:
    """
    Get all tools for the messaging agent.

    Tools are created as closures with IDs bound, so the agent
    doesn't need to pass these for every call.

    Args:
        user_id: User UUID
        contact_id: Contact UUID
        company_id: Company UUID
        job_id: Optional Job UUID

    Returns:
        List of LangChain tools
    """

    @tool
    async def get_user_profile() -> Dict[str, Any]:
        """
        Get your (the sender's) profile and email preferences for personalization.

        Returns:
        - ai_profile: Professional profile with summary, function, skills, goals
        - email_preferences: Preferred tone and signature for emails
        - first_name, last_name: Your name

        Use this to find shared background with the contact and
        to personalize the email with your relevant experience.

        Returns:
            Dict with status and user profile/preferences data
        """
        from melting.core.users.user_manager import user_manager

        try:
            # Get full user context which includes ai_profile AND preferences
            user_context = await user_manager.get_user_context(user_id)

            # Extract email preferences for drafting
            preferences = user_context.get("preferences") or {}
            email_prefs = preferences.get("email") or {}

            app_logger.info(f"[MESSAGING_AGENT] Retrieved user context for user {user_id}")

            return {
                "status": "success",
                "data": {
                    "first_name": user_context.get("first_name"),
                    "last_name": user_context.get("last_name"),
                    "ai_profile": user_context.get("ai_profile"),
                    "email_preferences": email_prefs,
                },
                "message": "Retrieved user profile and preferences",
            }

        except Exception as e:
            app_logger.error(f"[MESSAGING_AGENT] Failed to get user profile: {e}")
            return {
                "status": "failed",
                "message": "Failed to retrieve user profile",
            }

    @tool
    async def get_contact_info() -> Dict[str, Any]:
        """
        Get the contact's information.

        Returns:
        - first_name, last_name: Contact's name
        - title: Their job title
        - email: Their email address
        - location: Their location
        - linkedin_url: Their LinkedIn profile (if available)

        Use this to personalize the email with their name and
        find personalization hooks based on their background.

        Returns:
            Dict with status and contact data
        """
        from melting.core.company import company_manager

        try:
            contact = await company_manager.get_contact(contact_id)

            app_logger.info(f"[MESSAGING_AGENT] Retrieved contact {contact_id}")

            return {
                "status": "success",
                "data": contact,
                "message": "Retrieved contact info",
            }

        except Exception as e:
            app_logger.error(f"[MESSAGING_AGENT] Failed to get contact: {e}")
            return {
                "status": "failed",
                "message": "Failed to retrieve contact info",
            }

    @tool
    async def get_contact_relationship() -> Dict[str, Any]:
        """
        Get your personal notes and relationship data about this contact.

        Returns:
        - notes: Your notes about this contact (e.g., conversation topics, interests)
        - how_we_met: How you met this person (e.g., "Met at TechCrunch Disrupt 2024")
        - tags: Tags you've applied (e.g., ["warm intro", "met at conference"])
        - can_refer_me: Whether this contact can refer you
        - is_starred: Whether you've starred this contact

        Use this context to personalize your outreach with genuine relationship
        details. For example, reference how you met or shared topics of interest.

        Returns:
            Dict with status and relationship data (null if no relationship exists)
        """
        from melting.core.contact_relationship_manager import (
            contact_relationship_manager,
        )

        try:
            relationship = await contact_relationship_manager.get_contact_relationship(
                user_id=user_id, contact_id=contact_id
            )

            if relationship:
                app_logger.info(
                    f"[MESSAGING_AGENT] Retrieved relationship for contact {contact_id}: "
                    f"has_notes={bool(relationship.get('notes'))}, "
                    f"how_we_met={bool(relationship.get('how_we_met'))}"
                )
            else:
                app_logger.info(
                    f"[MESSAGING_AGENT] No relationship data for contact {contact_id}"
                )

            return {
                "status": "success",
                "data": relationship,
                "message": "Retrieved contact relationship"
                if relationship
                else "No relationship data exists for this contact",
            }

        except Exception as e:
            app_logger.error(
                f"[MESSAGING_AGENT] Failed to get contact relationship: {e}"
            )
            return {
                "status": "failed",
                "message": "Failed to retrieve contact relationship",
            }

    @tool
    async def get_company_info() -> Dict[str, Any]:
        """
        Get the company's information.

        Returns:
        - name: Company name
        - domain: Company website domain
        - website: Full website URL
        - description: Company description
        - industry: Industry sector
        - company_size: Number of employees
        - location: Company headquarters
        - funding_stage: Funding stage (seed, series_a, etc.)
        - funding_total: Total funding raised
        - technologies: Tech stack

        Use this to understand the company and personalize
        your outreach with relevant company details.

        Returns:
            Dict with status and company data
        """
        from melting.core.company import company_manager

        try:
            company = await company_manager.get(company_id)

            # Filter to only include relevant fields for email drafting
            # (avoids serialization issues with datetime fields)
            relevant_fields = {
                "id": company.get("id"),
                "name": company.get("name"),
                "domain": company.get("domain"),
                "website": company.get("website"),
                "description": company.get("description"),
                "industry": company.get("industry"),
                "company_size": company.get("company_size"),
                "location": company.get("location"),
                "funding_stage": company.get("funding_stage"),
                "funding_total": company.get("funding_total"),
                "technologies": company.get("technologies"),
            }

            app_logger.info(f"[MESSAGING_AGENT] Retrieved company {company_id}")

            return {
                "status": "success",
                "data": relevant_fields,
                "message": "Retrieved company info",
            }

        except Exception as e:
            app_logger.error(f"[MESSAGING_AGENT] Failed to get company: {e}")
            return {
                "status": "failed",
                "message": "Failed to retrieve company info",
            }

    @tool
    async def get_job_info() -> Dict[str, Any]:
        """
        Get the target job's information (if a job was specified).

        Returns:
        - title: Job title
        - description: Job description
        - location: Job location
        - remote_policy: Remote work policy
        - requirements: Job requirements (if available)

        Use this to reference the specific role in your email
        and show you've researched the position.

        Returns:
            Dict with status and job data
        """
        from melting.core.company import company_manager

        if not job_id:
            return {
                "status": "success",
                "data": None,
                "message": "No job_id was provided for this session",
            }

        try:
            job = await company_manager.get_job(job_id)

            app_logger.info(f"[MESSAGING_AGENT] Retrieved job {job_id}")

            return {
                "status": "success",
                "data": job,
                "message": "Retrieved job info",
            }

        except Exception as e:
            app_logger.error(f"[MESSAGING_AGENT] Failed to get job: {e}")
            return {
                "status": "failed",
                "message": "Failed to retrieve job info",
            }

    @tool
    async def get_company_news() -> Dict[str, Any]:
        """
        Get recent news and blog posts about the company.

        Returns:
        - articles: List of news articles with title, summary, published_at, url
        - count: Number of articles
        - news_status: Status of news discovery
        - blog_url: Company blog URL if found

        If articles is empty, inform the user they need to trigger
        news discovery from the company page first.

        Use this to reference recent company news, product launches,
        or announcements in your email for timely personalization.

        Returns:
            Dict with status and news data
        """
        from melting.core.company import company_manager

        try:
            news = await company_manager.get_news(company_id, limit=5)

            app_logger.info(
                f"[MESSAGING_AGENT] Retrieved news for company {company_id}: "
                f"{news['count']} articles, status={news['news_status']}"
            )

            return {
                "status": "success",
                "data": news,
                "message": "Retrieved company news",
            }

        except Exception as e:
            app_logger.error(f"[MESSAGING_AGENT] Failed to get company news: {e}")
            return {
                "status": "failed",
                "message": "Failed to retrieve company news",
            }

    @tool
    async def get_company_research() -> Dict[str, Any]:
        """
        Get the company research report.

        Returns:
        - report: Research report with sections (summary, products, culture, etc.)
        - generated_at: When the report was generated
        - is_stale: Whether the report is older than 7 days

        If report is null, inform the user they need to generate
        a research report from the company page first.

        Use this for deeper personalization based on company
        strategy, culture, or recent developments.

        Returns:
            Dict with status and research data
        """
        from melting.core.company import company_manager

        try:
            result = await company_manager.get_research_report(company_id)

            app_logger.info(
                f"[MESSAGING_AGENT] Retrieved research for company {company_id}: "
                f"has_report={result.get('report') is not None}, is_stale={result.get('is_stale')}"
            )

            return {
                "status": "success",
                "data": result,
                "message": "Retrieved company research",
            }

        except Exception as e:
            app_logger.error(f"[MESSAGING_AGENT] Failed to get research report: {e}")
            return {
                "status": "failed",
                "message": "Failed to retrieve company research",
            }

    @tool
    async def get_previous_emails() -> Dict[str, Any]:
        """
        Check if you've emailed this contact before.

        CRITICAL: Call this BEFORE drafting to avoid "nice to meet you"
        when you've already corresponded.

        Returns has_history, sent_count, received_count, and the last
        subject line from each direction.
        """
        from melting.core.outreach.message_manager import message_manager

        try:
            messages = await message_manager.get_conversation(
                user_id=user_id, contact_id=contact_id
            )

            if not messages:
                return {
                    "status": "success",
                    "has_history": False,
                    "message": "No previous emails with this contact",
                }

            sent = [m for m in messages if m.direction == "sent"]
            received = [m for m in messages if m.direction == "received"]

            return {
                "status": "success",
                "has_history": True,
                "sent_count": len(sent),
                "received_count": len(received),
                "last_sent_subject": sent[-1].subject if sent else None,
                "last_received_subject": received[-1].subject if received else None,
                "message": f"{len(sent)} sent, {len(received)} received",
            }

        except Exception as e:
            app_logger.error(f"[MESSAGING_AGENT] Failed to get email history: {e}")
            return {"status": "failed", "message": "Failed to retrieve email history"}

    @tool(args_schema=GetEmailThreadHistoryInput)
    async def get_email_thread_history(
        include_body: bool = False,
        limit: int = 10,
    ) -> Dict[str, Any]:
        """
        Get the full email conversation with this contact.

        Use when you need to review past exchanges before crafting a follow-up.
        Set include_body=True only if you need specific content from past emails.
        """
        from melting.core.outreach.message_manager import message_manager

        try:
            messages = await message_manager.get_conversation(
                user_id=user_id, contact_id=contact_id
            )

            if not messages:
                return {
                    "status": "success",
                    "total_messages": 0,
                    "messages": [],
                    "message": "No emails found with this contact",
                }

            # Take most recent N messages
            if len(messages) > limit:
                messages = messages[-limit:]

            formatted = []
            for msg in messages:
                body_text = msg.body_text or ""
                msg_date = msg.sent_at if msg.direction == "sent" else msg.received_at

                entry = {
                    "direction": msg.direction,
                    "subject": msg.subject,
                    "date": msg_date.isoformat() if msg_date else None,
                    "preview": body_text[:200],
                }
                if include_body:
                    entry["body"] = body_text

                formatted.append(entry)

            return {
                "status": "success",
                "total_messages": len(formatted),
                "messages": formatted,
                "message": f"Retrieved {len(formatted)} messages",
            }

        except Exception as e:
            app_logger.error(f"[MESSAGING_AGENT] Failed to get email thread: {e}")
            return {"status": "failed", "message": "Failed to retrieve email thread"}

    # TODO: Implement get_shared_background when contact education/work history
    # is available via LinkedIn enrichment
    #
    # @tool
    # async def get_shared_background() -> Dict[str, Any]:
    #     """
    #     Analyze shared background between you and the contact.
    #
    #     Compares your profile with the contact's to find:
    #     - Shared schools/universities
    #     - Shared past employers
    #     - Shared locations (same city/area)
    #     - Other commonalities
    #
    #     Use these shared connections as personalization hooks
    #     to establish rapport in your email.
    #     """
    #     pass

    @tool(args_schema=UpdateDraftInput)
    async def update_draft(
        subject: str,
        body: str,
        hooks_used: List[str],
        include_resume: bool = False,
        links: Optional[List[Dict[str, str]]] = None,
    ) -> Dict[str, Any]:
        """
        Save and return the composed email draft.

        Call this tool with your composed email to save it.

        Args:
            subject: Email subject line
            body: Email body content
            hooks_used: List of personalization hooks used (e.g., ["company_research", "shared_school"])
            include_resume: Whether to attach user's resume (for job applications, recruiter outreach)
            links: Links to append to email [{"url": "...", "label": "..."}] (LinkedIn, GitHub, portfolio)

        Returns:
            Dict with status and the saved draft
        """
        from melting.core.outreach.message_manager import message_manager

        word_count = len(body.split())
        subject_length = len(subject)

        # Validate hooks
        valid_hooks = {
            "shared_school",
            "shared_company",
            "shared_location",
            "recent_news",
            "job_specific",
            "mutual_connection",
            "company_research",
            "previous_conversation",
            "personal_relationship",
        }
        invalid_hooks = [h for h in hooks_used if h not in valid_hooks]
        if invalid_hooks:
            app_logger.warning(
                f"[MESSAGING_AGENT] Invalid hooks used: {invalid_hooks}"
            )

        # Persist draft to database
        try:
            result = await message_manager.create_draft(
                user_id=user_id,
                company_id=company_id,
                contact_id=contact_id,
                subject=subject,
                body=body,
                include_resume=include_resume,
                links=links,
            )
            draft_id = result["draft"]["id"]
            action = result["action"]

            # Build attachment summary for logging
            attachment_info = []
            if include_resume:
                attachment_info.append("resume")
            if links:
                attachment_info.append(f"{len(links)} links")
            attachment_str = ", ".join(attachment_info) if attachment_info else "none"

            app_logger.info(
                f"[MESSAGING_AGENT] >>> update_draft CALLED <<< "
                f"draft_id={draft_id}, action={action}, "
                f"subject='{subject[:50]}...', body_words={word_count}, "
                f"hooks={hooks_used}, attachments={attachment_str}"
            )

            return {
                "status": "success",
                "draft_id": draft_id,
                "subject": subject,
                "body": body,
                "word_count": word_count,
                "subject_length": subject_length,
                "hooks_used": hooks_used,
                "include_resume": include_resume,
                "links": links,
                "message": f"Draft {action} ({word_count} words, {subject_length} char subject, attachments: {attachment_str})",
            }

        except Exception as e:
            app_logger.error(f"[MESSAGING_AGENT] Failed to save draft: {e}")
            return {
                "status": "failed",
                "message": f"Failed to save draft: {str(e)}",
            }

    return [
        get_user_profile,
        get_contact_info,
        get_contact_relationship,
        get_company_info,
        get_job_info,
        get_company_news,
        get_company_research,
        get_previous_emails,
        get_email_thread_history,
        update_draft,
    ]
