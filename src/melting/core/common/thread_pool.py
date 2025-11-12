"""
Global Thread Pool Executor

This module provides a single shared thread pool executor for the entire application.
This avoids the overhead of creating multiple thread pools and ensures consistent
resource management.

The thread pool is used for:
- Blocking database operations (Databricks, Snowflake)
- Credential resolution that may block
- Other CPU-bound or blocking I/O operations that need to run in threads
"""

import atexit
import os
from concurrent.futures import ThreadPoolExecutor
from typing import Optional

from datalinx_demo.core.common.logging import app_logger

# Determine thread pool size based on environment or CPU count
from datalinx_demo.core.exceptions import SystemOperationException


def _get_thread_pool_size() -> int:
    """Get the appropriate thread pool size based on environment and system."""
    # Allow override via environment variable
    env_size = os.environ.get("DATALINX_THREAD_POOL_SIZE")
    if env_size:
        try:
            size = int(env_size)
            if size > 0:
                app_logger.info(f"Using thread pool size from environment: {size}")
                return size
        except ValueError as e:
            raise SystemOperationException(
                " Get Thread Pool Size failed: Invalid value",
                e
            )

    # Default: 2 * CPU count + 1 (good for mixed I/O and CPU tasks)
    cpu_count = os.cpu_count() or 4
    size = min(2 * cpu_count + 1, 32)  # Cap at 32 threads
    app_logger.info(f"Using default thread pool size: {size} (CPUs: {cpu_count})")
    return size


# Create the global thread pool executor
_thread_pool: Optional[ThreadPoolExecutor] = None
_thread_pool_size = _get_thread_pool_size()


def get_thread_pool() -> ThreadPoolExecutor:
    """
    Get the global thread pool executor.

    This executor is shared across the entire application and should be used
    for all blocking operations that need to run in threads.

    Returns:
        ThreadPoolExecutor: The global thread pool executor
    """
    global _thread_pool

    if _thread_pool is None:
        _thread_pool = LoggingThreadPoolExecutor(
            max_workers=_thread_pool_size, thread_name_prefix="datalinx-worker"
        )
        app_logger.info(f"Created global thread pool with {_thread_pool_size} workers")

        # Register cleanup on exit
        atexit.register(_cleanup_thread_pool)

    return _thread_pool


class LoggingThreadPoolExecutor(ThreadPoolExecutor):
    """Thread pool executor that logs when tasks are submitted."""

    def submit(self, fn, *args, **kwargs):
        """Submit a task to the thread pool with logging."""
        import inspect
        import threading

        # Get caller information for better logging
        frame = inspect.currentframe()
        if frame and frame.f_back:
            caller_file = frame.f_back.f_code.co_filename.split("/")[-1]
            caller_line = frame.f_back.f_lineno
            caller_func = frame.f_back.f_code.co_name
        else:
            caller_file = "unknown"
            caller_line = 0
            caller_func = "unknown"

        # Get current thread name
        current_thread = threading.current_thread().name

        # Log the task submission
        app_logger.info(
            f"Thread pool task submitted: caller={caller_file}:{caller_func}:{caller_line}, "
            f"current_thread={current_thread}, function={fn.__name__ if fn.__name__ else str(fn)}"
        )

        # Submit the task
        future = super().submit(fn, *args, **kwargs)

        # Add a callback to log when the task completes
        def log_completion(f):
            try:
                # Get the worker thread that executed the task
                import threading

                worker_thread = threading.current_thread().name

                if f.exception():
                    app_logger.error(
                        f"Thread pool task failed: function={fn.__name__ if fn.__name__ else str(fn)}, "
                        f"worker_thread={worker_thread}, error={f.exception()}",
                        exc_info=f.exception(),
                    )
                else:
                    app_logger.info(
                        f"Thread pool task completed: function={fn.__name__ if fn.__name__ else str(fn)}, "
                        f"worker_thread={worker_thread}"
                    )
            except Exception as e:
                # Log the logging error itself but don't let it break the thread pool
                raise SystemOperationException(
                    "Log Completion failed",
                    e
                )

        future.add_done_callback(log_completion)
        return future


def _cleanup_thread_pool():
    """Clean up the thread pool on application exit."""
    global _thread_pool

    if _thread_pool is not None:
        _thread_pool.shutdown(wait=True, cancel_futures=False)
        _thread_pool = None


# For backward compatibility and convenience
executor = get_thread_pool
