"""
Central exception definitions for the melting application.

This module provides standardized exception classes for different error scenarios.
"""

import os
from typing import Optional

from melting.core.infrastructure.logging import app_logger, log_exception_with_trace


class AuthenticationException(Exception):
    """
    Exception for authentication errors that should return 401 Unauthorized.

    This exception is used when the user needs to authenticate (login) to access
    a resource. Examples include:
    - No active session
    - Invalid credentials
    - Expired session/token
    - Missing authentication headers

    The exception detail should contain a user-friendly error message.
    """

    def __init__(self, detail: str):
        super().__init__(detail)
        self.detail = detail


class AuthorizationException(Exception):
    """
    Exception for authorization errors that should return 403 Forbidden.

    This exception is used when the user is authenticated but does not have
    permission to access a resource or perform an action. Examples include:
    - Admin access required
    - Super admin access required
    - User doesn't have permission for workspace
    - Role-based access control failures

    The exception detail should contain a user-friendly error message.
    """

    def __init__(self, detail: str):
        super().__init__(detail)
        self.detail = detail


class ValidationException(Exception):
    """
    Exception for validation errors that should return 400 Bad Request.

    This exception is used when the user provides invalid input but the system
    is otherwise functioning correctly. Examples include:
    - Duplicate names that violate uniqueness constraints
    - Invalid field names or values provided by user
    - Missing required fields in user input
    - Format validation failures for user-provided data

    The exception detail should contain a user-friendly error message.
    """

    def __init__(self, detail: str):
        super().__init__(detail)
        self.detail = detail


class SystemConfigurationException(Exception):
    """
    Exception for system configuration problems that should return 500 Internal Server Error.

    This exception is used when the system is not properly configured or missing
    required resources. Examples include:
    - No workspace selected
    - Missing database configuration
    - Missing system files or directories
    - Workspace not properly initialized

    These are system-level issues that need to be logged and fixed by administrators.
    """

    def __init__(self, detail: str, exception: Optional[Exception] = None):
        # Determine if we're in production based on environment
        is_production = os.environ.get("ENVIRONMENT", "").lower() in ["production", "prod"]  # noqa: ignore principle linter - env config

        # Automatically log the system configuration error
        if exception:
            app_logger.error(
                f"System configuration error: {detail}", exc_info=exception
            )
        else:
            app_logger.error(f"System configuration error: {detail}")
        
        # In production, sanitize the error message
        if is_production:
            sanitized_detail = "System configuration error. Please contact your administrator."
        else:
            sanitized_detail = detail
            
        super().__init__(sanitized_detail)
        self.detail = sanitized_detail
        self.original_detail = detail


class DataIntegrityException(Exception):
    """
    Exception for data integrity problems that should return 500 Internal Server Error.

    This exception is used when system data is corrupted or in an invalid state.
    Examples include:
    - YAML parsing errors (file corruption)
    - Invalid mapping structure in system files
    - Database constraint violations due to system bugs
    - Missing required system data

    These are serious system integrity issues that need immediate attention.
    """

    def __init__(self, detail: str):
        super().__init__(detail)
        self.detail = detail


class ResourceNotFoundException(Exception):
    """
    Exception for missing resources that should return 404 Not Found.

    This exception is used when a requested resource doesn't exist.
    Examples include:
    - Audience not found
    - Mapping file not found
    - Table not found in mapping structure
    - Workspace not found

    These indicate the user is trying to access something that doesn't exist.
    """

    def __init__(self, detail: str):
        super().__init__(detail)
        self.detail = detail


class RateLimitException(Exception):
    """
    Exception for rate limit violations that should return 429 Too Many Requests.

    This exception is used when a user or IP exceeds the allowed rate limit.
    Examples include:
    - Too many login attempts
    - Excessive API calls
    - Bulk operation limits exceeded

    The exception should include retry_after information when possible.
    """

    def __init__(self, detail: str, retry_after: Optional[int] = None):
        super().__init__(detail)
        self.detail = detail
        self.retry_after = retry_after


class SystemOperationException(Exception):
    """
    Exception for system operation failures that should return 500 Internal Server Error.

    This exception is used when system operations fail due to internal errors.
    Examples include:
    - Code generation failures
    - Database operation failures
    - File I/O errors
    - LLM service failures

    These are internal system failures that need to be logged and investigated.
    
    IMPORTANT: Always pass the nested exception as the second parameter to ensure
    proper logging of the full error details and stack trace.
    """

    def __init__(self, detail: str, exception: Optional[Exception] = None):
        # Determine if we're in production based on environment
        is_production = os.environ.get("ENVIRONMENT", "").lower() in ["production", "prod"]  # noqa: ignore principle linter - env config

        # Always log the full details internally
        if exception:
            # Log full exception details with stack trace
            log_exception_with_trace(
                app_logger, f"System operation error: {detail}", exception
            )
            # Also log the original exception message if not already in detail
            if str(exception) and str(exception) not in detail:
                app_logger.error(f"Original exception: {str(exception)}")
        else:
            app_logger.error(f"System operation error: {detail}")
            app_logger.warning("SystemOperationException created without nested exception - consider passing the original exception for better debugging")
        
        # In production, sanitize the error message shown to users
        if is_production:
            # Generic error message for production
            sanitized_detail = "An internal error occurred. Please contact support if this persists."
            # Add request ID if available for support reference
            request_id = os.environ.get("REQUEST_ID", "")  # noqa: ignore principle linter - env config
            if request_id:
                sanitized_detail += f" Reference: {request_id}"
        else:
            # In development, show the full detail
            sanitized_detail = detail
        
        super().__init__(sanitized_detail)
        self.detail = sanitized_detail
        self.original_detail = detail  # Keep original for internal use
        self.original_exception = exception


class CredentialConfigurationException(Exception):
    """
    Exception for credential configuration errors that require user action.

    This exception is used when database credentials are misconfigured and need
    to be updated by the user. The UI should handle this specially to show
    the appropriate configuration dialog.

    The error_code helps the UI determine which configuration screen to show.
    """

    def __init__(self, error_code: str, detail: str):
        super().__init__(detail)
        self.error_code = error_code
        self.detail = detail
        # Log as warning since this is a user configuration issue
        app_logger.warning(f"Credential configuration error ({error_code}): {detail}")


class WaitForTokenRefreshException(Exception):
    """
    Exception for OAuth token refresh scenarios that require retry.

    This exception is used when an OAuth token has expired and needs to be
    refreshed from the filesystem. This is a transient condition that should
    be retried automatically by the caller.

    Examples include:
    - Snowflake SPCS OAuth token needs refresh
    - Token rotation in progress
    - 401 responses that can be retried with fresh token

    This is a retryable exception - the caller should wait briefly and retry
    the operation, as the token refresh happens automatically in the background.
    """

    def __init__(self, detail: str = "OAuth token refresh required"):
        super().__init__(detail)
        self.detail = detail
        # Log as info since this is expected during normal token rotation
        app_logger.info(f"Token refresh required: {detail}")


class ExternalServiceAuthException(Exception):
    """
    Exception for external service authentication failures that require user action.

    This exception is used when an external service (Gmail, Apollo, etc.) returns
    an authentication error that cannot be automatically resolved. The user needs
    to re-authenticate with the external service.

    Examples include:
    - Gmail refresh token revoked (invalid_grant error)
    - Gmail access revoked by user
    - OAuth token expired and cannot be refreshed

    The error_code helps the frontend determine which service needs re-authentication.
    """

    def __init__(self, service: str, detail: str):
        super().__init__(detail)
        self.service = service
        self.detail = detail
        app_logger.warning(f"External service auth failed ({service}): {detail}")
