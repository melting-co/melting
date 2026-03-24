"""
Response Handler - V2

Consistent response handling and error management for API endpoints.

Provides:
- handle_exceptions decorator for standardized exception → HTTP response mapping
- ResponseHandler class with success/error helpers

Usage:
    from melting.api.response_handler import handle_exceptions, ResponseHandler

    @router.get("/items/{id}")
    @handle_exceptions
    async def get_item(id: str):
        item = await item_manager.get(id)
        return ResponseHandler.success(item)
"""

import json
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
from melting.infra.logging import app_logger
from melting.infra.sentry import capture_exception_with_context


class ResponseHandler:
    """Standardized response helpers for API endpoints."""

    @staticmethod
    def success(data: Any = None, message: str = "Success") -> Dict[str, Any]:
        """
        Standard success response format.

        Args:
            data: Response payload
            message: Success message

        Returns:
            {"status": "success", "message": "...", "data": ...}
        """
        response = {"status": "success", "message": message}
        if data is not None:
            response["data"] = data
        return response

    @staticmethod
    def error(
        message: str, details: Optional[str] = None, status_code: int = 500
    ) -> HTTPException:
        """
        Raise a standardized error response.

        Args:
            message: Error message
            details: Additional error details
            status_code: HTTP status code

        Raises:
            HTTPException with standardized error format
        """
        error_data = {"message": message}
        if details:
            error_data["details"] = details
        raise HTTPException(status_code=status_code, detail=error_data)


def handle_exceptions(*args, **kwargs):
    """
    Decorator for consistent exception handling across API endpoints.

    Converts application exceptions to appropriate HTTP responses:
    - ValidationException → 400 Bad Request
    - AuthenticationException → 401 Unauthorized
    - AuthorizationException → 403 Forbidden
    - ResourceNotFoundException → 404 Not Found
    - RateLimitException → 429 Too Many Requests
    - ExternalServiceAuthException → 400 (with reauth error_code)
    - SystemOperationException, etc. → 500 Internal Server Error

    Usage:
        @router.get("/items")
        @handle_exceptions
        async def list_items():
            ...

        # Or with parentheses:
        @router.get("/items")
        @handle_exceptions()
        async def list_items():
            ...
    """
    # If called with a function as first argument, it's @handle_exceptions
    if len(args) == 1 and callable(args[0]) and not kwargs:
        func = args[0]
        return _create_exception_wrapper(func)

    # Otherwise, it's @handle_exceptions()
    def decorator(func):
        return _create_exception_wrapper(func)

    return decorator


def _create_exception_wrapper(func):
    """Create the actual exception wrapper for a function."""
    import asyncio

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

    if asyncio.iscoroutinefunction(func):
        return async_wrapper
    else:
        return sync_wrapper


def _handle_exception(exc: Exception, func_name: str) -> None:
    """
    Convert exception to appropriate HTTP response.

    Maps application exceptions to HTTP status codes with consistent JSON format:
    {"error": "Category", "message": "User-friendly message"}
    """
    if isinstance(exc, HTTPException):
        # Standardize HTTPException details to JSON format
        detail = exc.detail
        if isinstance(detail, str):
            standardized_detail = {"error": detail, "message": detail}
        else:
            standardized_detail = (
                detail if isinstance(detail, dict) else {"error": str(detail)}
            )
            if "message" not in standardized_detail:
                standardized_detail["message"] = standardized_detail.get(
                    "error", "An error occurred"
                )
        raise HTTPException(status_code=exc.status_code, detail=standardized_detail)

    elif isinstance(exc, ValidationException):
        # 400 Bad Request
        detail_obj = None
        if isinstance(exc.detail, str):
            try:
                detail_obj = json.loads(exc.detail)
                if not isinstance(detail_obj, dict):
                    detail_obj = None
            except (json.JSONDecodeError, TypeError):
                detail_obj = None

        if detail_obj:
            raise HTTPException(status_code=400, detail=detail_obj)
        else:
            raise HTTPException(
                status_code=400,
                detail={"error": "Validation Error", "message": exc.detail},
            )

    elif isinstance(exc, AuthenticationException):
        # 401 Unauthorized
        raise HTTPException(
            status_code=401,
            detail={"error": "Authentication Error", "message": exc.detail},
        )

    elif isinstance(exc, AuthorizationException):
        # 403 Forbidden
        raise HTTPException(
            status_code=403,
            detail={"error": "Authorization Error", "message": exc.detail},
        )

    elif isinstance(exc, ResourceNotFoundException):
        # 404 Not Found
        raise HTTPException(
            status_code=404,
            detail={"error": "Resource Not Found", "message": exc.detail},
        )

    elif isinstance(exc, RateLimitException):
        # 429 Too Many Requests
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
        # 400 (not 401 to avoid triggering app logout)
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
        (SystemConfigurationException, DataIntegrityException, SystemOperationException),
    ):
        # 500 Internal Server Error (already logged by exception __init__)
        app_logger.error(f"System error in {func_name}: {exc.detail}\n{traceback.format_exc()}")
        capture_exception_with_context(exc, function_name=func_name)
        raise HTTPException(
            status_code=500,
            detail={
                "error": "Internal server error",
                "message": "An internal system error occurred. Please contact support.",
            },
        )

    else:
        # Generic exception → 500
        app_logger.error(f"Error in {func_name}: {str(exc)}\n{traceback.format_exc()}")
        capture_exception_with_context(exc, function_name=func_name)
        raise HTTPException(
            status_code=500,
            detail={
                "error": str(exc),
                "message": f"Internal server error in {func_name}",
            },
        )
