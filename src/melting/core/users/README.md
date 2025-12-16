# Users Domain

This directory contains managers for user-related operations including profile management, resume handling, and onboarding workflows.

## Files

### `user_manager.py`
Manages user profiles, resumes, and usage tracking.

**Key Responsibilities:**
- Resume upload/download/deletion (GCS storage)
- Resume text extraction and parsing
- User context retrieval (for agent personalization)
- User usage statistics aggregation (Apollo, Gmail, OpenAI quotas)

**Key Methods:**
- `upload_resume(user_id, file_content, filename, content_type)` - Upload and parse resume
- `get_resume_download_url(user_id)` - Get signed URL for resume download
- `delete_resume(user_id)` - Remove resume from storage and database
- `get_user_context(user_id)` - Get full user context (resume text, preferences)
- `get_user_usage_details(user_id, period)` - Get detailed API usage with quotas

**Used By:**
- `api/routes/users.py` - User profile endpoints
- `api/routes/gmail.py` - Gmail OAuth and operations
- `agents/company_expert_agent.py` - Agent personalization

---

### `onboarding_manager.py`
Manages the user onboarding and application review process.

**Key Responsibilities:**
- Application submission and validation
- Admin review workflow (approve/waitlist/reject)
- Invitation email sending
- Profile completion and password setup
- Admin notifications

**Key Methods:**
- `submit_application(email, name, why_join, ...)` - Submit new application
- `get_applications(status, limit, offset)` - Retrieve applications (admin)
- `approve_application(application_id, admin_user_id)` - Approve and create user account
- `waitlist_application(application_id, admin_user_id, reason)` - Move to waitlist
- `resend_invite(application_id, admin_user_id)` - Resend invitation email
- `complete_profile(user_id, password, full_name)` - Complete profile setup

**Used By:**
- `api/routes/applications.py` - Public application submission and admin review

---

### `document_service.py`
Handles document storage operations (resumes) via Google Cloud Storage.

**Key Responsibilities:**
- Resume upload/download/delete to GCS
- File validation (user ID format, filename safety, file size limits)
- GCS key generation and signed URL creation

**Key Methods:**
- `upload_resume(user_id, file_content, filename, content_type)` - Upload resume to GCS
- `get_download_url(gcs_key, expires_in)` - Generate signed download URL
- `delete_resume(gcs_key)` - Delete resume from GCS

**Used By:**
- `user_manager.py` - Resume lifecycle operations

---

## Architecture Notes

### DAO Layer
Both managers use centralized DAOs from `core/dao/`:
- `users_dao` - User CRUD operations
- `applications_dao` - Application CRUD operations
- `notifications_dao` - Admin notifications

### External Dependencies
- **user_manager.py:**
  - `document_service` - GCS resume storage
  - `resume_parser` - Text extraction from PDF/DOCX
  - `apollo_usage_tracker` - Apollo quota tracking
  - `llm_usage_tracker` - OpenAI quota tracking

- **onboarding_manager.py:**
  - `gmail_client` - Invitation and waitlist emails
  - `auth_manager` - Password hashing and validation

### Exception Handling
Both managers use domain-specific exceptions:
- `ValidationException` - Invalid input (email format, weak password, etc.)
- `ResourceNotFoundException` - User/application not found
- `SystemOperationException` - Infrastructure failures (email, storage, etc.)

---

## Testing

### Unit Tests
- `tests/module/test_user_manager.py` - Resume operations, usage tracking
- `tests/module/test_onboarding_manager.py` - Application workflow, email sending

### Integration Tests
Run tests with:
```bash
./tests/run_tests.sh --module --test test_user_manager
./tests/run_tests.sh --module --test test_onboarding_manager
```

---

## Related Documentation
- See `guides/dao_guide.md` for DAO patterns
- See `guides/exception_handling_guide.md` for error handling
- See `guides/api_endpoints_guide.md` for API integration
