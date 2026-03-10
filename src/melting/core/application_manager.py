"""
ApplicationManager - Orchestrates form extraction and filling via browser extension.

Provides the backend logic for auto-apply features:
- Checking extension connection status
- Extracting form structure from job application pages
- Filling form fields with user data
- Managing request/response correlation with the extension

Architecture:
    MCP Tool / API Route → ApplicationManager → extension_websocket → Extension
"""

import asyncio
import difflib
import re
import time
import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional

from melting.connectors.gcs_client import gcs_client
from melting.core.cover_letter_manager import cover_letter_manager
from melting.core.dao.companies_dao import companies_dao
from melting.core.dao.job_tracking_dao import job_tracking_dao
from melting.core.dao.users_dao import users_dao
from melting.core.exceptions import ResourceNotFoundException, ValidationException
from melting.core.job_tracking_manager import job_tracking_manager
from melting.core.resume_generator_manager import resume_generator_manager
from melting.core.task_manager import task_manager
from melting.infra.extension_websocket import extension_connection_manager
from melting.infra.logging import app_logger


class ApplicationManager:
    """
    Manages auto-apply operations with the browser extension.

    Uses correlation IDs to match requests with responses from the extension.
    The extension WebSocket handler routes form_structure messages here.
    """

    async def get_extension_status(self, user_id: str) -> Dict[str, Any]:
        """Check if browser extension is connected for this user."""
        connected = extension_connection_manager.is_connected(user_id)

        if connected:
            return {"connected": True}

        return {
            "connected": False,
            "error": (
                "Extension not connected. Please ensure Chrome is open, "
                "you're logged into Melting, and the extension is installed."
            ),
        }

    async def extract_form_structure(
        self,
        user_id: str,
        job_id: str,
        timeout_seconds: int = 60,
        url_override: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Open job application page and extract form structure.

        Flow:
        1. Look up job's application_url from database (or use url_override)
        2. Send extract_form command to extension
        3. Wait for form_structure response
        4. Persist final_url as form_url if navigation occurred
        5. Return form fields

        Args:
            url_override: If provided, use this URL instead of the stored
                application_url. The job's stored URL will be updated to match.
        """
        # Get job and its application URL
        job = await companies_dao.get_job(job_id)
        if not job:
            raise ResourceNotFoundException(f"Job not found: {job_id}")

        stored_url = job.application_url
        application_url = url_override or stored_url
        if not application_url:
            raise ValidationException("Job has no application URL")

        # Verify user is tracking this job
        tracking = await job_tracking_dao.get_tracked_job(user_id, job_id)
        if not tracking:
            raise ValidationException("Job not tracked by user")

        status = await self.get_extension_status(user_id)
        if not status["connected"]:
            raise ValidationException(status["error"])

        # Send command and wait for response
        command = {
            "type": "extract_form",
            "url": application_url,
            "correlation_id": str(uuid.uuid4()),
        }

        try:
            response = await extension_connection_manager.send_message_and_wait(user_id, command, timeout_seconds)
        except asyncio.TimeoutError:
            app_logger.warning(f"Form extraction timed out for job {job_id}")
            return {
                "found": False,
                "error": "Form extraction timed out. Please try again.",
                "initial_url": application_url,
            }
        except asyncio.CancelledError:
            app_logger.warning(f"Form extraction cancelled for job {job_id}")
            return {
                "found": False,
                "error": "Form extraction was cancelled",
                "initial_url": application_url,
            }

        # Handle extraction failure
        if not response["found"]:
            error = response["error"]
            app_logger.warning(f"Form extraction failed for job {job_id}: {error}")
            return {
                "found": False,
                "error": error,
                "initial_url": application_url,
                "final_url": response["final_url"],
            }

        # Persist form_url and update application_url if we ended up at a different URL
        # than what's stored. This happens when:
        # - iframe detection or /apply fallback redirects to the actual ATS form page
        # - a url_override was provided (e.g., user gave us the direct Ashby link)
        final_url = response["final_url"]
        if final_url != stored_url:
            await job_tracking_dao.update_application_state(
                job_id=job_id,
                user_id=user_id,
                state=tracking.application_state,  # Keep current state
                form_url=final_url,
            )
            # Update the job's application_url so the UI opens the actual form page
            # directly next time (avoids needing multi-hop navigation again)
            await companies_dao.update_job(job_id, {"application_url": final_url})
            app_logger.info(f"Updated application_url for job {job_id}: {final_url}")

        # draft_restored is optional - extension may not include it yet
        draft_restored = "draft_restored" in response and response["draft_restored"]

        return {
            "found": True,
            "navigated": response["navigated"],
            "draft_restored": draft_restored,
            "tab_id": response["tab_id"],
            "initial_url": application_url,
            "final_url": final_url,
            "inputs": response["inputs"],
            "submit_button": response["submit_button"],
        }

    async def fill_form_fields(
        self,
        user_id: str,
        job_id: str,
        tab_id: int,
        fields: List[Dict[str, Any]],
        timeout_seconds: int = 60,
        _skip_draft_save: bool = False,
        _job_title: Optional[str] = None,
        _company_name: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Fill form fields in an existing tab.

        Flow:
        1. Verify user is tracking the job
        2. For file fields, generate signed GCS URL for resume
        3. Send fill_form command to extension
        4. Wait for fill_result response
        5. Save draft to database
        """
        # Verify user is tracking this job
        tracking = await job_tracking_dao.get_tracked_job(user_id, job_id)
        if not tracking:
            raise ValidationException("Job not tracked by user")

        # Check extension is connected
        status = await self.get_extension_status(user_id)
        if not status["connected"]:
            raise ValidationException(status["error"])

        # Process fields - resolve file references to signed URLs
        processed_fields = await self._process_fields_for_fill(user_id, fields, job_id=job_id)

        # Send command and wait for response
        command: Dict[str, Any] = {
            "type": "fill_form",
            "tab_id": tab_id,
            "job_id": job_id,
            "correlation_id": str(uuid.uuid4()),
            "fields": processed_fields,
        }
        if _job_title:
            command["job_title"] = _job_title
        if _company_name:
            command["company_name"] = _company_name

        try:
            response = await extension_connection_manager.send_message_and_wait(user_id, command, timeout_seconds)
        except asyncio.TimeoutError:
            app_logger.warning(f"Form fill timed out for job {job_id}")
            return {
                "success": False,
                "error": "Form fill timed out. Please try again.",
            }
        except asyncio.CancelledError:
            app_logger.warning(f"Form fill cancelled for job {job_id}")
            return {
                "success": False,
                "error": "Form fill was cancelled",
            }

        draft_saved = False
        if response.get("success") and not _skip_draft_save:
            try:
                existing_draft = await job_tracking_dao.get_application_draft(job_id, user_id)
                existing_fields = existing_draft["fields"] if existing_draft else []
                merged_fields = self._merge_fields(existing_fields, fields)

                draft_data = dict(existing_draft) if existing_draft else {}
                draft_data["fields"] = merged_fields
                draft_data["filled_at"] = datetime.utcnow().isoformat()
                await job_tracking_dao.save_application_draft(job_id, user_id, draft_data)
                draft_saved = True
                app_logger.info(f"Saved draft and set state='draft' for job {job_id}")

                # Task hook: update application task title to "Review application"
                try:
                    job = await companies_dao.get_job(job_id)
                    if job:
                        await task_manager.update_task_title_by_entity(
                            user_id=user_id,
                            type="application",
                            job_id=job_id,
                            new_title=f"Review application for {job.title}",
                        )
                except Exception as hook_err:
                    app_logger.error(f"Task hook failed (save_draft): {hook_err}")
            except Exception as e:
                app_logger.error(f"Failed to save draft for job {job_id}: {e}")

        return {
            "success": response["success"],
            "results": response["results"],
            "draft_saved": draft_saved,
            "error": response.get("error"),
        }

    async def get_draft_for_url(self, user_id: str, url: str) -> Optional[Dict[str, Any]]:
        """
        Check if there's a saved draft for this URL.

        Called by extension when user clicks "Check & Auto-Fill".
        """
        result = await job_tracking_dao.get_draft_by_form_url(user_id, url)

        if not result:
            return None

        raw_fields = result["application_draft"]["fields"]
        processed_fields = await self._process_fields_for_fill(
            user_id, raw_fields, job_id=result["job_id"],
        )

        return {
            "job_id": result["job_id"],
            "job_title": result["job_title"],
            "company_name": result["company_name"],
            "fields": processed_fields,
        }

    async def open_and_fill_draft(
        self,
        user_id: str,
        job_id: str,
        timeout_seconds: int = 60,
    ) -> Dict[str, Any]:
        """
        Open job application page and auto-fill saved draft fields.

        Orchestrates the full flow:
        1. Extract form structure (opens tab in browser)
        2. Load saved draft from database
        3. Match draft fields to current form by label
        4. Fill matched fields via extension

        Returns summary of fill results for the frontend.
        """
        deadline = time.monotonic() + timeout_seconds
        extract_timeout = max(timeout_seconds // 2, 10)

        extraction = await self.extract_form_structure(user_id, job_id, extract_timeout)

        if not extraction["found"]:
            return {
                "success": False,
                "error": extraction.get("error") or "Form not found on page",
            }

        tab_id = extraction["tab_id"]
        form_inputs = extraction["inputs"]

        draft = await job_tracking_dao.get_application_draft(job_id, user_id)
        if not draft or not draft.get("fields"):
            return {
                "success": False,
                "tab_id": tab_id,
                "error": "No saved draft found for this job. Use the AI assistant to fill the application first.",
            }

        draft_fields = draft["fields"]

        processed_draft = await self._process_fields_for_fill(user_id, draft_fields)
        matched_fields = self._match_fields_by_label(processed_draft, form_inputs)

        if not matched_fields:
            return {
                "success": False,
                "tab_id": tab_id,
                "fields_matched": 0,
                "fields_total": len(draft_fields),
                "error": "Could not match any draft fields to the current form.",
            }

        # Look up job/company info for extension panel display
        job_title = None
        company_name = None
        try:
            job = await companies_dao.get_job(job_id)
            if job:
                job_title = job.title
                company = await companies_dao.get_by_id(job.company_id)
                if company:
                    company_name = company.name
        except Exception as e:
            app_logger.debug(f"Could not look up job info for panel: {e}")

        fill_timeout = max(deadline - time.monotonic(), 5)
        fill_result = await self.fill_form_fields(
            user_id, job_id, tab_id, matched_fields, fill_timeout,
            _skip_draft_save=True,
            _job_title=job_title,
            _company_name=company_name,
        )

        return {
            "success": fill_result["success"],
            "tab_id": tab_id,
            "job_id": job_id,
            "fields_matched": len(matched_fields),
            "fields_total": len(draft_fields),
            "fill_results": fill_result.get("results"),
            "error": fill_result.get("error"),
        }

    async def mark_submitted_from_extension(
        self,
        user_id: str,
        job_id: str,
    ) -> None:
        """
        Mark a job as submitted via the extension popup button.

        Called when user clicks "Mark as Applied" in the popup.
        Silently ignores untracked or already-applied jobs.
        """
        tracking = await job_tracking_dao.get_tracked_job(user_id, job_id)
        if not tracking:
            app_logger.debug(f"mark_submitted_from_extension: job {job_id} not tracked by user {user_id}")
            return

        if tracking.status == "applied" or tracking.application_state == "submitted":
            app_logger.debug(f"mark_submitted_from_extension: job {job_id} already applied")
            return

        await job_tracking_dao.mark_application_submitted(
            job_id=job_id,
            user_id=user_id,
        )
        app_logger.info(f"Job {job_id} marked as applied via extension popup by user {user_id}")

    async def submit_application(
        self,
        user_id: str,
        job_id: str,
        tab_id: int,
        timeout_seconds: int = 60,
    ) -> Dict[str, Any]:
        """
        Submit a filled application form.

        Flow:
        1. Verify user is tracking the job
        2. Check not already submitted (duplicate prevention)
        3. Send submit_form command to extension
        4. Wait for submit_result response
        5. On success: mark application submitted
        6. On failure: mark application failed (preserves draft)
        """
        # Verify user is tracking this job
        tracking = await job_tracking_dao.get_tracked_job(user_id, job_id)
        if not tracking:
            raise ValidationException("Job not tracked by user")

        # Check for duplicate submission
        if tracking.status == "applied" or tracking.application_state == "submitted":
            raise ValidationException("Already applied to this job")

        # Check extension is connected
        status = await self.get_extension_status(user_id)
        if not status["connected"]:
            raise ValidationException(status["error"])

        # Send command and wait for response
        command = {
            "type": "submit_form",
            "tab_id": tab_id,
            "correlation_id": str(uuid.uuid4()),
        }

        try:
            response = await extension_connection_manager.send_message_and_wait(user_id, command, timeout_seconds)
        except asyncio.TimeoutError:
            app_logger.warning(f"Submit timed out for job {job_id}")
            # Don't mark as failed on timeout - user should check manually
            return {
                "success": False,
                "error": "Submission timed out. Please check the browser to verify if application was submitted.",
            }
        except asyncio.CancelledError:
            app_logger.warning(f"Submit cancelled for job {job_id}")
            return {
                "success": False,
                "error": "Submission was cancelled",
            }

        # Handle result
        if response.get("success"):
            confirmation_url = response.get("confirmation_url")
            await job_tracking_manager.update_status(
                user_id=user_id,
                job_id=job_id,
                status="applied",
            )
            app_logger.info(f"Application submitted for job {job_id}")
            return {
                "success": True,
                "confirmation_url": confirmation_url,
            }
        else:
            error = response["error"]
            await job_tracking_dao.mark_application_failed(
                job_id=job_id,
                user_id=user_id,
                error=error,
            )
            app_logger.warning(f"Application submission failed for job {job_id}: {error}")
            return {
                "success": False,
                "error": error,
            }

    async def _process_fields_for_fill(
        self,
        user_id: str,
        fields: List[Dict[str, Any]],
        job_id: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """
        Process fields before sending to extension.

        Resolves file_key references to signed GCS URLs:
        - file_key="resume" -> user's uploaded resume
        - file_key="cover_letter" -> generated cover letter PDF (requires job_id)
        """
        processed = []

        for field in fields:
            file_key = field.get("file_key")
            if file_key == "resume":
                resume_url = await self._get_resume_signed_url(user_id, job_id=job_id)
                if resume_url:
                    processed.append({
                        "selector": field["selector"],
                        "label": field.get("label"),
                        "file_url": resume_url["url"],
                        "file_name": resume_url["filename"],
                    })
                else:
                    processed.append({
                        "selector": field["selector"],
                        "label": field.get("label"),
                        "error": "No resume uploaded",
                    })
            elif file_key == "cover_letter":
                if not job_id:
                    processed.append({
                        "selector": field["selector"],
                        "label": field.get("label"),
                        "error": "job_id required for cover letter",
                    })
                    continue
                try:
                    cl_url = await cover_letter_manager.get_cover_letter_pdf_url(user_id, job_id)
                    processed.append({
                        "selector": field["selector"],
                        "label": field.get("label"),
                        "file_url": cl_url["url"],
                        "file_name": cl_url["filename"],
                    })
                except (ValidationException, ResourceNotFoundException):
                    processed.append({
                        "selector": field["selector"],
                        "label": field.get("label"),
                        "error": "Cover letter PDF not available",
                    })
            else:
                processed.append(field)

        return processed

    async def _get_resume_signed_url(
        self,
        user_id: str,
        expires_in_seconds: int = 900,  # 15 minutes
        job_id: Optional[str] = None,
    ) -> Optional[Dict[str, str]]:
        """Get signed URL for user's resume, preferring tailored version if available."""
        # Try tailored resume first when job_id is provided
        if job_id:
            try:
                return await resume_generator_manager.get_resume_pdf_url(user_id, job_id)
            except (ValidationException, ResourceNotFoundException) as e:
                app_logger.debug(f"No tailored resume for job {job_id}, using static: {e}")

        # Fall back to static uploaded resume
        resume = await users_dao.get_resume(user_id)
        if not resume or not resume.get("gcs_key"):
            return None

        signed_url = await gcs_client.get_signed_url(
            resume["gcs_key"],
            expires_in_seconds,
        )

        return {
            "url": signed_url,
            "filename": resume["file_name"] if "file_name" in resume else "resume.pdf",
        }

    @staticmethod
    def _normalize_label(label: str) -> str:
        """
        Normalize a label for matching.

        Mirrors extension's normalizeLabel(): lowercase, collapse whitespace,
        remove common markers (*, :, ?).
        """
        normalized = label.lower()
        normalized = re.sub(r"\s+", " ", normalized)
        normalized = re.sub(r"[*:?]", "", normalized)
        return normalized.strip()

    @staticmethod
    def _match_fields_by_label(
        draft_fields: List[Dict[str, Any]],
        form_inputs: List[Dict[str, Any]],
    ) -> List[Dict[str, Any]]:
        """
        Match draft fields to current form fields by label.

        Draft fields have: {selector (stale), value, label?, file_key?}
        Current form fields have: {selector (current), label, type, ...}

        Strategy:
        1. Match by normalized label (most reliable across sessions)
        2. Fallback: Match file inputs by type uniqueness

        Returns list of fields with current selectors and draft values.
        """
        matched = []
        matched_current_selectors: set = set()

        # Build indexes from current form fields
        label_to_current: Dict[str, Dict[str, Any]] = {}
        type_to_current: Dict[str, List[Dict[str, Any]]] = {}

        for field in form_inputs:
            if field.get("label"):
                normalized = ApplicationManager._normalize_label(field["label"])
                label_to_current[normalized] = field

            field_type = field.get("type") or "text"
            type_to_current.setdefault(field_type, []).append(field)

        for draft_field in draft_fields:
            matched_field = None

            # Strategy 1: Exact match by normalized label
            if draft_field.get("label"):
                normalized = ApplicationManager._normalize_label(draft_field["label"])
                current_field = label_to_current.get(normalized)
                if current_field and current_field["selector"] not in matched_current_selectors:
                    matched_field = current_field

            # Strategy 2: Fuzzy match by label (threshold 0.8, single candidate only)
            if not matched_field and draft_field.get("label"):
                normalized = ApplicationManager._normalize_label(draft_field["label"])
                candidates = []
                for form_label, form_field in label_to_current.items():
                    if form_field["selector"] in matched_current_selectors:
                        continue
                    ratio = difflib.SequenceMatcher(None, normalized, form_label).ratio()
                    if ratio >= 0.8:
                        candidates.append((ratio, form_field))
                if len(candidates) == 1:
                    matched_field = candidates[0][1]
                    app_logger.debug(
                        f"Fuzzy label match: '{draft_field['label']}' -> "
                        f"'{matched_field.get('label')}' (ratio={candidates[0][0]:.2f})"
                    )

            # Strategy 3: Fallback for file inputs (usually unique on form)
            if not matched_field and draft_field.get("file_key"):
                file_fields = type_to_current.get("file") or []
                unmatched = [f for f in file_fields if f["selector"] not in matched_current_selectors]
                if len(unmatched) == 1:
                    matched_field = unmatched[0]

            if matched_field:
                matched_current_selectors.add(matched_field["selector"])
                result: Dict[str, Any] = {
                    "selector": matched_field["selector"],
                    "label": draft_field.get("label"),
                }
                # Propagate field type (draft takes priority, fall back to current form)
                field_type = draft_field.get("type") or matched_field.get("type")
                if field_type:
                    result["type"] = field_type
                # Copy value or file reference from draft
                if draft_field.get("value") is not None:
                    result["value"] = draft_field["value"]
                if draft_field.get("file_url"):
                    result["file_url"] = draft_field["file_url"]
                    result["file_name"] = draft_field.get("file_name")
                elif draft_field.get("file_key"):
                    result["file_key"] = draft_field["file_key"]
                matched.append(result)

        return matched

    def _merge_fields(
        self,
        existing_fields: List[Dict[str, Any]],
        new_fields: List[Dict[str, Any]],
    ) -> List[Dict[str, Any]]:
        """
        Merge new fields with existing fields, using normalized label as the key.

        New fields overwrite existing fields with the same normalized label.
        Fields without labels are matched by selector as fallback.
        """
        fields_by_key: Dict[str, Dict[str, Any]] = {}
        for field in existing_fields:
            label = field.get("label")
            key = self._normalize_label(label) if label else field.get("selector")
            if key:
                fields_by_key[key] = field

        for field in new_fields:
            label = field.get("label")
            key = self._normalize_label(label) if label else field.get("selector")
            if key:
                fields_by_key[key] = field

        return list(fields_by_key.values())



application_manager = ApplicationManager()


async def _handle_check_draft(user_id: str, data: Dict) -> Dict:
    url = data.get("url")
    original_url = data.get("original_url")
    draft = await application_manager.get_draft_for_url(user_id, url)
    if not draft and original_url:
        draft = await application_manager.get_draft_for_url(user_id, original_url)
    return {
        "type": "draft_result",
        "correlation_id": data.get("correlation_id"),
        "has_draft": draft is not None,
        "draft": draft,
    }


async def _handle_form_submitted(user_id: str, data: Dict) -> Optional[Dict]:
    job_id = data.get("job_id")
    if job_id:
        await application_manager.mark_submitted_from_extension(user_id, job_id)
    correlation_id = data.get("correlation_id")
    if correlation_id:
        return {
            "type": "form_submitted_result",
            "correlation_id": correlation_id,
            "success": True,
        }
    return None


extension_connection_manager.register_handler("check_draft", _handle_check_draft)
extension_connection_manager.register_handler("form_submitted", _handle_form_submitted)
