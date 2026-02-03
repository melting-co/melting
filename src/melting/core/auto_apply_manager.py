"""
AutoApplyManager - Orchestrates form extraction and filling via browser extension.

Provides the backend logic for auto-apply features:
- Checking extension connection status
- Extracting form structure from job application pages
- Filling form fields with user data
- Managing request/response correlation with the extension

Architecture:
    MCP Tool / API Route → AutoApplyManager → extension_websocket → Extension
"""

import asyncio
import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional

from melting.connectors.gcs_client import gcs_client
from melting.core.dao.companies_dao import companies_dao
from melting.core.dao.job_tracking_dao import job_tracking_dao
from melting.core.dao.users_dao import users_dao
from melting.core.exceptions import ResourceNotFoundException, ValidationException
from melting.infra.extension_websocket import extension_manager
from melting.infra.logging import app_logger


class AutoApplyManager:
    """
    Manages auto-apply operations with the browser extension.

    Uses correlation IDs to match requests with responses from the extension.
    The extension WebSocket handler routes form_structure messages here.
    """

    def __init__(self):
        # Map correlation_id -> Future for pending responses
        self._pending_responses: Dict[str, asyncio.Future] = {}

    async def get_extension_status(self, user_id: str) -> Dict[str, Any]:
        """
        Check if browser extension is connected for this user.

        Returns:
            dict with 'connected' bool and optional 'error' message
        """
        connected = extension_manager.is_connected(user_id)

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
    ) -> Dict[str, Any]:
        """
        Open job application page and extract form structure.

        Flow:
        1. Look up job's application_url from database
        2. Send extract_form command to extension
        3. Wait for form_structure response
        4. Persist final_url as form_url if navigation occurred
        5. Return form fields

        Args:
            user_id: User UUID
            job_id: Job UUID
            timeout_seconds: Response timeout in seconds

        Returns:
            dict with found, inputs, submit_button, tab_id, etc.

        Raises:
            ResourceNotFoundException: Job not found
            ValidationException: Job has no application URL or extension not connected
        """
        # Get job and its application URL
        job = await companies_dao.get_job(job_id)
        if not job:
            raise ResourceNotFoundException(f"Job not found: {job_id}")

        application_url = job.application_url
        if not application_url:
            raise ValidationException("Job has no application URL")

        # Verify user is tracking this job
        tracking = await job_tracking_dao.get_tracked_job(user_id, job_id)
        if not tracking:
            raise ValidationException("Job not tracked by user")

        # Check extension is connected
        status = await self.get_extension_status(user_id)
        if not status["connected"]:
            raise ValidationException(status["error"])

        # Send command and wait for response
        correlation_id = str(uuid.uuid4())
        command = {
            "type": "extract_form",
            "url": application_url,
            "correlation_id": correlation_id,
        }

        try:
            response = await self._send_and_wait(user_id, command, correlation_id, timeout_seconds)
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

        # Persist form_url if we navigated to a different URL
        final_url = response["final_url"]
        if final_url != application_url:
            await job_tracking_dao.update_application_state(
                job_id=job_id,
                user_id=user_id,
                state=tracking.application_state,  # Keep current state
                form_url=final_url,
            )
            app_logger.info(f"Saved form_url for job {job_id}: {final_url}")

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
    ) -> Dict[str, Any]:
        """
        Fill form fields in an existing tab.

        Flow:
        1. Verify user is tracking the job
        2. For file fields, generate signed GCS URL for resume
        3. Send fill_form command to extension
        4. Wait for fill_result response
        5. Save draft to database

        Args:
            user_id: User UUID
            job_id: Job UUID (for draft persistence)
            tab_id: Chrome tab ID where form is open
            fields: List of {selector, value} or {selector, file_key} for files
            timeout_seconds: Response timeout in seconds

        Returns:
            dict with success, results (per-field success/failure)

        Raises:
            ResourceNotFoundException: Job not found
            ValidationException: Job not tracked or extension not connected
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
        processed_fields = await self._process_fields_for_fill(user_id, fields)

        # Send command and wait for response
        correlation_id = str(uuid.uuid4())
        command = {
            "type": "fill_form",
            "tab_id": tab_id,
            "correlation_id": correlation_id,
            "fields": processed_fields,
        }

        try:
            response = await self._send_and_wait(user_id, command, correlation_id, timeout_seconds)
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

        # Only save draft on full success
        draft_saved = False
        if response.get("success"):
            try:
                # Load existing draft to merge fields (preserves previously filled fields)
                existing_draft = await job_tracking_dao.get_application_draft(job_id, user_id)
                existing_fields = existing_draft["fields"] if existing_draft else []
                merged_fields = self._merge_fields(existing_fields, fields)

                draft_data = {
                    "fields": merged_fields,
                    "filled_at": datetime.utcnow().isoformat(),
                }
                await job_tracking_dao.save_application_draft(job_id, user_id, draft_data)
                draft_saved = True
                app_logger.info(f"Saved draft and set state='draft' for job {job_id}")
            except Exception as e:
                app_logger.error(f"Failed to save draft for job {job_id}: {e}")
                # Don't fail the overall operation if draft save fails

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

        Args:
            user_id: User UUID
            url: Current page URL to check for drafts

        Returns:
            Dict with draft fields to auto-fill, or None if no draft
        """
        result = await job_tracking_dao.get_draft_by_form_url(user_id, url)

        if not result:
            return None

        # Process fields to resolve file_key references to signed URLs
        raw_fields = result["application_draft"]["fields"]
        processed_fields = await self._process_fields_for_fill(user_id, raw_fields)

        return {
            "job_id": result["job_id"],
            "job_title": result["job_title"],
            "company_name": result["company_name"],
            "fields": processed_fields,
        }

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

        Args:
            user_id: User UUID
            job_id: Job UUID
            tab_id: Chrome tab ID where form is open
            timeout_seconds: Response timeout in seconds

        Returns:
            dict with success, confirmation_url (on success), error (on failure)

        Raises:
            ValidationException: Job not tracked, already applied, or extension not connected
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
        correlation_id = str(uuid.uuid4())
        command = {
            "type": "submit_form",
            "tab_id": tab_id,
            "correlation_id": correlation_id,
        }

        try:
            response = await self._send_and_wait(user_id, command, correlation_id, timeout_seconds)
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
            await job_tracking_dao.mark_application_submitted(
                job_id=job_id,
                user_id=user_id,
                confirmation_url=confirmation_url,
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
    ) -> List[Dict[str, Any]]:
        """
        Process fields before sending to extension.

        - Resolves file_key="resume" to signed GCS URL
        - Passes through other fields unchanged
        """
        processed = []

        for field in fields:
            if "file_key" in field and field["file_key"] == "resume":
                # Resolve resume to signed URL, preserving other fields (like label)
                resume_url = await self._get_resume_signed_url(user_id)
                if resume_url:
                    processed.append({
                        "selector": field["selector"],
                        "label": field.get("label"),
                        "file_url": resume_url["url"],
                        "file_name": resume_url["filename"],
                    })
                else:
                    # No resume uploaded - include field with error marker
                    processed.append({
                        "selector": field["selector"],
                        "label": field.get("label"),
                        "error": "No resume uploaded",
                    })
            else:
                # Pass through as-is
                processed.append(field)

        return processed

    async def _get_resume_signed_url(
        self,
        user_id: str,
        expires_in_seconds: int = 900,  # 15 minutes
    ) -> Optional[Dict[str, str]]:
        """
        Get signed URL for user's resume.

        Returns:
            dict with 'url' and 'filename', or None if no resume
        """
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

    def _merge_fields(
        self,
        existing_fields: List[Dict[str, Any]],
        new_fields: List[Dict[str, Any]],
    ) -> List[Dict[str, Any]]:
        """
        Merge new fields with existing fields, using label as the key.

        New fields overwrite existing fields with the same label.
        Fields without labels are matched by selector.
        """
        # Build map from existing fields: label -> field (or selector as fallback)
        fields_by_key: Dict[str, Dict[str, Any]] = {}
        for field in existing_fields:
            key = field.get("label") or field.get("selector")
            if key:
                fields_by_key[key] = field

        # Update/add new fields
        for field in new_fields:
            key = field.get("label") or field.get("selector")
            if key:
                fields_by_key[key] = field

        return list(fields_by_key.values())

    async def _send_and_wait(
        self,
        user_id: str,
        command: Dict[str, Any],
        correlation_id: str,
        timeout_seconds: int,
    ) -> Dict[str, Any]:
        """
        Send command to extension and wait for response.

        Args:
            user_id: Target user's ID
            command: Command dict to send (must include correlation_id)
            correlation_id: ID to correlate request/response
            timeout_seconds: Response timeout in seconds

        Returns:
            Response dict from extension

        Raises:
            ValueError: If user is not connected
            TimeoutError: If extension doesn't respond in time
        """
        conn = extension_manager.get_connection(user_id)
        if not conn:
            raise ValueError(f"No extension connected for user {user_id}")

        # Create future for this correlation_id
        loop = asyncio.get_running_loop()
        future = loop.create_future()
        self._pending_responses[correlation_id] = future

        try:
            # Send command
            await conn.websocket.send_json(command)
            app_logger.debug(f"Sent extract_form command to extension for user {user_id}")

            # Wait for response with timeout
            return await asyncio.wait_for(future, timeout=timeout_seconds)
        finally:
            self._pending_responses.pop(correlation_id, None)

    def handle_response(self, correlation_id: str, response: Dict[str, Any]) -> bool:
        """
        Handle a form_structure response from the extension.

        Called by the WebSocket handler when a form_structure message is received.

        Args:
            correlation_id: The correlation ID from the message
            response: The full response dict

        Returns:
            True if the response was matched to a pending request
        """
        future = self._pending_responses.get(correlation_id)
        if not future:
            app_logger.warning(f"Received form_structure for unknown correlation_id: {correlation_id}")
            return False

        if not future.done():
            future.set_result(response)
            return True

        return False


# Singleton instance
auto_apply_manager = AutoApplyManager()
