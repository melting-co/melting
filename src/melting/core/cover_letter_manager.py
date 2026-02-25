"""
CoverLetterManager - context retrieval, saving, and PDF generation for cover letters.

Provides context for Claude to write cover letters, saves the text to drafts,
and handles PDF creation and GCS upload. Text is cached in application_draft
JSONB under documents.cover_letter.
"""

from datetime import datetime
from typing import Any, Dict, List

from melting.connectors.gcs_client import gcs_client
from melting.core.dao.companies_dao import companies_dao
from melting.core.dao.job_tracking_dao import job_tracking_dao
from melting.core.exceptions import ResourceNotFoundException, ValidationException
from melting.core.user_manager import user_manager
from melting.infra.logging import app_logger


# Unicode → latin-1 replacements for PDF core fonts
_UNICODE_REPLACEMENTS = {
    "\u2014": "--",   # em dash
    "\u2013": "-",    # en dash
    "\u2018": "'",    # left single quote
    "\u2019": "'",    # right single quote (apostrophe)
    "\u201c": '"',    # left double quote
    "\u201d": '"',    # right double quote
    "\u2026": "...",  # ellipsis
    "\u2022": "-",    # bullet
    "\u00a0": " ",    # non-breaking space
}


def _sanitize_for_latin1(text: str) -> str:
    """Replace Unicode characters that can't be rendered by PDF core fonts."""
    for char, replacement in _UNICODE_REPLACEMENTS.items():
        text = text.replace(char, replacement)
    return text


def _get_cached_cover_letter(draft: Dict[str, Any]) -> Dict[str, Any] | None:
    """Extract cached cover letter from draft if present."""
    if not draft:
        return None
    documents = draft.get("documents")
    if not documents:
        return None
    cover_letter = documents.get("cover_letter")
    if not cover_letter:
        return None
    if "text" not in cover_letter:
        return None
    return cover_letter


class CoverLetterManager:
    """Context retrieval, saving, and PDF generation for cover letters."""

    async def get_context(
        self,
        user_id: str,
        job_id: str,
    ) -> Dict[str, Any]:
        """
        Get context for Claude to write a cover letter.

        Returns: {"job_title": str, "company_name": str, "job_description": str | None,
                  "job_requirements": list, "user_profile": dict,
                  "cached_cover_letter": str | None, "cached_generated_at": str | None}
        """
        job = await companies_dao.get_job(job_id)
        if not job:
            raise ResourceNotFoundException(f"Job not found: {job_id}")

        company = await companies_dao.get_by_id(job.company_id)
        company_name = company.name if company else "the company"

        profile = await user_manager.get_profile(user_id)
        if not profile:
            raise ValidationException("Profile required for cover letter generation")

        job_description = None
        job_requirements: List[str] = []
        if job.enrichment:
            job_description = job.enrichment.get("description") or None
            job_requirements = job.enrichment.get("requirements") or []

        draft = await job_tracking_dao.get_application_draft(job_id, user_id)
        cached_cl = _get_cached_cover_letter(draft)

        return {
            "job_title": job.title,
            "company_name": company_name,
            "job_description": job_description,
            "job_requirements": job_requirements,
            "user_profile": profile,
            "cached_cover_letter": cached_cl["text"] if cached_cl else None,
            "cached_generated_at": cached_cl["generated_at"] if cached_cl else None,
        }

    async def save(
        self,
        user_id: str,
        job_id: str,
        text: str,
    ) -> Dict[str, Any]:
        """
        Save cover letter text to application draft.

        Clears gcs_key to force PDF re-generation on next access.
        Merges with existing draft data (preserves form fields).

        Returns: {"text": str, "generated_at": str, "job_title": str, "company_name": str}
        """
        job = await companies_dao.get_job(job_id)
        if not job:
            raise ResourceNotFoundException(f"Job not found: {job_id}")

        if not text or not text.strip():
            raise ValidationException("Cover letter text cannot be empty")

        company = await companies_dao.get_by_id(job.company_id)
        company_name = company.name if company else "the company"

        draft = await job_tracking_dao.get_application_draft(job_id, user_id)
        generated_at = datetime.utcnow().isoformat()

        updated_draft = dict(draft) if draft else {}
        if "documents" not in updated_draft:
            updated_draft["documents"] = {}
        # Explicitly omit gcs_key — forces PDF re-generation
        updated_draft["documents"]["cover_letter"] = {
            "text": text,
            "generated_at": generated_at,
        }

        await job_tracking_dao.save_application_draft(job_id, user_id, updated_draft)
        app_logger.info(f"Saved cover letter for job {job_id}")

        return {
            "text": text,
            "generated_at": generated_at,
            "job_title": job.title,
            "company_name": company_name,
        }

    async def get_cover_letter_pdf_url(
        self,
        user_id: str,
        job_id: str,
    ) -> Dict[str, str]:
        """
        Get signed URL for cover letter PDF, generating PDF if needed.

        Requires save() to have been called first (text must exist in draft).

        Returns: {"url": str, "filename": str}
        """
        draft = await job_tracking_dao.get_application_draft(job_id, user_id)
        cached_cl = _get_cached_cover_letter(draft)

        if not cached_cl:
            raise ValidationException(
                "No cover letter text saved. Call save_cover_letter first."
            )

        text = cached_cl["text"]
        gcs_key = cached_cl.get("gcs_key")

        job = await companies_dao.get_job(job_id)
        if not job:
            raise ResourceNotFoundException(f"Job not found: {job_id}")

        company = await companies_dao.get_by_id(job.company_id)
        company_name = company.name if company else "Company"

        profile = await user_manager.get_profile(user_id)
        first_name = profile.get("first_name") or "" if profile else ""
        last_name = profile.get("last_name") or "" if profile else ""
        user_name = f"{first_name} {last_name}".strip() or "Applicant"

        if not gcs_key:
            pdf_bytes = self._generate_pdf(text, user_name)
            gcs_key = f"users/{user_id}/applications/{job_id}/cover_letter.pdf"

            await gcs_client.upload_blob(
                key=gcs_key,
                content=pdf_bytes,
                content_type="application/pdf",
            )

            if draft and cached_cl:
                cached_cl["gcs_key"] = gcs_key
                await job_tracking_dao.save_application_draft(job_id, user_id, draft)

            app_logger.info(f"Uploaded cover letter PDF for job {job_id}: {gcs_key}")

        signed_url = await gcs_client.get_signed_url(gcs_key, 900)

        safe_company = company_name.replace(" ", "_")
        filename = f"Cover_Letter_{safe_company}.pdf"

        return {"url": signed_url, "filename": filename}

    async def list_cover_letters(
        self,
        user_id: str,
        limit: int = 50,
    ) -> List[Dict[str, Any]]:
        """
        List all cover letters for a user with job/company context.

        Returns list of dicts with job_id, job_title, company_name, generated_at,
        cover_letter_text (truncated preview), and has_pdf.
        """
        rows = await job_tracking_dao.get_jobs_with_cover_letters(user_id, limit)

        results = []
        for row in rows:
            text = row.get("cover_letter_text") or ""
            preview = text[:200] + "..." if len(text) > 200 else text

            results.append({
                "job_id": row["job_id"],
                "job_title": row.get("job_title"),
                "company_name": row.get("company_name"),
                "company_logo_url": row.get("company_logo_url"),
                "generated_at": row.get("generated_at"),
                "text": text,
                "text_preview": preview,
                "status": row.get("status"),
                "application_state": row.get("application_state"),
            })

        return results

    def _generate_pdf(self, text: str, user_name: str) -> bytes:
        """Render cover letter text as a clean PDF."""
        from fpdf import FPDF

        text = _sanitize_for_latin1(text)

        pdf = FPDF(unit="in", format="letter")
        pdf.set_auto_page_break(auto=True, margin=1.0)
        pdf.add_page()
        pdf.set_margins(1.0, 1.0, 1.0)

        pdf.set_font("Times", "", 11)
        pdf.set_xy(1.0, 1.0)
        usable_width = 8.5 - 2.0

        for paragraph in text.split("\n\n"):
            paragraph = paragraph.strip()
            if not paragraph:
                continue
            pdf.set_x(1.0)
            pdf.multi_cell(w=usable_width, h=0.22, text=paragraph)
            pdf.ln(0.15)

        return bytes(pdf.output())


cover_letter_manager = CoverLetterManager()
