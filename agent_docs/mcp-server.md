# MCP Server

Located in `src/melting/mcp_server/`. Provides tools for Claude to interact with Melting's job search data.

## Tool Categories

| Category | Tools | Description |
|----------|-------|-------------|
| Company | search_companies, get_company, create_company, update_company, get_tracked_companies, get_pursuit_status, get_company_report, get_company_report_prompt, save_company_report, get_company_news, save_news_tldr | Company lookup, tracking, reports, news |
| Job | get_tracked_jobs, get_job, get_company_jobs, update_job, update_job_details, discover_jobs, fetch_job_posting, save_extracted_jobs | Job pipeline, discovery |
| Contact | get_tracked_contacts, get_contact, update_contact, enrich_contact, get_company_contacts, discover_contacts | Contact management, enrichment |
| Outreach | get_templates, save_message_draft, send_email, get_outreach_inbox, get_contact_conversation | Email outreach, conversations |
| Sequence | get_sequence, create_sequence, get_enrolled_contacts, update_enrollment | Multi-step campaigns |
| Signal | get_recent_signals, get_company_signals, get_hot_companies, get_pending_signals, save_raw_signal, resolve_pending_signal, create_signal | Funding/hiring signals |
| Interview | schedule_interview, complete_interview, cancel_interview, get_upcoming_interviews, get_interview | Interview tracking |
| Task | create_task, get_tasks, update_task, delete_task | User task management |
| LinkedIn | send_linkedin_connect | LinkedIn connect via extension |
| Application | get_extension_status, get_form_structure, fill_form_fields, submit_application | Auto-apply via extension |
| Cover Letter | get_cover_letter_context, save_cover_letter | Cover letter generation |
| Resume | get_resume_context, get_resume_text, save_tailored_resume, get_tailored_resume_preview | Tailored resume generation |
| User | get_user_profile, update_user_profile | User preferences |

## Adding Tools

Tools use the `@mcp.tool` decorator with type annotations (FastMCP generates the schema from them):

```python
from typing import Annotated
from fastmcp.tools.tool import ToolError

@mcp.tool
def tool_name(
    param1: Annotated[str, "Description the LLM sees"],
    param2: int = 10,
    active_only: bool = True,
) -> dict:
    """Clear description — the LLM uses this docstring to decide when to call the tool."""
    result = do_something(param1, param2)
    if not result:
        raise ToolError(f"Not found: {param1}")  # Expected errors
    return {"data": result}  # Dicts/lists → JSON, strings → text
```

**Supported types:** `str`, `int`, `float`, `bool`, `list[str]`, `dict[str, Any]`, `str | None = None`, `Literal["asc", "desc"]`

**Rules:**
- Raise `ToolError` for expected errors (not found, validation, permissions). Let unexpected errors propagate.
- Never silently swallow errors.
- Delegate to managers — never call DAOs directly.
- Keep return values focused (don't dump entire tables).
- Use `Annotated[type, "description"]` for parameters the LLM needs guidance on.

## Key Files

```
mcp_server/
├── app.py              # FastMCP application
├── auth.py             # MCP authentication
├── helpers.py          # Shared helper functions
├── tools/
│   ├── application_tools.py  # Auto-apply tools
│   ├── company_tools.py
│   ├── contact_tools.py
│   ├── interview_tools.py
│   ├── job_tools.py
│   ├── linkedin_tools.py
│   ├── outreach_tools.py
│   ├── sequence_tools.py
│   ├── signal_tools.py
│   ├── task_tools.py
│   └── user_tools.py
├── validation/         # Input validation, size limits
├── resources/          # MCP resource definitions
└── prompts/            # Workflow prompt templates
```
