# Document Generation (Tailored Resumes & Cover Letters)

## Overview

Melting generates per-job tailored resumes and cover letters via MCP tools. The AI (Claude/ChatGPT/Gemini) writes the content; the backend handles validation, storage, and PDF rendering. Both follow the same two-step **context → save** pattern.

## Architecture

```
AI (via MCP tools)          Backend                          Storage
─────────────────           ───────                          ───────
get_resume_context ────────▶ ResumeGeneratorManager
                             .get_context()
                             ← job, profile, resume_text     PostgreSQL
                                                             (application_draft JSONB)
save_tailored_resume ──────▶ .save()
                             validate sections
                             resolve style preset
                             store in draft ────────────────▶ documents.resume

get_cover_letter_context ──▶ CoverLetterManager
                             .get_context()
                             ← job, profile, cached CL

save_cover_letter ─────────▶ .save()
                             store in draft ────────────────▶ documents.cover_letter
```

## Storage Model

All document data lives in the `application_draft` JSONB column on `user_tracked_jobs`. The draft structure:

```json
{
  "documents": {
    "resume": {
      "sections": { "header": {...}, "experience": [...], "skills": [...], ... },
      "style": { "font_size_body": "9pt", "margin_left": "0.25in", ... },
      "generated_at": "2026-02-27T12:00:00+00:00"
    },
    "cover_letter": {
      "text": "Dear Hiring Manager...",
      "generated_at": "2026-02-27T12:00:00+00:00"
    }
  },
  "fields": [...]
}
```

**Key principle**: Text/sections are durable (PostgreSQL). PDFs are ephemeral (rendered on demand).

## Tailored Resumes

### MCP Tools

| Tool | Purpose |
|------|---------|
| `get_resume_context` | Returns job details, user profile, raw resume text, cached resume if any, available style presets |
| `save_tailored_resume` | Validates structured sections, resolves style preset + overrides, stores in draft |
| `get_tailored_resume_preview` | Renders preview as plain text + PNG image for AI to verify formatting |

### Section Schema

The AI parses the user's raw resume into structured sections:

```json
{
  "header": {
    "name": "Jane Smith",
    "email": "jane@example.com",
    "phone": "555-0100",
    "location": "San Francisco, CA",
    "linkedin_url": "linkedin.com/in/janesmith",
    "github_url": "github.com/janesmith"
  },
  "summary": "Senior engineer with 8 years...",
  "experience": [
    {
      "company": "Acme Corp",
      "title": "Senior Engineer",
      "subtitle": "Platform Team",
      "start_date": "Jan 2022",
      "end_date": "Present",
      "location": "San Francisco, CA",
      "bullets": [
        "Led migration of...",
        "Reduced latency by..."
      ]
    }
  ],
  "education": [
    {
      "institution": "MIT",
      "degree": "B.S. Computer Science",
      "graduation_date": "2016",
      "gpa": "3.8"
    }
  ],
  "skills": [
    { "category": "Languages", "items": ["Python", "TypeScript", "Go"] },
    { "category": "Infrastructure", "items": ["AWS", "Kubernetes", "Terraform"] }
  ],
  "projects": [
    {
      "name": "Open Source Tool",
      "url": "github.com/example",
      "description": "Built a CLI tool for...",
      "technologies": ["Rust", "WASM"]
    }
  ],
  "certifications": [
    { "name": "AWS Solutions Architect", "issuer": "Amazon", "date": "2024" }
  ]
}
```

**Validation** (`_validate_sections`): header (name + email), at least one experience entry (company + title + bullets).

### Style Presets

Two built-in presets: `default` and `compact`. Each preset defines typography, margins, spacing, and layout:

| Property | Default | Compact |
|----------|---------|---------|
| `font_size_body` | 9pt | 8.5pt |
| `font_size_name` | 24pt | 22pt |
| `margin_left` | 0.25in | 0.2in |
| `line_height` | 1.15 | 1.15 |
| `section_spacing` | 4pt | 7pt |

Style resolution: start with `default` preset → apply named preset if given → merge any per-field overrides. The fully resolved style dict is stored in the draft (not the preset name).

### PDF Rendering Pipeline

```
Sections + Style ──▶ Jinja2 HTML template ──▶ xhtml2pdf ──▶ PDF bytes
                     (resume_default.html)
```

- Template: `src/melting/core/templates/resume_default.html`
- Section order is configurable via `section_order` in style
- Heading underlines are dynamically calculated using ReportLab font metrics to fill page width

## Cover Letters

### MCP Tools

| Tool | Purpose |
|------|---------|
| `get_cover_letter_context` | Returns job details, requirements, user profile, cached letter if any |
| `save_cover_letter` | Stores plain text in draft, clears any stale PDF cache |

### PDF Rendering

```
Plain text + user name ──▶ fpdf (Times, 11pt) ──▶ PDF bytes
```

Simpler than resumes — no template, no styles. Unicode characters are sanitized to latin-1 for core font compatibility.

## PDF Delivery

### Frontend Download (direct bytes)

```
Frontend ──GET──▶ /api/tracking/jobs/{id}/documents/resume ──▶ ResumeGeneratorManager
                                                                .get_resume_pdf_bytes()
                                                                ← (pdf_bytes, filename)
         ◀── Response(content=pdf_bytes, media_type="application/pdf")
```

No GCS round-trip. Backend renders PDF from stored sections/text and returns bytes directly with `Content-Disposition: attachment` header.

### Extension Auto-Apply (GCS signed URL)

```
MCP fill_form_fields ──▶ AutoApplyManager._get_resume_signed_url()
                         ──▶ ResumeGeneratorManager.get_resume_pdf_url()
                              render PDF → upload to GCS → return signed URL
                         ──▶ WebSocket → extension background.js
                              fetch blob → base64 → DataTransfer API → form input
```

GCS keys: `applications/{user_id}/{job_id}/resume.pdf` and `cover_letter.pdf`. GCS lifecycle handles blob expiry.

Auto-apply prefers tailored resume over static upload. Falls back to static if no tailored version exists for the job.

## List Endpoints

Both document types have paginated list endpoints for the frontend Documents tab:

| Endpoint | Manager Method | Query |
|----------|---------------|-------|
| `GET /tracking/jobs/tailored-resumes` | `list_tailored_resumes()` | `get_jobs_with_tailored_resumes()` |
| `GET /tracking/jobs/cover-letters` | `list_cover_letters()` | `get_jobs_with_cover_letters()` |

Both use `COUNT(*) OVER()` for total count with `LIMIT`/`OFFSET` pagination. Returns items with job context (title, company, logo), generation timestamp, text preview, and application state.

## Key Files

| File | Purpose |
|------|---------|
| `src/melting/core/resume_generator_manager.py` | Resume context, save, validation, PDF rendering, style presets |
| `src/melting/core/cover_letter_manager.py` | Cover letter context, save, PDF rendering |
| `src/melting/core/templates/resume_default.html` | Jinja2 HTML template for resume PDF |
| `src/melting/api/routes/tracking/jobs.py` | REST endpoints for list + download |
| `src/melting/core/dao/job_tracking_dao.py` | Queries for listing documents with job context |
| `src/melting/mcp_server/tools/application_tools.py` | MCP tool definitions |
| `frontend/src/hooks/useJobDocuments.ts` | Per-job PDF fetch hook (blob URLs) |
| `frontend/src/hooks/useTailoredResumes.ts` | Paginated list hook for resumes |
| `frontend/src/hooks/useCoverLetters.ts` | Paginated list hook for cover letters |
| `frontend/src/pages/ProfilePage.tsx` | Documents tab with both lists + download |
