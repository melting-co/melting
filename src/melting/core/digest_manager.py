"""Digest Manager - orchestrates daily digest generation and delivery."""

import os
from datetime import date
from typing import Any, Dict, List

from melting.connectors.gmail_client import gmail_client
from melting.core.dao.companies_dao import companies_dao
from melting.core.dao.company_tracking_dao import company_tracking_dao
from melting.core.dao.digest_dao import digest_dao
from melting.core.dao.job_tracking_dao import job_tracking_dao
from melting.core.dao.signals_dao import signals_dao
from melting.core.dao.users_dao import users_dao
from melting.core.interview_manager import interview_manager
from melting.core.task_manager import task_manager
from melting.infra.logging import app_logger


class DigestManager:
    """Generates personalized daily digests for users."""

    def _match_companies(
        self,
        hot_companies: List[Dict[str, Any]],
        user_profile: dict,
    ) -> List[Dict[str, Any]]:
        """Filter and rank hot companies by user preference match. Returns top 5."""
        if not user_profile:
            return hot_companies[:5]

        user_industries = [i.lower() for i in (user_profile.get("industries") or [])]
        user_roles = [r.lower() for r in (user_profile.get("target_roles") or [])]
        user_locations = [l.lower() for l in (user_profile.get("locations") or [])]
        user_stages = [s.lower() for s in (user_profile.get("company_stages") or [])]

        scored = []
        for company in hot_companies:
            score = 0
            reasons = []

            company_industry = (company.get("industry") or "").lower()
            if company_industry and company_industry in user_industries:
                score += 3
                reasons.append(f"Matches your target industry: {company.get('industry')}")

            hiring_count = company["hiring_count"]
            if hiring_count > 0:
                score += 2
                reasons.append(f"Actively hiring ({hiring_count} open positions)")

            funding_count = company["funding_count"]
            if funding_count > 0:
                score += 2
                reasons.append(f"Recent funding activity")

            signal_count = company["signal_count"]
            score += min(signal_count, 3)

            if not reasons:
                reasons.append("Trending in your network")

            scored.append({
                **company,
                "score": score,
                "match_reasons": reasons,
            })

        scored.sort(key=lambda x: x["score"], reverse=True)
        return scored[:5]

    def _match_jobs(
        self,
        jobs: List[Dict[str, Any]],
        user_profile: dict,
    ) -> List[Dict[str, Any]]:
        """Score jobs by match to user profile. Returns top 3."""
        if not user_profile:
            return jobs[:3]

        user_roles = [r.lower() for r in (user_profile.get("target_roles") or [])]
        user_skills = [s.lower() for s in (user_profile.get("top_skills") or [])]
        user_locations = [l.lower() for l in (user_profile.get("locations") or [])]
        user_remote = (user_profile.get("remote_preference") or "").lower()

        scored = []
        for job in jobs:
            score = 0
            reasons = []

            job_title = (job.get("title") or "").lower()
            for role in user_roles:
                if role in job_title or job_title in role:
                    score += 3
                    reasons.append(f"Matches target role: {role}")
                    break

            job_desc = (job.get("description") or "").lower()
            matched_skills = []
            for skill in user_skills:
                if skill in job_title or skill in job_desc:
                    score += 2
                    matched_skills.append(skill)
            if matched_skills:
                reasons.append(f"Skills match: {', '.join(matched_skills[:3])}")

            job_location = (job.get("location") or "").lower()
            job_remote = (job.get("remote_policy") or "").lower()
            if job_remote in ("remote", "fully_remote") and user_remote in ("remote", "remote_only"):
                score += 2
                reasons.append("Remote position matches your preference")
            elif job_location:
                for loc in user_locations:
                    if loc in job_location or job_location in loc:
                        score += 2
                        reasons.append(f"Location match: {job.get('location')}")
                        break

            if not reasons:
                reasons.append("New opportunity in your field")

            scored.append({
                **job,
                "score": score,
                "match_reasons": reasons,
            })

        scored.sort(key=lambda x: x["score"], reverse=True)
        return scored[:3]

    def _generate_match_reasons(
        self,
        item: Dict[str, Any],
        user_profile: dict,
    ) -> List[str]:
        """Generate human-readable match reason strings."""
        return item["match_reasons"]

    async def _build_tasks(
        self,
        user_id: str,
        top_companies: List[Dict[str, Any]],
        top_jobs: List[Dict[str, Any]],
        user_profile: dict,
    ) -> List[Dict[str, Any]]:
        """Build combined task list from existing pending tasks and auto-generated suggestions."""
        # Get existing pending tasks
        tasks_result = await task_manager.get_tasks(user_id, status="pending")
        existing_tasks = [
            {"title": t["title"], "source": "existing"}
            for t in tasks_result["tasks"]
        ]

        # Get upcoming interviews within 3 days
        upcoming_interviews = await interview_manager.get_upcoming(user_id, days=3)

        auto_tasks: List[Dict[str, Any]] = []

        # Auto-generate tasks for top jobs not yet tracked
        for job in top_jobs:
            job_id = str(job["id"]) if "id" in job else None
            if job_id:
                is_tracked = await job_tracking_dao.is_tracking_job(user_id, job_id)
                if not is_tracked:
                    title = job.get("title") or "Unknown Role"
                    company_name = job.get("company_name") or "Unknown Company"
                    auto_tasks.append({
                        "title": f"Apply to {title} at {company_name}",
                        "source": "auto_job",
                    })

        # Auto-generate tasks for top companies not yet tracked
        for company in top_companies:
            company_id = str(company["company_id"]) if "company_id" in company else None
            if company_id:
                is_tracked = await company_tracking_dao.is_tracking_company(user_id, company_id)
                if not is_tracked:
                    company_name = company.get("company_name") or "Unknown Company"
                    first_reason = company["match_reasons"][0] if company.get("match_reasons") else "Trending"
                    auto_tasks.append({
                        "title": f"Research {company_name} — {first_reason}",
                        "source": "auto_company",
                    })

        # Auto-generate tasks for upcoming interviews within 3 days
        for interview in upcoming_interviews:
            # Look up company name from company_id
            company = await companies_dao.get_by_id(interview.company_id)
            company_name = company.name if company else "Unknown"
            # scheduled_at is an ISO string on InterviewResponse
            date_str = interview.scheduled_at[:10] if interview.scheduled_at else "soon"
            auto_tasks.append({
                "title": f"Prepare for interview at {company_name} on {date_str}",
                "source": "auto_interview",
            })

        return existing_tasks + auto_tasks

    def _render_plain_text(self, digest: Dict[str, Any], user_name: str) -> str:
        """Render digest as plain text for email delivery."""
        top_companies = digest.get("top_companies") or []
        top_jobs = digest.get("top_jobs") or []
        tasks = digest.get("tasks") or []
        stats = digest.get("stats") or {}

        # If digest has nothing actionable, return a get-started message
        if not top_companies and not top_jobs and not tasks:
            return (
                f"Hi {user_name},\n\n"
                "Your daily digest is empty — looks like you're just getting started!\n\n"
                "Here's how to get the most out of Melting:\n"
                "  1. Upload your resume so we can match you to roles\n"
                "  2. Set your target roles and industries in your profile\n"
                "  3. Track companies you're interested in\n\n"
                "Once you do, your daily digest will surface the best opportunities for you.\n\n"
                "— The Melting Team"
            )

        lines: List[str] = []
        lines.append(f"Hi {user_name},\n")
        lines.append("Here's your daily digest from Melting.\n")

        # Top Companies
        if top_companies:
            lines.append("---")
            lines.append("TOP COMPANIES\n")
            for i, company in enumerate(top_companies, 1):
                name = company.get("company_name") or "Unknown"
                lines.append(f"  {i}. {name}")
                for reason in (company.get("match_reasons") or []):
                    lines.append(f"     - {reason}")
                lines.append("")

        # Top Jobs
        if top_jobs:
            lines.append("---")
            lines.append("TOP JOBS\n")
            for i, job in enumerate(top_jobs, 1):
                title = job.get("title") or "Unknown Role"
                company_name = job.get("company_name") or ""
                location = job.get("location") or ""
                header = f"  {i}. {title}"
                if company_name:
                    header += f" at {company_name}"
                if location:
                    header += f" ({location})"
                lines.append(header)
                for reason in (job.get("match_reasons") or []):
                    lines.append(f"     - {reason}")
                lines.append("")

        # Tasks
        if tasks:
            lines.append("---")
            lines.append("YOUR TASKS\n")
            for task in tasks:
                source = task.get("source", "")
                prefix = "[auto] " if source.startswith("auto_") else ""
                lines.append(f"  [ ] {prefix}{task['title']}")
            lines.append("")

        # Stats
        if stats:
            lines.append("---")
            lines.append("STATS\n")
            lines.append(f"  Tracked companies: {stats.get('tracked_companies', 0)}")
            lines.append(f"  Tracked jobs: {stats.get('tracked_jobs', 0)}")
            lines.append(f"  Pending tasks: {stats.get('pending_tasks', 0)}")
            lines.append(f"  Upcoming interviews: {stats.get('upcoming_interviews', 0)}")
            lines.append("")

        lines.append("---")
        lines.append("— The Melting Team")

        return "\n".join(lines)

    async def generate_digest(self, user_id: str) -> Dict[str, Any]:
        """Generate a personalized daily digest for a user."""
        # Get user context (profile, resume, etc.)
        user_context = await users_dao.get_user_context(user_id)
        user_profile = user_context["profile"] or {}

        # Get hot companies from recent signals
        hot_companies = await signals_dao.get_hot_companies(days=14, limit=20)

        # Match companies against user profile
        top_companies = self._match_companies(hot_companies, user_profile)

        # Get jobs for matched companies and score them
        all_jobs: List[Dict[str, Any]] = []
        for company in top_companies:
            company_id = str(company["company_id"])
            jobs = await companies_dao.get_jobs(company_id)
            for job in jobs:
                job_dict = job.model_dump()
                job_dict["company_name"] = company.get("company_name", "")
                all_jobs.append(job_dict)

        top_jobs = self._match_jobs(all_jobs, user_profile)

        # Build tasks
        tasks = await self._build_tasks(user_id, top_companies, top_jobs, user_profile)

        # Gather stats
        tracked_companies_counts = await company_tracking_dao.get_tracked_companies_count(user_id)
        tracked_companies_total = sum(tracked_companies_counts.values())

        tracked_jobs_counts = await job_tracking_dao.get_tracked_jobs_count_by_status(user_id)
        tracked_jobs_total = sum(tracked_jobs_counts.values())

        pending_tasks_result = await task_manager.get_tasks(user_id, status="pending")
        pending_tasks_count = len(pending_tasks_result["tasks"])

        upcoming_interviews = await interview_manager.get_upcoming(user_id, days=7)
        upcoming_interviews_count = len(upcoming_interviews)

        stats = {
            "tracked_companies": tracked_companies_total,
            "tracked_jobs": tracked_jobs_total,
            "pending_tasks": pending_tasks_count,
            "upcoming_interviews": upcoming_interviews_count,
        }

        return {
            "user_id": user_id,
            "digest_date": date.today().isoformat(),
            "top_companies": top_companies,
            "top_jobs": top_jobs,
            "tasks": tasks,
            "stats": stats,
        }

    async def _send_digest_email(
        self,
        user_email: str,
        digest_text: str,
        digest_date: str,
    ) -> Dict[str, Any]:
        """Send a digest email via service account."""
        sa_path = os.getenv("GOOGLE_SERVICE_ACCOUNT_PATH")
        from_email = "davis@melting.live"
        access_token = await gmail_client.get_service_account_token(sa_path, from_email)
        subject = f"Your Melting Digest — {digest_date}"
        result = await gmail_client.send_email(
            access_token=access_token,
            to_email=user_email,
            subject=subject,
            body=digest_text,
            from_email=from_email,
        )
        return result

    async def send_all_digests(self) -> Dict[str, Any]:
        """Generate and send digests for all active users."""
        users = await users_dao.get_all_users()

        # Get service account token ONCE for all users
        sa_path = os.getenv("GOOGLE_SERVICE_ACCOUNT_PATH")
        from_email = "davis@melting.live"
        access_token = await gmail_client.get_service_account_token(sa_path, from_email)

        total = len(users)
        sent = 0
        failed = 0
        skipped = 0

        for user in users:
            user_id = str(user.id)
            user_email = user.email

            if not user_email:
                skipped += 1
                continue

            digest_record = None
            try:
                # Generate digest
                digest_data = await self.generate_digest(user_id)

                # Store in digest_history
                digest_record = await digest_dao.create(
                    user_id=user_id,
                    digest_date=date.today(),
                    digest_json=digest_data,
                )

                # Render plain text
                user_name = user.first_name or "there"
                digest_text = self._render_plain_text(digest_data, user_name)

                # Send email using pre-fetched token
                subject = f"Your Melting Digest — {digest_data['digest_date']}"
                send_result = await gmail_client.send_email(
                    access_token=access_token,
                    to_email=user_email,
                    subject=subject,
                    body=digest_text,
                    from_email=from_email,
                )

                # Mark sent
                await digest_dao.mark_email_sent(
                    digest_id=str(digest_record["id"]),
                    email_message_id=send_result["gmail_message_id"],
                )
                sent += 1
                app_logger.info(f"Digest sent to user {user_id} ({user_email})")

            except Exception as e:
                failed += 1
                app_logger.error(
                    f"Digest failed for user {user_id} ({user_email}): {e}"
                )
                if digest_record:
                    try:
                        await digest_dao.mark_email_failed(
                            digest_id=str(digest_record["id"]),
                            error_message=str(e),
                        )
                    except Exception as mark_err:
                        app_logger.error(
                            f"Failed to mark digest as failed for user {user_id}: {mark_err}"
                        )

        app_logger.info(
            f"Digest run complete: total={total} sent={sent} failed={failed} skipped={skipped}"
        )
        return {
            "total": total,
            "sent": sent,
            "failed": failed,
            "skipped": skipped,
        }


digest_manager = DigestManager()
