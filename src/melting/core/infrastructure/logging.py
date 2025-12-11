import logging
import sys
import traceback

# Note: Cannot import from exceptions here as it would create a circular import
# since exceptions.py imports app_logger from this module

class UserContextFormatter(logging.Formatter):
    """Custom formatter that includes user context in log messages"""

    def format(self, record):
        # Get request ID - import here to avoid circular imports
        request_context = "req:--------"
        try:
            from melting.core.auth.user_context import get_request_id

            request_id = get_request_id()
            if request_id:
                # Use first 8 characters of request ID for logs
                short_request_id = request_id[:8].ljust(8, "-")
                request_context = f"req:{short_request_id}"

        except ImportError:  # noqa: ignore principle linter - graceful startup degradation
            # Expected during startup - module not loaded yet
            pass
        except Exception as e:
            # Unexpected error - write to stderr (can't use logger here!)
            sys.stderr.write(f"ERROR in log formatter (request_id): {e}\n")
            sys.stderr.write(traceback.format_exc())
            # Continue with fallback value

        # Get user context - import here to avoid circular imports
        user_context = "uid:--------"
        try:
            from melting.core.auth.user_context import get_current_user_id

            user_id = get_current_user_id()
            if user_id:
                # Use last 8 characters to show the unique random part (ULIDs have same timestamp prefix)
                short_user_id = (user_id[-8:] if len(user_id) > 8 else user_id).ljust(
                    8, "-"
                )
                user_context = f"uid:{short_user_id}"

        except ImportError:  # noqa: ignore principle linter - graceful startup degradation
            # Expected during startup - module not loaded yet
            pass
        except Exception as e:
            # Unexpected error - write to stderr
            sys.stderr.write(f"ERROR in log formatter (user_id): {e}\n")
            sys.stderr.write(traceback.format_exc())
            # Continue with fallback value

        # Add request and user context to the log record
        record.user_context = f"{request_context} {user_context}"

        return super().format(record)


def setup_logger(name, log_prefix="APP"):
    """Create stdout-only logger (cloud-native pattern, file capture via shell redirection)"""
    import os

    # Create logger
    logger = logging.getLogger(name)

    # Only configure if not already configured
    if not logger.handlers:
        # Respect LOG_LEVEL environment variable, default to INFO
        log_level_str = os.environ.get("LOG_LEVEL", "INFO").upper()  # noqa: ignore principle linter - env config
        log_level = getattr(logging, log_level_str, logging.INFO)
        logger.setLevel(log_level)

        # ONLY stdout handler (no FileHandler - file capture via shell redirection)
        handler = logging.StreamHandler(sys.stdout)
        formatter = UserContextFormatter(
            f"[{log_prefix}] %(user_context)s %(levelname)s: %(message)s"
        )
        handler.setFormatter(formatter)
        logger.addHandler(handler)

        # Prevent propagation to avoid duplicate logs
        logger.propagate = False

    return logger


# Create loggers with different prefixes to distinguish log types
app_logger = setup_logger("application", "APP")
prompt_logger = setup_logger("prompts", "PROMPT")

# Legacy compatibility - redirect all old loggers to app_logger
mapper_logger = app_logger
query_logger = app_logger
monitor_logger = app_logger


def log_exception(logger, message: str, exception: Exception):
    """Log an exception with stack trace"""
    logger.error(f"{message}: {exception}")
    logger.error(f"Stack trace:\n{traceback.format_exc()}")


def log_prompt_and_response(prompt: str, response: str, context: str = ""):
    """Log prompts and responses to prompt.log"""
    if context:
        prompt_logger.info(f"[{context}] USER PROMPT: {prompt}")
        prompt_logger.info(f"[{context}] RESPONSE: {response}")
    else:
        prompt_logger.info(f"USER PROMPT: {prompt}")
        prompt_logger.info(f"RESPONSE: {response}")


def log_conversation_event(event_type: str, data: dict, context: str = ""):
    """Log conversation events in a more readable format"""
    context_prefix = f"[{context}] " if context else ""

    if event_type == "conversation_start":
        prompt_logger.info(f"{'=' * 60}")
        prompt_logger.info(f"{context_prefix}CONVERSATION START")
        prompt_logger.info(f"👤 USER: {data.get('prompt', '')}")  # noqa: ignore principle linter - logging should not crash

    elif event_type == "tool_call":
        tool_name = data.get("name", "unknown")  # noqa: ignore principle linter - logging should not crash
        args = data.get("args", {})  # noqa: ignore principle linter - logging should not crash
        prompt_logger.info(f"🔧 TOOL CALL: {tool_name}({args})")

    elif event_type == "tool_result":
        tool_name = data.get("name", "unknown")  # noqa: ignore principle linter - logging should not crash
        result = data.get("result", "")  # noqa: ignore principle linter - logging should not crash
        # Truncate very long results for readability
        if len(str(result)) > 200:
            result = str(result)[:200] + "..."
        prompt_logger.info(f"✅ TOOL RESULT [{tool_name}]: {result}")

    elif event_type == "nested_llm":
        prompt = data.get("prompt", "")  # noqa: ignore principle linter - logging should not crash
        response = data.get("response", "")  # noqa: ignore principle linter - logging should not crash
        nested_context = data.get("nested_context", "")  # noqa: ignore principle linter - logging should not crash
        if nested_context:
            prompt_logger.info(f"🤖 NESTED LLM [{nested_context}]:")
        else:
            prompt_logger.info("🤖 NESTED LLM:")
        if prompt:
            prompt_logger.info(f"   📝 Prompt: {prompt}")
        if response:
            prompt_logger.info(f"   💬 Response: {response}")

    elif event_type == "final_response":
        response = data.get("response", "")  # noqa: ignore principle linter - logging should not crash
        prompt_logger.info(f"🤖 FINAL RESPONSE: {response}")
        prompt_logger.info(f"{'=' * 60}")

    elif event_type == "error":
        error_msg = data.get("error", "")  # noqa: ignore principle linter - logging should not crash
        prompt_logger.info(f"❌ ERROR: {error_msg}")

    elif event_type == "info":
        info_msg = data.get("message", "")  # noqa: ignore principle linter - logging should not crash
        prompt_logger.info(f"ℹ️  INFO: {info_msg}")


def clear_log_file(handler):
    """Clear log file - no-op for stdout handlers but kept for compatibility"""
    # For stdout handlers, this is a no-op since we can't "clear" stdout
    # This function is kept for backward compatibility
    pass


def log_exception_with_trace(
    logger: logging.Logger,
    message: str,
    exception: Exception,
    level: int = logging.ERROR,
) -> None:
    """
    Log an exception with full stack trace.

    Args:
        logger: The logger to use
        message: Context message for the error
        exception: The exception to log
        level: Logging level (default ERROR)
    """
    # Get the full stack trace
    tb_str = "".join(
        traceback.format_exception(type(exception), exception, exception.__traceback__)
    )

    # Log the message with exception info
    logger.log(level, f"{message}: {str(exception)}")
    logger.log(level, f"Exception type: {type(exception).__name__}")
    logger.log(level, f"Stack trace:\n{tb_str}")


# Global variable to store original loggers during test redirection
_original_app_logger = None
_original_prompt_logger = None


def redirect_loggers_for_tests():
    """
    Redirect app_logger and prompt_logger to null loggers for testing.
    This prevents test logs from polluting the application log files.
    """
    global app_logger, prompt_logger, _original_app_logger, _original_prompt_logger
    global mapper_logger, query_logger, monitor_logger

    # Store original handlers and settings
    _original_app_logger = {
        "handlers": app_logger.handlers[:],
        "level": app_logger.level,
        "disabled": app_logger.disabled,
    }
    _original_prompt_logger = {
        "handlers": prompt_logger.handlers[:],
        "level": prompt_logger.level,
        "disabled": prompt_logger.disabled,
    }

    # Disable the existing loggers in place so all references continue to work
    # Remove all handlers
    for handler in app_logger.handlers[:]:
        app_logger.removeHandler(handler)
    for handler in prompt_logger.handlers[:]:
        prompt_logger.removeHandler(handler)

    # Disable logging completely
    app_logger.setLevel(logging.CRITICAL + 1)
    app_logger.disabled = True
    prompt_logger.setLevel(logging.CRITICAL + 1)
    prompt_logger.disabled = True


def restore_loggers_after_tests():
    """
    Restore the original loggers after tests complete.
    """
    global app_logger, prompt_logger, _original_app_logger, _original_prompt_logger
    global mapper_logger, query_logger, monitor_logger

    if _original_app_logger is not None:
        # Restore app_logger in place
        app_logger.disabled = _original_app_logger["disabled"]
        app_logger.setLevel(_original_app_logger["level"])
        # Clear current handlers and restore originals
        for handler in app_logger.handlers[:]:
            app_logger.removeHandler(handler)
        for handler in _original_app_logger["handlers"]:
            app_logger.addHandler(handler)
        _original_app_logger = None

    if _original_prompt_logger is not None:
        # Restore prompt_logger in place
        prompt_logger.disabled = _original_prompt_logger["disabled"]
        prompt_logger.setLevel(_original_prompt_logger["level"])
        # Clear current handlers and restore originals
        for handler in prompt_logger.handlers[:]:
            prompt_logger.removeHandler(handler)
        for handler in _original_prompt_logger["handlers"]:
            prompt_logger.addHandler(handler)
        _original_prompt_logger = None
