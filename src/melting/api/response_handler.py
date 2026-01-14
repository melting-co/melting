"""
Consistent response handling and error management for all API endpoints.

This module provides standardized patterns for:
- Success responses
- Error responses
- Exception handling
- Result processing
"""

# Response handling requires dynamic attribute checking

import traceback
from functools import wraps
from typing import Any, Dict, Optional

from fastapi import HTTPException

from melting.core.exceptions import (
    AuthenticationException,
    AuthorizationException,
    DataIntegrityException,
    ExternalServiceAuthException,
    RateLimitException,
    ResourceNotFoundException,
    SystemConfigurationException,
    SystemOperationException,
    ValidationException,
)
from melting.core.infrastructure.logging import app_logger

# Use standard logger for error handling across all response handlers
_app_logger = app_logger


class ResponseHandler:
    """Standardized response handler for all API endpoints"""

    @staticmethod
    def success(data: Any = None, message: str = "Success") -> Dict[str, Any]:
        """Standard success response format"""
        response = {"status": "success", "message": message}
        if data is not None:
            response["data"] = data
        return response

    @staticmethod
    def error(
        message: str, details: Optional[str] = None, status_code: int = 500
    ) -> HTTPException:
        """Standard error response format"""
        error_data = {"message": message}
        if details:
            error_data["details"] = details
        raise HTTPException(status_code=status_code, detail=error_data)

    @staticmethod
    def safe_get(data: Any, key: str, default: Any = None) -> Any:
        """Safely get a value from a dictionary with None checking"""
        if data is None or not isinstance(data, dict):
            return default
        return data.get(key, default)

    @staticmethod
    def safe_str(value: Any, default: str = "") -> str:
        """Safely convert any value to string"""
        if value is None:
            return default
        return str(value)

    @staticmethod
    def safe_contains(container: Any, item: str) -> bool:
        """Safely check if item is in container, handling None values"""
        if container is None:
            return False
        try:
            return item in str(container).lower()
        except (TypeError, AttributeError):
            return False


def handle_exceptions(*args, **kwargs):
    """
    Decorator for consistent exception handling across all endpoints.

    Standardizes error responses to use proper HTTP status codes with consistent JSON structure:
    - Successful responses: Return data directly (unchanged)
    - Error responses: HTTP 4xx/5xx with {"error": "...", "message": "..."}

    All errors are logged to the standard application logger.
    """

    # If called with a function as first argument, it's being used as @handle_exceptions
    if len(args) == 1 and callable(args[0]) and not kwargs:
        func = args[0]
        return _create_exception_wrapper(func)

    # Otherwise, it's being used as @handle_exceptions()
    def decorator(func):
        return _create_exception_wrapper(func)

    return decorator


def _handle_exception(exc, func_name):
    """
    Shared exception handling logic for both sync and async wrappers.
    Converts various exception types to appropriate HTTP responses.
    """
    import json

    if isinstance(exc, HTTPException):
        # Standardize HTTPException details to JSON format
        detail = exc.detail
        if isinstance(detail, str):
            # Convert string details to standard JSON structure
            standardized_detail = {"error": detail, "message": detail}
        else:
            # Assume it's already a dict, but ensure it has required fields
            standardized_detail = (
                detail if isinstance(detail, dict) else {"error": str(detail)}
            )
            if "message" not in standardized_detail:
                standardized_detail["message"] = standardized_detail.get(
                    "error", "An error occurred"
                )

        # Re-raise with standardized JSON structure
        raise HTTPException(status_code=exc.status_code, detail=standardized_detail)

    elif isinstance(exc, ValidationException):
        # Convert validation exceptions to 400 Bad Request
        # Check if the detail is a JSON string that should be preserved
        detail_obj = None
        if isinstance(exc.detail, str):
            # Try to parse as JSON regardless of format
            try:
                detail_obj = json.loads(exc.detail)
                # Verify it's a dict (not a list or primitive)
                if not isinstance(detail_obj, dict):
                    detail_obj = None
            except (json.JSONDecodeError, TypeError):
                # Not valid JSON, treat as regular string
                detail_obj = None

        if detail_obj:
            # Preserve the structured error object
            raise HTTPException(status_code=400, detail=detail_obj)
        else:
            # Regular string error - use category "Validation Error" and detail message
            raise HTTPException(
                status_code=400, detail={"error": "Validation Error", "message": exc.detail}
            )

    elif isinstance(exc, AuthenticationException):
        # Convert authentication exceptions to 401 Unauthorized
        raise HTTPException(
            status_code=401, detail={"error": "Authentication Error", "message": exc.detail}
        )

    elif isinstance(exc, AuthorizationException):
        # Convert authorization exceptions to 403 Forbidden
        raise HTTPException(
            status_code=403, detail={"error": "Authorization Error", "message": exc.detail}
        )

    elif isinstance(exc, ResourceNotFoundException):
        # Convert resource not found exceptions to 404 Not Found
        raise HTTPException(
            status_code=404, detail={"error": "Resource Not Found", "message": exc.detail}
        )

    elif isinstance(exc, RateLimitException):
        # Convert rate limit exceptions to 429 Too Many Requests
        headers = {}
        if exc.retry_after:
            headers["Retry-After"] = str(exc.retry_after)
        raise HTTPException(
            status_code=429,
            detail={
                "error": "Rate Limit Exceeded",
                "message": exc.detail,
                "retry_after": exc.retry_after,
            },
            headers=headers,
        )

    elif isinstance(exc, ExternalServiceAuthException):
        # External service requires re-authentication (e.g., Gmail token revoked)
        # Use 400 (not 401) to avoid triggering app logout - 401 means "authenticate with our app"
        # The error_code tells the frontend which external service needs reconnection
        raise HTTPException(
            status_code=400,
            detail={
                "error": "External Service Auth Required",
                "error_code": f"{exc.service}_reauth_required",
                "service": exc.service,
                "message": exc.detail,
            },
        )

    elif isinstance(
        exc,
        (
            SystemConfigurationException,
            DataIntegrityException,
            SystemOperationException,
        ),
    ):
        # Convert system-level exceptions to 500 Internal Server Error
        # Log these as errors since they represent system problems
        error_msg = f"System error in {func_name}: {exc.detail}"
        _app_logger.error(f"{error_msg}\n{traceback.format_exc()}")

        raise HTTPException(
            status_code=500,
            detail={
                "error": "Internal server error",
                "message": "An internal system error occurred. Please contact support.",
            },
        )

    else:
        # Generic exception handling
        error_msg = f"Error in {func_name}: {str(exc)}"
        _app_logger.error(f"{error_msg}\n{traceback.format_exc()}")

        # Always raise as HTTP 500 with standardized JSON structure
        raise HTTPException(
            status_code=500,
            detail={
                "error": str(exc),
                "message": f"Internal server error in {func_name}",
                "function": func_name,
            },
        )


def _create_exception_wrapper(func):
    """Create the actual exception wrapper for a function"""

    @wraps(func)
    async def async_wrapper(*args, **kwargs):
        try:
            return await func(*args, **kwargs)
        except Exception as exc:
            _handle_exception(exc, func.__name__)

    @wraps(func)
    def sync_wrapper(*args, **kwargs):
        try:
            return func(*args, **kwargs)
        except Exception as exc:
            _handle_exception(exc, func.__name__)

    # Return the appropriate wrapper based on whether the function is async
    import asyncio

    if asyncio.iscoroutinefunction(func):
        return async_wrapper
    else:
        return sync_wrapper


def process_openai_response(response: Any) -> str:
    """Safely process OpenAI response content"""
    if response is None:
        return "(No response)"

    # Handle empty string
    if response == "":
        return "(Empty response)"

    # Handle OpenAI message object
    if hasattr(response, "content"):
        content = getattr(response, "content", None)
        if content is None or content == "":
            return "(No response text)"
        return ResponseHandler.safe_str(content, "(No response text)")

    # Handle dict-like response
    if isinstance(response, dict):
        content = response.get("content")
        if content is None or content == "":
            return "(No response text)"
        return ResponseHandler.safe_str(content, "(No response text)")

    # Handle direct string/value
    response_str = ResponseHandler.safe_str(response, "(No response text)")
    if response_str.strip() == "":
        return "(Empty response)"

    return response_str


def structured_response(func):
    """
    Decorator to mark functions that legitimately return structured response dictionaries.

    This decorator should ONLY be used for functions that:
    1. Execute pipeline tools and must return their response format unchanged
    2. Provide inter-service communication responses (e.g., data plane to control plane)
    3. Aggregate tool responses for agent consumption
    4. Provide compatibility layers between different system components

    Functions marked with this decorator will be skipped by the fallback scanner's
    error_dict detection, as they have a legitimate need to return dictionaries
    with {"status": "failed", ...} format for system integration purposes.

    Example:
        @structured_response
        async def execute_tool(self, tool_name: str, params: dict):
            result = await tool.execute(params)
            return result  # May contain {"status": "failed", ...}

    WARNING: Do not use this decorator to bypass error handling requirements.
    Only use it when structured response format compatibility is required.
    """
    # Mark the function with an attribute the scanner can detect
    func._structured_response = True
    return func


def process_tool_result(result: Any) -> str:
    """Safely process MCP tool call results"""
    if result is None:
        return "Tool executed successfully (no return value)"

    # Handle FastMCP CallToolResult format
    if hasattr(result, "structured_content") and result.structured_content:
        # FastMCP v2.x returns CallToolResult with structured_content
        import json

        text_content = json.dumps(result.structured_content)
    elif hasattr(result, "content") and hasattr(result, "__iter__"):
        # Handle content array format
        try:
            if len(result.content) > 0 and hasattr(result.content[0], "text"):
                text_content = str(result.content[0].text)
            else:
                text_content = (
                    str(result.content[0]) if len(result.content) > 0 else str(result)
                )
        except (IndexError, AttributeError):
            text_content = str(result)
    elif hasattr(result, "__iter__") and not isinstance(result, str):
        # Handle list of results
        try:
            if len(result) > 0 and hasattr(result[0], "text"):
                text_content = str(result[0].text)
            elif len(result) > 0:
                text_content = str(result[0])
            else:
                text_content = str(result)
        except (IndexError, AttributeError):
            text_content = str(result)
    else:
        text_content = str(result)

    # Try to parse as JSON and validate the status field
    try:
        import json

        parsed = json.loads(text_content)
        if isinstance(parsed, dict) and "status" in parsed:
            status = parsed.get("status")
            # Validate that status is correctly set to "success" or "failed"
            if status not in ["success", "failed"]:
                raise ValidationException(
                    f"Invalid tool result: status must be 'success' or 'failed', got '{status}'"
                )
            # Return the raw result - don't modify it
            return text_content
        else:
            # No status field or not a dict - return as-is
            return text_content
    except (json.JSONDecodeError, ValueError) as e:
        if isinstance(e, ValueError):
            # Re-raise validation errors
            raise e
        # Not JSON, return as-is
        return text_content
