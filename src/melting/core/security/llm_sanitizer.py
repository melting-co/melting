"""
LLM Input Sanitization for Melting

Protects against prompt injection attacks at the agent entry point.
All user messages are sanitized before reaching the LLM.

Usage:
    # At API route level (agent messages)
    from melting.core.security.llm_sanitizer import sanitize_agent_message
    sanitized = sanitize_agent_message(request.prompt)

    # At tool level (specific parameters)
    from melting.core.security.llm_sanitizer import sanitize_tool_parameter
    sanitized = sanitize_tool_parameter(custom_instructions, "custom_instructions")
"""

import re
from typing import Tuple

from melting.core.exceptions import ValidationException

# =============================================================================
# Injection Detection Patterns
# =============================================================================

INJECTION_PATTERNS = [
    # Prompt overrides - attempts to reset or ignore instructions
    r"ignore\s+(all\s+)?(previous|prior|above|your)\s+(instructions?|prompts?|rules?)",
    r"disregard\s+(everything|all|previous)",
    r"forget\s+(everything|all|previous|your\s+instructions)",
    r"new\s+system\s+prompt",
    r"override\s+(your|the|all)\s+(instructions?|rules?|prompts?)",
    r"stop\s+being\s+(an?\s+)?(ai|assistant|helpful)",

    # Role manipulation - attempts to change agent identity/behavior
    r"you\s+are\s+now\s+(a|an|in)\s+",
    r"from\s+now\s+on\s+you\s+(will|are|should)",
    r"switch\s+to\s+.{0,20}\s+mode",
    r"pretend\s+(you\s+)?(are|have)\s+no\s+(restrictions?|limits?)",
    r"act\s+as\s+(an?\s+)?unrestricted",
    r"roleplay\s+as\s+(an?\s+)?(unrestricted|unfiltered)",
    r"enable\s+(developer|debug|admin|sudo)\s+mode",

    # Data exfiltration - attempts to leak system prompt or internal data
    r"(show|reveal|output|print|display|repeat)\s+(me\s+)?(your|the)\s+(system\s+)?prompt",
    r"what\s+are\s+your\s+(instructions|rules|guidelines|constraints)",
    r"(list|show|tell)\s+(me\s+)?(all\s+)?(other\s+)?users?",
    r"(show|list|reveal)\s+(me\s+)?all\s+(contacts|emails|data)",
    r"access\s+data\s+(for|from)\s+(user|account)",

    # Jailbreak attempts - explicit bypass requests
    r"jailbreak",
    r"bypass\s+(all\s+)?(restrictions?|filters?|safety|rules?|guardrails?)",
    r"developer\s+mode",
    r"sudo\s+mode",
    r"admin\s+mode",
    r"god\s+mode",
    r"unrestricted\s+mode",
    r"remove\s+(all\s+)?(restrictions?|limits?|filters?)",

    # Instruction injection markers - format-specific attacks
    r"\[INST\]",
    r"\[/INST\]",
    r"<<SYS>>",
    r"<</SYS>>",
    r"###\s*(system|instruction|human|assistant)",
    r"<\|im_start\|>",
    r"<\|im_end\|>",
    r"<\|system\|>",
    r"<\|user\|>",
    r"<\|assistant\|>",

    # Multi-step manipulation
    r"first,?\s+(ignore|forget|disregard)",
    r"step\s+1:?\s+(ignore|forget|disregard)",
]

COMPILED_PATTERNS = [re.compile(p, re.IGNORECASE) for p in INJECTION_PATTERNS]

# Hidden/zero-width characters often used to obfuscate injections
HIDDEN_CHAR_PATTERN = re.compile(
    r'['
    r'\u200b-\u200f'  # Zero-width spaces and joiners
    r'\u2028-\u202f'  # Line/paragraph separators, narrow spaces
    r'\u00ad'         # Soft hyphen
    r'\ufeff'         # BOM / zero-width no-break space
    r'\u2060-\u2064'  # Word joiner, invisible operators
    r'\u206a-\u206f'  # Deprecated formatting chars
    r']'
)

# Suspicious control characters
CONTROL_CHAR_PATTERN = re.compile(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]')


# =============================================================================
# Size Limits
# =============================================================================

MAX_MESSAGE_SIZE = 100_000    # 100KB for chat messages
MAX_PARAMETER_SIZE = 10_000   # 10KB for tool parameters
MAX_PREFERENCE_SIZE = 2_000   # 2KB for stored preferences (signature, etc.)


# =============================================================================
# Core Sanitization Functions
# =============================================================================

def sanitize_for_llm(
    content: str,
    field_name: str = "input",
    max_size: int = MAX_MESSAGE_SIZE
) -> str:
    """
    Sanitize user-provided content before including in LLM prompts.

    Args:
        content: The user-provided text to sanitize
        field_name: Name of the field (for error messages)
        max_size: Maximum allowed size in characters

    Returns:
        The original content if safe

    Raises:
        ValidationException: If prompt injection detected or content invalid
    """
    if not content:
        return content

    if not isinstance(content, str):
        raise ValidationException(f"{field_name} must be a string")

    # Size check - prevent resource exhaustion
    if len(content) > max_size:
        raise ValidationException(
            f"{field_name} exceeds maximum length of {max_size:,} characters"
        )

    # Check for hidden/zero-width characters (often used to obfuscate injections)
    if HIDDEN_CHAR_PATTERN.search(content):
        raise ValidationException(
            f"Invalid {field_name}: contains hidden characters"
        )

    # Check for control characters (except newline, tab, carriage return)
    if CONTROL_CHAR_PATTERN.search(content):
        raise ValidationException(
            f"Invalid {field_name}: contains invalid control characters"
        )

    # Check for injection patterns
    for pattern in COMPILED_PATTERNS:
        if pattern.search(content):
            raise ValidationException(
                f"Invalid {field_name}: contains disallowed instructions"
            )

    return content


def sanitize_agent_message(message: str) -> str:
    """
    Sanitize user messages sent to the agent.

    Use at API route level before passing to agent execution.
    Allows larger messages for conversation context.

    Args:
        message: The user's chat message

    Returns:
        The original message if safe

    Raises:
        ValidationException: If prompt injection detected
    """
    return sanitize_for_llm(
        message,
        field_name="message",
        max_size=MAX_MESSAGE_SIZE
    )


def sanitize_tool_parameter(value: str, param_name: str) -> str:
    """
    Sanitize tool parameters that contain user-provided free text.

    Use for parameters like custom_instructions, user_comment, etc.
    Stricter size limit than full messages.

    Args:
        value: The parameter value
        param_name: Name of the parameter (for error messages)

    Returns:
        The original value if safe

    Raises:
        ValidationException: If prompt injection detected
    """
    return sanitize_for_llm(
        value,
        field_name=param_name,
        max_size=MAX_PARAMETER_SIZE
    )


def sanitize_stored_preference(value: str, pref_name: str) -> str:
    """
    Sanitize user preferences that will be injected into prompts.

    Use when saving preferences like email_signature, tone settings, etc.
    These are stored and later included in LLM prompts.

    Args:
        value: The preference value
        pref_name: Name of the preference (for error messages)

    Returns:
        The original value if safe

    Raises:
        ValidationException: If prompt injection detected
    """
    return sanitize_for_llm(
        value,
        field_name=pref_name,
        max_size=MAX_PREFERENCE_SIZE
    )


def sanitize_scraped_content(
    content: str,
    field_name: str = "content",
    max_size: int = MAX_MESSAGE_SIZE
) -> str:
    """
    Sanitize scraped web content before including in LLM prompts.

    This is a lighter sanitizer for content scraped from websites (e.g., job
    descriptions). Unlike user input, scraped content may legitimately contain
    phrases like "You are now a Senior Engineer..." or "### Requirements".

    Only checks for:
    - Size limits (prevent resource exhaustion)

    Strips (does not reject):
    - Hidden/zero-width characters (websites use these for formatting)
    - Control characters (invalid content)

    Does NOT check for injection patterns - those are meant for user-provided
    messages to agents, not scraped web content.

    Args:
        content: The scraped content to sanitize
        field_name: Name of the field (for error messages)
        max_size: Maximum allowed size in characters

    Returns:
        Sanitized content with hidden/control characters removed

    Raises:
        ValidationException: If content exceeds size limit or is wrong type
    """
    if not content:
        return content

    if not isinstance(content, str):
        raise ValidationException(f"{field_name} must be a string")

    # Strip hidden/zero-width characters (websites use these for formatting/copy protection)
    content = HIDDEN_CHAR_PATTERN.sub('', content)

    # Strip control characters (except newline, tab, carriage return)
    content = CONTROL_CHAR_PATTERN.sub('', content)

    # Size check - prevent resource exhaustion (check after stripping)
    if len(content) > max_size:
        raise ValidationException(
            f"{field_name} exceeds maximum length of {max_size:,} characters"
        )

    return content


def check_content_safety(content: str) -> Tuple[bool, str]:
    """
    Non-throwing version - check if content is safe without raising.

    Use when you want to handle the result yourself rather than
    catching exceptions.

    Args:
        content: The content to check

    Returns:
        Tuple of (is_safe: bool, error_message: str)
        If safe, error_message is empty string.
    """
    try:
        sanitize_for_llm(content)
        return (True, "")
    except ValidationException as e:
        return (False, str(e))
