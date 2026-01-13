Fallbacks:
marked # FALLBACK

Deprecated?:
marked # DEPRECATE?

- is user company interest level even wired up in the frontend?
- is get_pursuit_status even used anymore now that company_tracking_manager has  get_tracked_companies_with_stats()
- src/melting_v2/core/contact_relationship_manager.py needs a deep review
    - need to document the threading, draft review, placeholders/template workflow ... needs E2E testing!!!
- check  email_operations.py's send_email()
- job_tracking_manager's get_tracked_job() has some ToDos

^^ files above could use pydantic models fore return values and params

- need to do a deep check for state issues in contact and job panels (saving jobs, enriching, etc.)
- need to check jobs found , contacts found and both enriched ARE shared platform-wide ... Save us $$$ !!!
- 
