"""
User context management.

Handles resume upload, preferences updates, activity tracking, and profile management.
"""

import asyncio
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import aiofiles

from melting.connectors.gmail_client import gmail_client
from melting.core.dao.pipeline_dao import pipeline_dao
from melting.core.dao.users_dao import users_dao
from melting.core.exceptions import SystemOperationException, ValidationException
from melting.core.infrastructure.logging import app_logger
from melting.core.matching.models import Goal, Passion, Skill, UserProfile, Value
from melting.core.users.document_service import document_service
from melting.core.utils.encryption import decrypt_token, encrypt_token
from melting.core.utils.resume_parser import resume_parser


class UserManager:
    """
    Business logic for user context features.

    Handles:
    - Resume upload/download/deletion
    - Preferences management
    """

    def __init__(
        self,
        doc_service=None,
        parser=None,
    ):
        self.document_service = doc_service or document_service
        self.resume_parser = parser or resume_parser

    async def upload_resume(
        self,
        user_id: str,
        file_content: bytes,
        filename: str,
        content_type: str,
    ) -> dict:
        """
        Upload and process user resume.

        Steps:
        1. Validate file (type, size)
        2. Delete old resume from GCS (if exists)
        3. Upload new resume to GCS
        4. Extract text from resume
        5. Update database with all resume info

        Returns:
            {
                "filename": "resume.pdf",
                "file_size_bytes": 12345,
                "extracted_chars": 1234,
                "download_url": "https://...",
                "uploaded_at": "...",
                "warning": "Text extraction failed" (optional, only if extraction fails)
            }
        """
        # Validate file
        self._validate_resume_file(filename, content_type, len(file_content))

        # Delete old resume from GCS if exists
        old_resume = await users_dao.get_resume_metadata(user_id)
        if old_resume and old_resume["resume_gcs_key"]:
            try:
                await self.document_service.delete_resume(old_resume["resume_gcs_key"])
            except Exception as e:
                app_logger.warning(f"Failed to delete old resume from GCS: {e}")
                # Continue anyway - we'll overwrite in DB

        # Upload to GCS
        gcs_result = await self.document_service.upload_resume(
            user_id=user_id,
            file_content=file_content,
            filename=filename,
            content_type=content_type,
        )

        # Extract text
        extraction_failed = False
        try:
            resume_text = await self.resume_parser.extract_text_from_bytes(
                file_content=file_content,
                content_type=content_type,
            )
        except Exception as e:
            # If text extraction fails, still save the file but log error
            app_logger.error(f"Resume text extraction failed: {e}")
            resume_text = ""
            extraction_failed = True

        # Update database
        await users_dao.update_resume(
            user_id=user_id,
            resume_gcs_key=gcs_result["gcs_key"],
            resume_gcs_bucket=gcs_result["gcs_bucket"],
            resume_filename=filename,
            resume_size_bytes=gcs_result["file_size_bytes"],
            resume_text=resume_text,
        )

        # Generate download URL
        download_url = await self.document_service.get_download_url(
            gcs_key=gcs_result["gcs_key"]
        )

        # Get uploaded_at from database
        resume_metadata = await users_dao.get_resume_metadata(user_id)

        app_logger.info(f"Resume uploaded for user {user_id}")

        result = {
            "filename": filename,
            "file_size_bytes": gcs_result["file_size_bytes"],
            "extracted_chars": len(resume_text),
            "download_url": download_url,
            "uploaded_at": resume_metadata["resume_uploaded_at"],
        }

        # Add warning if text extraction failed
        if extraction_failed:
            result["warning"] = "Text extraction failed"

        return result

    async def get_resume_info(self, user_id: str) -> Optional[dict]:
        """
        Get resume metadata for display.

        Returns:
            {
                "fileName": "resume.pdf",
                "uploadedAt": "2025-11-24T...",
                "sizeBytes": 12345
            }
            or None if no resume
        """
        resume = await users_dao.get_resume_metadata(user_id)
        if not resume:
            return None

        return {
            "fileName": resume["resume_filename"],
            "uploadedAt": resume["resume_uploaded_at"].isoformat() if resume["resume_uploaded_at"] else None,
            "sizeBytes": resume["resume_size_bytes"],
        }

    async def get_resume_download_url(self, user_id: str) -> Optional[str]:
        """
        Get download URL for user's resume.

        Returns:
            Signed URL or None if no resume
        """
        resume = await users_dao.get_resume_metadata(user_id)
        if not resume:
            return None

        url = await self.document_service.get_download_url(resume["resume_gcs_key"])
        return url

    async def delete_resume(self, user_id: str) -> None:
        """
        Delete user's resume.

        Steps:
        1. Get resume metadata from DB
        2. Delete file from GCS
        3. Clear resume fields in DB
        """
        resume = await users_dao.get_resume_metadata(user_id)
        if not resume:
            # No resume to delete
            return

        # Delete from GCS
        await self.document_service.delete_resume(resume["resume_gcs_key"])

        # Clear database fields
        await users_dao.delete_resume(user_id)

        app_logger.info(f"Resume deleted for user {user_id}")

    async def update_details(
        self,
        user_id: str,
        details: dict,
    ) -> dict:
        """
        Update user details (merges with existing).

        Args:
            user_id: User UUID
            details: Partial or full details dict

        Returns:
            Updated details (merged)
        """
        # Basic validation - just ensure it's a dict
        if not isinstance(details, dict):
            raise ValidationException("Details must be a dictionary")

        # Update in database (merges with existing)
        updated_details = await users_dao.update_details(user_id, details)

        app_logger.info(f"Details updated for user {user_id}")
        return updated_details

    async def get_user_context(self, user_id: str) -> dict:
        """Get full user context for AI features. Thin wrapper for architectural consistency."""
        return await users_dao.get_user_context(user_id)

    async def get_dashboard_stats(self, user_id: str) -> Dict[str, Any]:
        """
        Get aggregated dashboard statistics for a user.

        Returns counts by status for:
        - Companies (from user_companies)
        - Jobs (from user_jobs)
        - Contacts (from user_contacts)
        - Messages (from email_messages)

        Plus recent activity (10 items) from all tracked entities.
        """
        (
            companies_by_status,
            jobs_by_status,
            contacts_by_status,
            messages_by_status,
            recent_activity,
        ) = await asyncio.gather(
            pipeline_dao.get_companies_by_status(user_id),
            pipeline_dao.get_jobs_by_status(user_id),
            pipeline_dao.get_contacts_by_status(user_id),
            pipeline_dao.get_messages_by_status(user_id),
            pipeline_dao.get_recent_activity(user_id, limit=10),
        )

        return {
            "companies": {
                "total": sum(companies_by_status.values()),
                "by_status": companies_by_status,
            },
            "jobs": {
                "total": sum(jobs_by_status.values()),
                "by_status": jobs_by_status,
            },
            "contacts": {
                "total": sum(contacts_by_status.values()),
                "by_status": contacts_by_status,
            },
            "messages": {
                "total": sum(messages_by_status.values()),
                "by_status": messages_by_status,
            },
            "recent_activity": recent_activity,
        }

    # ============================================
    # GMAIL CREDENTIAL MANAGEMENT
    # ============================================

    async def update_gmail_credentials(
        self,
        user_id: str,
        access_token_encrypted: bytes,
        refresh_token_encrypted: bytes,
        expires_at,
        gmail_email: str,
    ) -> None:
        """Store Gmail OAuth credentials."""
        await users_dao.update_gmail_credentials(
            user_id=user_id,
            access_token_encrypted=access_token_encrypted,
            refresh_token_encrypted=refresh_token_encrypted,
            expires_at=expires_at,
            gmail_email=gmail_email,
        )
        app_logger.info(f"Gmail credentials updated for user {user_id}")

    async def clear_gmail_credentials(self, user_id: str) -> None:
        """Clear Gmail credentials (disconnect)."""
        await users_dao.clear_gmail_credentials(user_id)
        app_logger.info(f"Gmail credentials cleared for user {user_id}")

    async def get_gmail_credentials(self, user_id: str) -> Optional[dict]:
        """Get Gmail credentials for connection status."""
        return await users_dao.get_gmail_credentials(user_id)

    async def get_valid_gmail_credentials(self, user_id: str) -> Tuple[str, str]:
        """
        Get valid Gmail access token and email, refreshing if needed.

        Args:
            user_id: User UUID

        Returns:
            Tuple of (access_token, gmail_email)

        Raises:
            ValidationException: If Gmail not connected
            SystemOperationException: If refresh fails
        """
        credentials = await users_dao.get_gmail_credentials(user_id)
        if not credentials:
            raise ValidationException(
                "Gmail not connected. Please connect your Gmail account first."
            )

        gmail_email = credentials["gmail_email"]
        expires_at = credentials["expires_at"]
        now = datetime.now()

        # Check if token is still valid (with 5 minute buffer)
        if expires_at and expires_at > now + timedelta(minutes=5):
            access_token = decrypt_token(credentials["access_token_encrypted"])
            return access_token, gmail_email

        # Token needs refresh
        app_logger.info(f"Refreshing Gmail access token for user: {user_id}")

        refresh_token = decrypt_token(credentials["refresh_token_encrypted"])
        new_tokens = await gmail_client.refresh_access_token(refresh_token)

        # Store refreshed token
        new_access_token_encrypted = encrypt_token(new_tokens["access_token"])
        await users_dao.update_gmail_access_token(
            user_id=user_id,
            access_token_encrypted=new_access_token_encrypted,
            expires_at=new_tokens["expires_at"]
        )

        return new_tokens["access_token"], gmail_email

    def _validate_resume_file(
        self,
        filename: str,
        content_type: str,
        size_bytes: int,
    ) -> None:
        """Validate resume file."""
        # Check file type
        allowed_types = [
            "application/pdf",
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            "application/msword",
        ]
        if content_type not in allowed_types:
            raise ValidationException("Only PDF and DOCX files are allowed")

        # Check file extension matches content type
        ext = filename.lower().split(".")[-1]
        if content_type == "application/pdf" and ext != "pdf":
            raise ValidationException("File extension does not match content type")
        if "wordprocessingml" in content_type and ext not in ["docx", "doc"]:
            raise ValidationException("File extension does not match content type")

    # ============================================
    # PROFILE MANAGEMENT
    # ============================================

    # Path to profile generation prompt (relative to this module)
    _PROFILE_PROMPT_PATH = Path(__file__).parent / "profile_generation_prompt.md"

    async def _load_profile_prompt(self) -> str:
        """Load the profile generation prompt from file."""
        async with aiofiles.open(self._PROFILE_PROMPT_PATH, "r") as f:
            return await f.read()

    async def get_profile(self, user_id: str) -> Optional[Dict[str, Any]]:
        """
        Get user's profile.

        Args:
            user_id: User UUID

        Returns:
            Profile dict or None if no profile exists
        """
        return await users_dao.get_profile(user_id)

    async def generate_profile(
        self,
        user_id: str,
        resume_text: str,
        preferences: Optional[Dict[str, Any]] = None,
        anything_else: Optional[str] = None,
    ) -> UserProfile:
        """
        Generate a UserProfile from resume, preferences, and additional context.

        Args:
            user_id: User UUID
            resume_text: Resume content in markdown/text format
            preferences: Optional user-provided preferences (goals, values, passions, etc.)
            anything_else: Optional free-text additional context (ephemeral, not stored)

        Returns:
            Generated UserProfile

        Raises:
            ValidationException: If resume is missing or too short
            SystemOperationException: If LLM call fails
        """
        if not resume_text or len(resume_text.strip()) < 100:
            raise ValidationException("Resume text is required and must be at least 100 characters")

        from melting.core.llm import llm_manager

        # Load prompt template from file
        prompt_template = await self._load_profile_prompt()

        # Format inputs for prompt
        preferences_text = self._format_profile_preferences(preferences) if preferences else "None provided"
        anything_else_text = anything_else.strip() if anything_else else "None provided"

        prompt = prompt_template.format(
            resume_text=resume_text,
            preferences=preferences_text,
            anything_else=anything_else_text,
        )

        try:
            profile_data = await llm_manager.structured(
                messages=[{"role": "user", "content": prompt}],
                response_schema=UserProfile,
                context_label="PROFILE_GENERATION",
                user_id=user_id,
            )

            # Add metadata
            profile_data.generated_at = datetime.now(timezone.utc).isoformat()
            profile_data.last_edited_at = None

            # Save to database
            await users_dao.update_profile(user_id, profile_data.model_dump())

            app_logger.info(f"Generated profile for user {user_id}: function={profile_data.function}, seniority={profile_data.seniority}")

            return profile_data

        except Exception as e:
            raise SystemOperationException("Failed to generate profile", e)

    async def update_profile(
        self,
        user_id: str,
        updates: Dict[str, Any],
    ) -> UserProfile:
        """
        Update specific fields in user's profile.

        Args:
            user_id: User UUID
            updates: Dict of fields to update

        Returns:
            Updated UserProfile

        Raises:
            ValidationException: If no profile exists
        """
        current_profile = await self.get_profile(user_id)

        if not current_profile:
            raise ValidationException("No profile exists. Generate a profile first.")

        # Merge updates
        updated_data = {**current_profile, **updates}
        updated_data["last_edited_at"] = datetime.now(timezone.utc).isoformat()

        # Validate against schema
        profile = UserProfile(**updated_data)

        # Save
        await users_dao.update_profile(user_id, profile.model_dump())

        app_logger.info(f"Updated profile for user {user_id}: fields={list(updates.keys())}")

        return profile

    # ============================================
    # PROFILE: SKILLS
    # ============================================

    async def add_skill(
        self,
        user_id: str,
        name: str,
        proficiency: str,
        description: str,
        years: Optional[int] = None,
    ) -> Dict[str, Any]:
        """
        Add a new skill to the user's profile.

        Args:
            user_id: User UUID
            name: Skill name (e.g., "Python", "System Design")
            proficiency: One of "expert", "advanced", "intermediate", "learning"
            description: Detailed description of experience with this skill
            years: Optional years of experience

        Returns:
            {"skill": <skill dict>}

        Raises:
            ValidationException: If no profile exists or skill already exists
        """
        profile_data = await self._require_profile(user_id)
        skills = profile_data.get("skills", [])

        # Check if skill already exists
        for existing in skills:
            if existing["name"].lower() == name.lower():
                raise ValidationException(f"Skill '{name}' already exists. Use update_skill to modify it.")

        new_skill = Skill(
            name=name,
            proficiency=proficiency,
            description=description,
            years=years,
        )
        skills.append(new_skill.model_dump())

        await self.update_profile(user_id, {"skills": skills})

        app_logger.info(f"Added skill '{name}' for user {user_id}")

        return {"skill": new_skill.model_dump()}

    async def update_skill(
        self,
        user_id: str,
        name: str,
        updates: Dict[str, Any],
    ) -> Dict[str, Any]:
        """
        Update an existing skill in the user's profile.

        Args:
            user_id: User UUID
            name: Name of the skill to update
            updates: Fields to update (proficiency, description, years)

        Returns:
            {"skill": <updated skill dict>}

        Raises:
            ValidationException: If no profile exists or skill not found
        """
        profile_data = await self._require_profile(user_id)
        skills = profile_data.get("skills", [])

        for skill in skills:
            if skill["name"].lower() == name.lower():
                skill.update(updates)
                await self.update_profile(user_id, {"skills": skills})
                app_logger.info(f"Updated skill '{name}' for user {user_id}")
                return {"skill": skill}

        raise ValidationException(f"Skill '{name}' not found.")

    async def remove_skill(self, user_id: str, name: str) -> None:
        """
        Remove a skill from the user's profile.

        Args:
            user_id: User UUID
            name: Name of the skill to remove

        Raises:
            ValidationException: If no profile exists or skill not found
        """
        profile_data = await self._require_profile(user_id)
        skills = profile_data.get("skills", [])
        original_count = len(skills)

        skills = [s for s in skills if s["name"].lower() != name.lower()]

        if len(skills) == original_count:
            raise ValidationException(f"Skill '{name}' not found.")

        await self.update_profile(user_id, {"skills": skills})
        app_logger.info(f"Removed skill '{name}' for user {user_id}")

    # ============================================
    # PROFILE: PASSIONS
    # ============================================

    async def add_passion(
        self,
        user_id: str,
        topic: str,
        description: str,
    ) -> Dict[str, Any]:
        """
        Add a new passion/obsession to the user's profile.

        Args:
            user_id: User UUID
            topic: Short topic name (e.g., "AI Agents", "Developer Tooling")
            description: Why they care and what they're doing

        Returns:
            {"passion": <passion dict>}

        Raises:
            ValidationException: If no profile exists
        """
        profile_data = await self._require_profile(user_id)
        passions = profile_data.get("passions", [])

        new_passion = Passion(topic=topic, description=description)
        passions.append(new_passion.model_dump())

        await self.update_profile(user_id, {"passions": passions})

        app_logger.info(f"Added passion '{topic}' for user {user_id}")

        return {"passion": new_passion.model_dump()}

    async def remove_passion(self, user_id: str, topic: str) -> None:
        """
        Remove a passion from the user's profile.

        Args:
            user_id: User UUID
            topic: Topic of the passion to remove

        Raises:
            ValidationException: If no profile exists or passion not found
        """
        profile_data = await self._require_profile(user_id)
        passions = profile_data.get("passions", [])
        original_count = len(passions)

        passions = [p for p in passions if p["topic"].lower() != topic.lower()]

        if len(passions) == original_count:
            raise ValidationException(f"Passion '{topic}' not found.")

        await self.update_profile(user_id, {"passions": passions})
        app_logger.info(f"Removed passion '{topic}' for user {user_id}")

    # ============================================
    # PROFILE: GOALS
    # ============================================

    async def add_goal(
        self,
        user_id: str,
        goal: str,
        timeframe: Optional[str] = None,
        description: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Add a new career goal to the user's profile.

        Args:
            user_id: User UUID
            goal: Short goal statement
            timeframe: Optional - "short_term", "mid_term", or "long_term"
            description: Optional additional context

        Returns:
            {"goal": <goal dict>}

        Raises:
            ValidationException: If no profile exists
        """
        profile_data = await self._require_profile(user_id)
        goals = profile_data.get("goals", [])

        new_goal = Goal(goal=goal, timeframe=timeframe, description=description)
        goals.append(new_goal.model_dump())

        await self.update_profile(user_id, {"goals": goals})

        app_logger.info(f"Added goal '{goal}' for user {user_id}")

        return {"goal": new_goal.model_dump()}

    async def remove_goal(self, user_id: str, goal: str) -> None:
        """
        Remove a goal from the user's profile.

        Args:
            user_id: User UUID
            goal: Goal statement to remove

        Raises:
            ValidationException: If no profile exists or goal not found
        """
        profile_data = await self._require_profile(user_id)
        goals = profile_data.get("goals", [])
        original_count = len(goals)

        goals = [g for g in goals if g["goal"].lower() != goal.lower()]

        if len(goals) == original_count:
            raise ValidationException(f"Goal '{goal}' not found.")

        await self.update_profile(user_id, {"goals": goals})
        app_logger.info(f"Removed goal '{goal}' for user {user_id}")

    # ============================================
    # PROFILE: VALUES
    # ============================================

    async def add_value(
        self,
        user_id: str,
        value: str,
        description: str,
    ) -> Dict[str, Any]:
        """
        Add a new work value to the user's profile.

        Args:
            user_id: User UUID
            value: Short value name (e.g., "Ownership", "Autonomy")
            description: What this value means to them

        Returns:
            {"value": <value dict>}

        Raises:
            ValidationException: If no profile exists
        """
        profile_data = await self._require_profile(user_id)
        values = profile_data.get("values", [])

        new_value = Value(value=value, description=description)
        values.append(new_value.model_dump())

        await self.update_profile(user_id, {"values": values})

        app_logger.info(f"Added value '{value}' for user {user_id}")

        return {"value": new_value.model_dump()}

    async def remove_value(self, user_id: str, value: str) -> None:
        """
        Remove a value from the user's profile.

        Args:
            user_id: User UUID
            value: Value name to remove

        Raises:
            ValidationException: If no profile exists or value not found
        """
        profile_data = await self._require_profile(user_id)
        values = profile_data.get("values", [])
        original_count = len(values)

        values = [v for v in values if v["value"].lower() != value.lower()]

        if len(values) == original_count:
            raise ValidationException(f"Value '{value}' not found.")

        await self.update_profile(user_id, {"values": values})
        app_logger.info(f"Removed value '{value}' for user {user_id}")

    # ============================================
    # PROFILE: SUMMARY
    # ============================================

    async def update_summary(self, user_id: str, summary: str) -> None:
        """
        Update the user's professional summary.

        Args:
            user_id: User UUID
            summary: The new summary text (2-3 paragraphs)

        Raises:
            ValidationException: If no profile exists
        """
        await self._require_profile(user_id)
        await self.update_profile(user_id, {"summary": summary})
        app_logger.info(f"Updated summary for user {user_id}")

    async def regenerate_summary(
        self,
        user_id: str,
        focus_areas: Optional[List[str]] = None,
    ) -> str:
        """
        Regenerate the professional summary using LLM based on current profile data.

        Args:
            user_id: User UUID
            focus_areas: Optional list of areas to emphasize

        Returns:
            The regenerated summary text

        Raises:
            ValidationException: If no profile exists
            SystemOperationException: If LLM call fails
        """
        from melting.core.llm import llm_manager

        profile_data = await self._require_profile(user_id)
        profile = UserProfile(**profile_data)

        focus_text = ""
        if focus_areas:
            focus_text = f"\n\nEmphasize these areas: {', '.join(focus_areas)}"

        prompt = f"""Rewrite this professional summary to be more compelling.

Current Profile:
- Function: {profile.function.value}
- Seniority: {profile.seniority.value}
- Years Experience: {profile.years_experience}
- Skills: {', '.join([s.name for s in profile.skills])}
- Passions: {', '.join([p.topic for p in profile.passions])}
- Goals: {', '.join([g.goal for g in profile.goals])}
- Values: {', '.join([v.value for v in profile.values])}

Current Summary:
{profile.summary}
{focus_text}

Write a new 2-3 paragraph summary in first person that:
1. Tells their professional story compellingly
2. Highlights what makes them unique
3. Conveys their passions and what drives them
4. Makes clear what they're looking for

Return ONLY the new summary text, no other commentary."""

        try:
            result = await llm_manager.complete(
                messages=[{"role": "user", "content": prompt}],
                context_label="PROFILE_SUMMARY_REGEN",
                user_id=user_id,
            )

            new_summary = result.content.strip()
            await self.update_profile(user_id, {"summary": new_summary})

            app_logger.info(f"Regenerated summary for user {user_id}")

            return new_summary

        except Exception as e:
            raise SystemOperationException("Failed to regenerate summary", e)

    # ============================================
    # PROFILE: HELPERS
    # ============================================

    async def _require_profile(self, user_id: str) -> Dict[str, Any]:
        """
        Get profile or raise if missing.

        Args:
            user_id: User UUID

        Returns:
            Profile dict

        Raises:
            ValidationException: If no profile exists
        """
        profile = await self.get_profile(user_id)
        if not profile:
            raise ValidationException("No profile exists. Generate a profile first.")
        return profile

    def _format_profile_preferences(self, preferences: Dict[str, Any]) -> str:
        """Format user preferences for the profile generation prompt."""
        lines = []

        if preferences.get("goals"):
            lines.append("Goals:")
            for goal in preferences["goals"]:
                lines.append(f"  - {goal.get('goal', '')} ({goal.get('timeframe', 'unspecified')})")
                if goal.get("description"):
                    lines.append(f"    {goal['description']}")

        if preferences.get("values"):
            lines.append("\nValues:")
            for value in preferences["values"]:
                lines.append(f"  - {value.get('value', '')}: {value.get('description', '')}")

        if preferences.get("passions"):
            lines.append("\nPassions/Obsessions:")
            for passion in preferences["passions"]:
                lines.append(f"  - {passion.get('topic', '')}: {passion.get('description', '')}")

        if preferences.get("preferred_stages"):
            lines.append(f"\nPreferred company stages: {', '.join(preferences['preferred_stages'])}")

        if preferences.get("preferred_sizes"):
            lines.append(f"Preferred company sizes: {', '.join(preferences['preferred_sizes'])}")

        if preferences.get("preferred_industries"):
            lines.append(f"Preferred industries: {', '.join(preferences['preferred_industries'])}")

        if preferences.get("remote_preference"):
            lines.append(f"Remote preference: {preferences['remote_preference']}")

        if preferences.get("locations"):
            lines.append(f"Preferred locations: {', '.join(preferences['locations'])}")

        if preferences.get("min_salary"):
            lines.append(f"Minimum salary: ${preferences['min_salary']:,}")

        if preferences.get("target_titles"):
            lines.append(f"Target titles: {', '.join(preferences['target_titles'])}")

        return "\n".join(lines) if lines else "None provided"

    # ============================================
    # ACTIVITY TRACKING
    # ============================================

    async def get_user_usage_details(
        self,
        user_id: str,
        period: str = 'month'
    ) -> Dict[str, Any]:
        """
        Get detailed usage breakdown for a user across all services.

        Args:
            user_id: User UUID
            period: 'day', 'week', or 'month'

        Returns:
            {
                "apollo": {
                    "units_used": int,
                    "request_count": int,
                    "quota": {"user_remaining": int, "user_limit": int},
                    "operations": {
                        "operation_name": {"units": int, "requests": int},
                        ...
                    }
                },
                "gmail": {...},
                "openai": {...},
                "period": str,
                "period_value": str
            }
        """
        from datetime import datetime

        from melting.core.dao.api_usage_dao import api_usage_dao
        from melting.core.usage_tracking.apollo_usage_tracker import (
            apollo_usage_tracker,
        )
        from melting.core.usage_tracking.llm_usage_tracker import llm_usage_tracker

        now = datetime.now()

        if period == 'day':
            period_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
            period_end = period_start.replace(hour=23, minute=59, second=59)
            period_value = now.strftime("%Y-%m-%d")
        elif period == 'week':
            # Start of week (Monday)
            days_since_monday = now.weekday()
            period_start = (now - timedelta(days=days_since_monday)).replace(
                hour=0, minute=0, second=0, microsecond=0
            )
            period_end = period_start + timedelta(days=7)
            period_value = f"Week of {period_start.strftime('%b %d')}"
        else:
            period_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
            if now.month == 12:
                period_end = now.replace(year=now.year + 1, month=1, day=1)
            else:
                period_end = now.replace(month=now.month + 1, day=1)
            period_value = now.strftime("%Y-%m")

        # Get detailed usage from DAO
        usage_data = await api_usage_dao.get_detailed_usage_for_user(
            user_id, period_start, period_end
        )

        # Get quota info for Apollo (user quota only)
        apollo_quota = await apollo_usage_tracker.get_remaining_quota(user_id)

        # Get quota info for LLM (user quota only)
        llm_quota = await llm_usage_tracker.get_remaining_quota(user_id)

        return {
            "apollo": {
                **usage_data["apollo"],
                "quota": {
                    "user_remaining": apollo_quota["user_remaining"],
                    "user_limit": apollo_quota["user_limit"],
                }
            },
            "gmail": {
                **usage_data["gmail"],
                "quota": None
            },
            "openai": {
                **usage_data["openai"],
                "quota": {
                    "user_remaining": llm_quota["user_remaining"],
                    "user_limit": llm_quota["user_limit"],
                }
            },
            "period": period,
            "period_value": period_value
        }


# Singleton instance
user_manager = UserManager()
