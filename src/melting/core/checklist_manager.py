"""
Checklist Manager - aggregates actionable items for dashboard.
"""
from typing import Any, Dict, List

from melting.core.dao.contact_tracking_dao import contact_tracking_dao
from melting.core.dao.job_tracking_dao import job_tracking_dao


class ChecklistManager:
    """Aggregates actionable items for the dashboard checklist."""

    async def get_checklist(self, user_id: str) -> Dict[str, Any]:
        """Aggregate all checklist items from various sources."""
        items: List[Dict[str, Any]] = []

        items.extend(await self._get_respond_items(user_id))
        items.extend(await self._get_interview_items(user_id))
        items.extend(await self._get_review_items(user_id))
        items.extend(await self._get_email_items(user_id))
        items.extend(await self._get_apply_items(user_id))

        return {
            "items": items,
            "summary": self._compute_summary(items),
        }

    async def _get_respond_items(self, user_id: str) -> List[Dict[str, Any]]:
        """Get respond items from contacts needing followup."""
        contacts = await contact_tracking_dao.get_contacts_needing_followup(user_id)
        items = []
        for contact in contacts:
            full_name = f"{contact['first_name']} {contact['last_name']}"
            items.append({
                "id": f"checklist_respond_{contact['contact_id']}",
                "type": "respond",
                "action": f"Reply to {full_name}",
                "company": contact["company_name"],
                "company_id": contact["company_id"],
                "tag": "Reply",
                "metadata": {
                    "contact_id": contact["contact_id"],
                },
            })
        return items

    async def _get_interview_items(self, user_id: str) -> List[Dict[str, Any]]:
        """Get interview items from upcoming interviews."""
        interviews = await job_tracking_dao.get_upcoming_interviews(user_id)
        items = []
        for interview in interviews:
            items.append({
                "id": f"checklist_interview_{interview['job_id']}",
                "type": "interview",
                "action": "Prepare for interview",
                "company": interview["company_name"],
                "company_id": interview["company_id"],
                "tag": "Interview",
                "metadata": {
                    "job_id": interview["job_id"],
                    "interview_date": interview["interview_date"],
                },
            })
        return items

    async def _get_review_items(self, user_id: str) -> List[Dict[str, Any]]:
        """Get review items from jobs with draft application state."""
        jobs = await job_tracking_dao.get_jobs_by_application_state(user_id, "draft")
        items = []
        for job in jobs:
            items.append({
                "id": f"checklist_review_{job['job_id']}",
                "type": "review",
                "action": "Review filled application",
                "company": job["company_name"],
                "company_id": job["company_id"],
                "tag": "Review",
                "metadata": {
                    "job_id": job["job_id"],
                    "form_url": job.get("form_url") or job.get("application_url"),
                },
            })
        return items

    async def _get_email_items(self, user_id: str) -> List[Dict[str, Any]]:
        """Get email items from pending sequence drafts."""
        drafts = await contact_tracking_dao.get_pending_drafts(user_id)
        items = []
        for draft in drafts:
            contact = draft["contact"]
            full_name = f"{contact['first_name']} {contact['last_name']}"
            sequence = draft["sequence"]
            items.append({
                "id": f"checklist_email_{draft['contact_id']}",
                "type": "email",
                "action": f"Send email to {full_name}",
                "company": contact["company_name"],
                "company_id": None,
                "tag": f"Step {sequence['step']}",
                "metadata": {
                    "contact_id": draft["contact_id"],
                    "draft_id": draft["id"],
                    "step_number": sequence["step"],
                    "total_steps": sequence["total_steps"],
                },
            })
        return items

    async def _get_apply_items(self, user_id: str) -> List[Dict[str, Any]]:
        """Get apply items from saved jobs without application state."""
        jobs = await job_tracking_dao.get_saved_jobs_to_apply(user_id)
        items = []
        for job in jobs:
            items.append({
                "id": f"checklist_apply_{job['job_id']}",
                "type": "apply",
                "action": "Fill & submit application",
                "company": job["company_name"],
                "company_id": job["company_id"],
                "tag": "Apply",
                "metadata": {
                    "job_id": job["job_id"],
                    "application_url": job["application_url"],
                },
            })
        return items

    def _compute_summary(self, items: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Compute summary counts by type."""
        by_type: Dict[str, int] = {}
        for item in items:
            item_type = item["type"]
            if item_type in by_type:
                by_type[item_type] += 1
            else:
                by_type[item_type] = 1
        return {
            "total": len(items),
            "by_type": by_type,
        }


checklist_manager = ChecklistManager()
