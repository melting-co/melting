"""
AutoApplyManager - Orchestrates form extraction via browser extension.

Provides the backend logic for auto-apply features:
- Checking extension connection status
- Extracting form structure from job application pages
- Managing request/response correlation with the extension

Architecture:
    MCP Tool / API Route → AutoApplyManager → extension_websocket → Extension
"""

import asyncio
import uuid
from typing import Any, Dict

from melting.core.dao.companies_dao import companies_dao
from melting.core.dao.job_tracking_dao import job_tracking_dao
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
