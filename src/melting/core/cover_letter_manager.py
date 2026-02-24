"""
CoverLetterManager - generates, caches, and stores cover letters.

Orchestrates LLM generation, PDF creation, and GCS upload for cover letters.
Text is cached in application_draft JSONB under documents.cover_letter.
"""

from datetime import datetime
from typing import Any, Dict, List

from melting.connectors.gcs_client import gcs_client
from melting.core.dao.companies_dao import companies_dao
from melting.core.dao.job_tracking_dao import job_tracking_dao
from melting.core.exceptions import ResourceNotFoundException, ValidationException
from melting.core.llm.llm_manager import LLMMessage, get_llm_manager
from melting.core.user_manager import user_manager
from melting.infra.logging import app_logger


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
    """Generates, caches, and stores cover letters."""

    async def generate(
        self,
        user_id: str,
        job_id: str,
        regenerate: bool = False,
    ) -> Dict[str, Any]:
        """
        Generate cover letter for a job application.

        Returns: {"text": str, "generated_at": str, "cached": bool,
                  "job_title": str, "company_name": str}
        """
        job = await companies_dao.get_job(job_id)
        if not job:
            raise ResourceNotFoundException(f"Job not found: {job_id}")

        company = await companies_dao.get_by_id(job.company_id)
        company_name = company.name if company else "the company"

        draft = await job_tracking_dao.get_application_draft(job_id, user_id)

        cached_cl = _get_cached_cover_letter(draft)
        if cached_cl and not regenerate:
            app_logger.info(f"Returning cached cover letter for job {job_id}")
            return {
                "text": cached_cl["text"],
                "generated_at": cached_cl["generated_at"],
                "cached": True,
                "job_title": job.title,
                "company_name": company_name,
            }

        profile = await user_manager.get_profile(user_id)
        if not profile:
            raise ValidationException("Profile required for cover letter generation")

        job_description = ""
        job_requirements: List[str] = []
        if job.enrichment:
            job_description = job.enrichment.get("description") or ""
            job_requirements = job.enrichment.get("requirements") or []

        messages = self._build_prompt(
            user_profile=profile,
            job_title=job.title,
            company_name=company_name,
            job_description=job_description,
            job_requirements=job_requirements,
        )

        llm = get_llm_manager()
        response = await llm.chat(
            user_id=user_id,
            messages=messages,
            context_label="COVER_LETTER",
            temperature=0.7,
            estimated_tokens=2000,
        )

        text = response.message.content
        generated_at = datetime.utcnow().isoformat()

        updated_draft = dict(draft) if draft else {}
        if "documents" not in updated_draft:
            updated_draft["documents"] = {}
        updated_draft["documents"]["cover_letter"] = {
            "text": text,
            "generated_at": generated_at,
        }

        await job_tracking_dao.save_application_draft(job_id, user_id, updated_draft)
        app_logger.info(f"Generated cover letter for job {job_id}")

        return {
            "text": text,
            "generated_at": generated_at,
            "cached": False,
            "job_title": job.title,
            "company_name": company_name,
        }

    async def get_cover_letter_pdf_url(
        self,
        user_id: str,
        job_id: str,
    ) -> Dict[str, str]:
        """
        Get signed URL for cover letter PDF, generating text and PDF if needed.

        Returns: {"url": str, "filename": str}
        """
        result = await self.generate(user_id, job_id)
        text = result["text"]

        draft = await job_tracking_dao.get_application_draft(job_id, user_id)
        cached_cl = _get_cached_cover_letter(draft)
        gcs_key = cached_cl.get("gcs_key") if cached_cl else None

        job = await companies_dao.get_job(job_id)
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

    def _generate_pdf(self, text: str, user_name: str) -> bytes:
        """Render cover letter text as a clean, single-page PDF."""
        from fpdf import FPDF

        pdf = FPDF(unit="in", format="letter")
        pdf.set_auto_page_break(auto=False)
        pdf.add_page()
        pdf.set_margins(1.0, 1.0, 1.0)

        # Header: user name
        pdf.set_font("Helvetica", "B", 14)
        pdf.set_xy(1.0, 1.0)
        pdf.cell(w=0, h=0.3, text=user_name, new_x="LMARGIN", new_y="NEXT")

        # Date
        pdf.set_font("Helvetica", "", 10)
        pdf.set_x(1.0)
        date_str = datetime.utcnow().strftime("%B %d, %Y")
        pdf.cell(w=0, h=0.25, text=date_str, new_x="LMARGIN", new_y="NEXT")
        pdf.ln(0.2)

        # Body text
        pdf.set_font("Times", "", 11)
        pdf.set_x(1.0)
        usable_width = 8.5 - 2.0  # letter width minus margins

        for paragraph in text.split("\n\n"):
            paragraph = paragraph.strip()
            if not paragraph:
                continue
            pdf.set_x(1.0)
            pdf.multi_cell(w=usable_width, h=0.22, text=paragraph)
            pdf.ln(0.15)

        return pdf.output()

    def _build_prompt(
        self,
        user_profile: Dict,
        job_title: str,
        company_name: str,
        job_description: str,
        job_requirements: List[str],
    ) -> List[LLMMessage]:
        """Build LLM messages for cover letter generation."""
        system_content = (
            "You are a professional cover letter writer. Write a concise, compelling cover letter "
            "(3-4 paragraphs) tailored to the specific job and company.\n\n"
            "Rules:\n"
            "- Opening: Express genuine interest in the specific role at the specific company\n"
            "- Middle: Connect 2-3 of the candidate's most relevant experiences/skills to the job requirements\n"
            "- Closing: Brief, confident, forward-looking\n"
            "- Tone: Professional but not stiff. No clichés (\"passionate\", \"synergy\", \"leverage\")\n"
            "- Length: 250-350 words. Must fit on one page\n"
            "- Do NOT include addresses, date header, or \"Sincerely\" sign-off — just the letter body\n"
            "- Do NOT fabricate experiences or skills not present in the candidate's profile"
        )

        first_name = user_profile.get("first_name") or ""
        last_name = user_profile.get("last_name") or ""
        full_name = f"{first_name} {last_name}".strip()

        background = user_profile.get("background") or ""
        pitch = user_profile.get("pitch") or ""
        top_skills = user_profile.get("top_skills") or []
        work_history = user_profile.get("work_history") or []

        work_history_text = ""
        if work_history:
            entries = []
            for entry in work_history[:3]:
                highlights = entry.get("highlights") or []
                highlights_str = "; ".join(highlights) if highlights else "N/A"
                entry_title = entry.get("title") or "N/A"
                entry_company = entry.get("company") or "N/A"
                entries.append(f"- {entry_title} at {entry_company}: {highlights_str}")
            work_history_text = "\n".join(entries)

        requirements_text = ""
        if job_requirements:
            requirements_text = "\n".join(f"- {r}" for r in job_requirements)

        user_content = (
            f"CANDIDATE: {full_name}\n"
            f"Background: {background}\n"
            f"Pitch: {pitch}\n"
            f"Top Skills: {', '.join(top_skills)}\n"
        )

        if work_history_text:
            user_content += f"Work History:\n{work_history_text}\n"

        user_content += (
            f"\nJOB: {job_title} at {company_name}\n"
        )

        if job_description:
            desc_excerpt = job_description[:1500]
            user_content += f"Description: {desc_excerpt}\n"

        if requirements_text:
            user_content += f"Requirements:\n{requirements_text}\n"

        user_content += "\nWrite the cover letter now."

        return [
            LLMMessage(role="system", content=system_content),
            LLMMessage(role="user", content=user_content),
        ]


cover_letter_manager = CoverLetterManager()
