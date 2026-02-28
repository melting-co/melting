"""
ResumeGeneratorManager - context retrieval, saving, and PDF generation for tailored resumes.

Provides context for Claude to tailor resumes per job, saves structured sections to drafts,
and handles PDF creation (Jinja2 HTML → xhtml2pdf) and GCS upload. Sections are cached in
application_draft JSONB under documents.resume.
"""

import asyncio
import io
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from jinja2 import Environment, FileSystemLoader
from markupsafe import Markup

from melting.connectors.gcs_client import gcs_client
from melting.core.dao.companies_dao import companies_dao
from melting.core.dao.job_tracking_dao import job_tracking_dao
from melting.core.exceptions import ResourceNotFoundException, ValidationException
from melting.core.user_manager import user_manager
from melting.infra.logging import app_logger

STYLE_PRESETS = {
    "default": {
        "font_family": "Helvetica, Arial, sans-serif",
        "font_size_body": "9pt",
        "font_size_name": "24pt",
        "font_size_section_heading": "14pt",
        "font_size_entry_title": "11pt",
        "font_size_header_contact": "8pt",
        "margin_top": "0.25in",
        "margin_bottom": "0.24in",
        "margin_left": "0.25in",
        "margin_right": "0.07in",
        "line_height": "1.15",
        "bullet_line_height": "1.25",
        "section_spacing": "4pt",
        "entry_spacing": "3pt",
        "compact": False,
        "section_order": None,
    },
    "compact": {
        "font_family": "Helvetica, Arial, sans-serif",
        "font_size_body": "8.5pt",
        "font_size_name": "22pt",
        "font_size_section_heading": "13pt",
        "font_size_entry_title": "10pt",
        "font_size_header_contact": "7.5pt",
        "margin_top": "0.2in",
        "margin_bottom": "0.2in",
        "margin_left": "0.2in",
        "margin_right": "0.07in",
        "line_height": "1.15",
        "bullet_line_height": "1.4",
        "section_spacing": "7pt",
        "entry_spacing": "4pt",
        "compact": True,
        "section_order": None,
    },
}

DEFAULT_SECTION_ORDER = [
    "header", "summary", "skills", "experience", "projects", "education", "certifications",
]

_TEMPLATE_DIR = Path(__file__).parent / "templates"


def _make_heading_line_filter(style: Dict[str, Any]):
    """Create a heading_line Jinja2 filter calibrated to page width and font."""
    from reportlab.pdfbase.pdfmetrics import stringWidth

    def _parse_inches(val: str) -> float:
        return float(val.replace("in", "")) * 72

    page_w = 612  # letter width in points
    margin_l = _parse_inches(style["margin_left"])
    margin_r = _parse_inches(style["margin_right"])
    available = page_w - margin_l - margin_r

    font_name = "Helvetica-Bold"
    font_size = float(style["font_size_section_heading"].replace("pt", ""))

    def heading_line(text: str) -> Markup:
        text_w = stringWidth(text, font_name, font_size)
        underscore_w = stringWidth("_", font_name, font_size)
        count = int((available - text_w) / underscore_w)
        return Markup(f"{text}{'_' * count}")  # noqa: S704  # nosec B704 — text is internal section heading, not user input

    return heading_line


def _get_cached_resume(draft: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """Extract cached tailored resume from draft if present."""
    if not draft:
        return None
    documents = draft.get("documents")
    if not documents:
        return None
    resume = documents.get("resume")
    if not resume:
        return None
    if "sections" not in resume:
        return None
    return resume


def _validate_sections(sections: Dict[str, Any]) -> None:
    """Validate required resume sections."""
    header = sections.get("header")
    if not header:
        raise ValidationException("Resume must have a header section")
    if not header.get("name"):
        raise ValidationException("Resume header must have a name")
    if not header.get("email"):
        raise ValidationException("Resume header must have an email")

    experience = sections.get("experience")
    if not experience:
        raise ValidationException("Resume must have at least one experience entry")

    for i, exp in enumerate(experience):
        if not exp.get("company"):
            raise ValidationException(f"Experience entry {i + 1} must have a company")
        if not exp.get("title"):
            raise ValidationException(f"Experience entry {i + 1} must have a title")
        if not exp.get("bullets"):
            raise ValidationException(f"Experience entry {i + 1} must have at least one bullet")


class ResumeGeneratorManager:
    """Context retrieval, saving, and PDF generation for tailored resumes."""

    def __init__(self) -> None:
        self._jinja_env = Environment(
            loader=FileSystemLoader(str(_TEMPLATE_DIR)),
            autoescape=True,
        )

    async def get_context(
        self,
        user_id: str,
        job_id: str,
    ) -> Dict[str, Any]:
        """
        Get context for Claude to tailor a resume.

        Returns job details, user profile, raw resume text, and any cached
        tailored resume sections.
        """
        job = await companies_dao.get_job(job_id)
        if not job:
            raise ResourceNotFoundException(f"Job not found: {job_id}")

        company = await companies_dao.get_by_id(job.company_id)
        company_name = company.name if company else "the company"

        profile = await user_manager.get_profile(user_id)
        if not profile:
            raise ValidationException("Profile required for resume generation")

        resume_text = await user_manager.get_resume_text(user_id)

        job_description = None
        job_requirements: List[str] = []
        job_skills: List[str] = []
        if job.enrichment:
            job_description = job.enrichment.get("description") or None
            job_requirements = job.enrichment.get("requirements") or []
            job_skills = job.enrichment.get("skills") or []

        draft = await job_tracking_dao.get_application_draft(job_id, user_id)
        cached = _get_cached_resume(draft)

        return {
            "job_title": job.title,
            "company_name": company_name,
            "job_description": job_description,
            "job_requirements": job_requirements,
            "job_skills": job_skills,
            "user_profile": profile,
            "resume_text": resume_text,
            "cached_resume": cached["sections"] if cached else None,
            "cached_style": cached.get("style") if cached else None,
            "cached_generated_at": cached["generated_at"] if cached else None,
            "available_presets": list(STYLE_PRESETS.keys()),
            "profile_preset": profile.get("resume_style") or "default",
        }

    def _resolve_preset(self, preset: str) -> Dict[str, Any]:
        """Resolve preset name to style dict. Raises ValidationException for unknown presets."""
        if preset not in STYLE_PRESETS:
            raise ValidationException(
                f"Unknown resume preset: '{preset}'. Available: {', '.join(STYLE_PRESETS.keys())}"
            )
        return dict(STYLE_PRESETS[preset])

    async def save(
        self,
        user_id: str,
        job_id: str,
        sections: Dict[str, Any],
        style: Optional[Dict[str, Any]] = None,
        preset: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Save tailored resume sections to application draft.

        Validates sections, clears gcs_key to force PDF re-generation.
        Merges with existing draft data (preserves form fields and cover letter).

        If preset is given, resolves it and merges any style overrides on top.
        The full resolved style dict is always stored (not just the preset name).

        Returns: {"generated_at": str, "job_title": str, "company_name": str, "section_count": int}
        """
        job = await companies_dao.get_job(job_id)
        if not job:
            raise ResourceNotFoundException(f"Job not found: {job_id}")

        _validate_sections(sections)

        company = await companies_dao.get_by_id(job.company_id)
        company_name = company.name if company else "the company"

        # Resolve style: preset base → style overrides
        resolved_style = dict(STYLE_PRESETS["default"])
        if preset:
            resolved_style = self._resolve_preset(preset)
        if style:
            resolved_style.update(style)

        draft = await job_tracking_dao.get_application_draft(job_id, user_id)
        generated_at = datetime.now(timezone.utc).isoformat()

        updated_draft = dict(draft) if draft else {}
        if "documents" not in updated_draft:
            updated_draft["documents"] = {}

        resume_doc: Dict[str, Any] = {
            "sections": sections,
            "generated_at": generated_at,
            "style": resolved_style,
        }
        # Explicitly omit gcs_key — forces PDF re-generation
        updated_draft["documents"]["resume"] = resume_doc

        await job_tracking_dao.save_application_draft(job_id, user_id, updated_draft)
        app_logger.info(f"Saved tailored resume for job {job_id}")

        section_count = sum(1 for k in ["summary", "experience", "education", "skills", "projects", "certifications"] if sections.get(k))

        return {
            "generated_at": generated_at,
            "job_title": job.title,
            "company_name": company_name,
            "section_count": section_count,
        }

    async def _render_resume_pdf(self, sections: Dict[str, Any], style: Optional[Dict[str, Any]] = None) -> bytes:
        """Render resume sections to PDF bytes via Jinja2 HTML -> xhtml2pdf."""
        html = self._render_html(sections, style)
        return await asyncio.to_thread(self._generate_pdf, html)

    async def get_resume_pdf_bytes(
        self,
        user_id: str,
        job_id: str,
    ) -> tuple[bytes, str]:
        """
        Render tailored resume as PDF bytes for direct download.

        Requires save() to have been called first (sections must exist in draft).

        Returns: (pdf_bytes, filename)
        """
        draft = await job_tracking_dao.get_application_draft(job_id, user_id)
        cached = _get_cached_resume(draft)

        if not cached:
            raise ResourceNotFoundException(
                "No tailored resume saved for this job"
            )

        job = await companies_dao.get_job(job_id)
        if not job:
            raise ResourceNotFoundException(f"Job not found: {job_id}")

        company = await companies_dao.get_by_id(job.company_id)
        company_name = company.name if company else "Company"

        pdf_bytes = await self._render_resume_pdf(cached["sections"], cached.get("style"))

        safe_company = re.sub(r'[^\w\-]', '_', company_name)
        filename = f"Resume_{safe_company}.pdf"

        return (pdf_bytes, filename)

    async def get_resume_pdf_url(
        self,
        user_id: str,
        job_id: str,
    ) -> Dict[str, str]:
        """
        Render tailored resume PDF, upload to GCS, return signed URL.

        Used by extension auto-apply flow. Always renders and uploads
        (no caching — GCS lifecycle handles blob expiry).

        Returns: {"url": str, "filename": str}
        """
        draft = await job_tracking_dao.get_application_draft(job_id, user_id)
        cached = _get_cached_resume(draft)

        if not cached:
            raise ValidationException(
                "No tailored resume saved. Call save_tailored_resume first."
            )

        job = await companies_dao.get_job(job_id)
        if not job:
            raise ResourceNotFoundException(f"Job not found: {job_id}")

        company = await companies_dao.get_by_id(job.company_id)
        company_name = company.name if company else "Company"

        pdf_bytes = await self._render_resume_pdf(cached["sections"], cached.get("style"))
        gcs_key = f"applications/{user_id}/{job_id}/resume.pdf"

        await gcs_client.upload_blob(
            key=gcs_key,
            content=pdf_bytes,
            content_type="application/pdf",
        )

        app_logger.info(f"Uploaded tailored resume PDF for job {job_id}: {gcs_key}")

        signed_url = await gcs_client.get_signed_url(gcs_key, 900)

        safe_company = re.sub(r'[^\w\-]', '_', company_name)
        filename = f"Resume_{safe_company}.pdf"

        return {"url": signed_url, "filename": filename}

    async def list_tailored_resumes(
        self,
        user_id: str,
        limit: int = 20,
        offset: int = 0,
    ) -> Dict[str, Any]:
        """
        List tailored resumes for a user with job/company context, text preview, and pagination.

        Returns {"items": [...], "total_count": int}.
        """
        rows = await job_tracking_dao.get_jobs_with_tailored_resumes(user_id, limit, offset)

        total_count = rows[0]["total_count"] if rows else 0

        items = []
        for row in rows:
            sections = row.get("resume_sections") or {}
            style = row.get("resume_style")
            # Convert structured sections to plain text for preview
            text = self._sections_to_text(sections, style) if sections else ""
            preview = text[:200] + "..." if len(text) > 200 else text

            items.append({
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

        return {"items": items, "total_count": total_count}

    def _render_html(
        self,
        sections: Dict[str, Any],
        style: Optional[Dict[str, Any]] = None,
    ) -> str:
        """Render resume sections to HTML via Jinja2 template."""
        merged_style = dict(STYLE_PRESETS["default"])
        if style:
            merged_style.update(style)

        section_order = merged_style.pop("section_order", None) or DEFAULT_SECTION_ORDER

        # Mark style values as safe — they're trusted config (not user input)
        # and get rendered inside <style> where HTML-escaping breaks CSS
        safe_style = {k: Markup(v) if isinstance(v, str) else v for k, v in merged_style.items()}  # noqa: S704  # nosec B704

        heading_line = _make_heading_line_filter(merged_style)

        template = self._jinja_env.get_template("resume_default.html")
        return template.render(
            sections=sections,
            style=safe_style,
            section_order=section_order,
            heading_line=heading_line,
        )

    def _generate_pdf(self, html_content: str) -> bytes:
        """Convert HTML to PDF bytes via xhtml2pdf."""
        from xhtml2pdf import pisa

        output = io.BytesIO()
        result = pisa.CreatePDF(io.StringIO(html_content), dest=output)

        if result.err:
            raise ValidationException(f"PDF generation failed with {result.err} errors")

        return output.getvalue()

    def _pdf_to_image(self, pdf_bytes: bytes, dpi: int = 150) -> bytes:
        """Convert first page of PDF to PNG bytes via PyMuPDF."""
        import fitz

        doc = fitz.open(stream=pdf_bytes, filetype="pdf")
        try:
            page = doc[0]
            pix = page.get_pixmap(dpi=dpi)
            return pix.tobytes("png")
        finally:
            doc.close()

    def _sections_to_text(
        self,
        sections: Dict[str, Any],
        style: Optional[Dict[str, Any]] = None,
    ) -> str:
        """Build plain-text rendition from structured sections data."""
        merged_style = dict(STYLE_PRESETS["default"])
        if style:
            merged_style.update(style)
        section_order = merged_style.get("section_order") or DEFAULT_SECTION_ORDER

        lines: List[str] = []

        for section_name in section_order:
            if section_name == "header" and sections.get("header"):
                header = sections["header"]
                lines.append(header["name"].upper())
                contact_parts = []
                if header.get("email"):
                    contact_parts.append(header["email"])
                if header.get("phone"):
                    contact_parts.append(header["phone"])
                if header.get("location"):
                    contact_parts.append(header["location"])
                if contact_parts:
                    lines.append(" | ".join(contact_parts))
                link_parts = []
                if header.get("linkedin_url"):
                    link_parts.append(header["linkedin_url"])
                if header.get("github_url"):
                    link_parts.append(header["github_url"])
                if header.get("website_url"):
                    link_parts.append(header["website_url"])
                if link_parts:
                    lines.append(" | ".join(link_parts))

            elif section_name == "summary" and sections.get("summary"):
                lines.append("")
                lines.append("SUMMARY")
                lines.append(sections["summary"])

            elif section_name == "experience" and sections.get("experience"):
                lines.append("")
                lines.append("EXPERIENCE")
                for exp in sections["experience"]:
                    date_range = f"{exp.get('start_date') or ''} - {exp.get('end_date') or 'Present'}"
                    location_part = f", {exp['location']}" if exp.get("location") else ""
                    subtitle_part = f" | {exp['subtitle']}" if exp.get("subtitle") else ""
                    lines.append(f"{exp['title']}, {exp['company']}{subtitle_part} -- {date_range}{location_part}")
                    for bullet in exp.get("bullets") or []:
                        lines.append(f"- {bullet}")

            elif section_name == "education" and sections.get("education"):
                lines.append("")
                lines.append("EDUCATION")
                for edu in sections["education"]:
                    degree = edu.get("degree", "")  # noqa: ignore principle linter — optional section fields
                    institution = edu.get("institution", "")  # noqa: ignore principle linter
                    parts = [f"{degree}, {institution}" if degree and institution else degree or institution]
                    if edu.get("minor"):
                        parts.append(f"| Minor: {edu['minor']}")
                    if edu.get("graduation_date"):
                        parts.append(f"-- {edu['graduation_date']}")
                    if edu.get("location"):
                        parts.append(f"| {edu['location']}")
                    if edu.get("gpa"):
                        parts.append(f"| GPA: {edu['gpa']}")
                    if edu.get("honors"):
                        parts.append(f"| {edu['honors']}")
                    lines.append(" ".join(parts))

            elif section_name == "skills" and sections.get("skills"):
                lines.append("")
                lines.append("SKILLS")
                for skill in sections["skills"]:
                    items = skill.get("items") or []
                    if skill.get("category"):
                        lines.append(f"{skill['category']}: {', '.join(items)}")
                    elif items:
                        lines.append(", ".join(items))

            elif section_name == "projects" and sections.get("projects"):
                lines.append("")
                lines.append("PROJECTS")
                for proj in sections["projects"]:
                    name_line = proj.get("name", "")  # noqa: ignore principle linter
                    if proj.get("url"):
                        name_line += f" -- {proj['url']}"
                    if name_line:
                        lines.append(name_line)
                    if proj.get("description"):
                        lines.append(proj["description"])
                    if proj.get("technologies"):
                        lines.append(", ".join(proj["technologies"]))

            elif section_name == "certifications" and sections.get("certifications"):
                lines.append("")
                lines.append("CERTIFICATIONS")
                for cert in sections["certifications"]:
                    name = cert.get("name", "")  # noqa: ignore principle linter
                    if not name:
                        continue
                    parts = [name]
                    if cert.get("issuer"):
                        parts.append(f"-- {cert['issuer']}")
                    if cert.get("date"):
                        parts.append(f"| {cert['date']}")
                    lines.append(" ".join(parts))

        return "\n".join(lines)

    async def get_resume_preview(
        self,
        user_id: str,
        job_id: str,
    ) -> Dict[str, Any]:
        """
        Get resume preview as plain text + PNG image.

        Requires save() to have been called first (sections must exist in draft).

        Returns: {"text": str, "image_bytes": bytes}
        """
        draft = await job_tracking_dao.get_application_draft(job_id, user_id)
        cached = _get_cached_resume(draft)

        if not cached:
            raise ValidationException(
                "No tailored resume saved. Call save_tailored_resume first."
            )

        sections = cached["sections"]
        style = cached.get("style")

        text = self._sections_to_text(sections, style)
        html = self._render_html(sections, style)
        pdf_bytes = await asyncio.to_thread(self._generate_pdf, html)
        image_bytes = await asyncio.to_thread(self._pdf_to_image, pdf_bytes)

        return {"text": text, "image_bytes": image_bytes}


resume_generator_manager = ResumeGeneratorManager()
