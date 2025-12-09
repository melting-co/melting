"""Module tests for global thread pool executor."""

import asyncio
import time
import pytest
from unittest.mock import patch, MagicMock
from melting.core.infrastructure.thread_pool import (
    get_thread_pool,
    LoggingThreadPoolExecutor,
    _get_thread_pool_size
)


def test_thread_pool_singleton():
    """Test that get_thread_pool returns the same instance."""
    pool1 = get_thread_pool()
    pool2 = get_thread_pool()

    assert pool1 is pool2, "Thread pool should be a singleton"
    assert isinstance(pool1, LoggingThreadPoolExecutor), "Should be LoggingThreadPoolExecutor instance"


def test_thread_pool_execution():
    """Test that thread pool can execute tasks."""
    pool = get_thread_pool()

    # Test simple function execution
    def simple_task(x, y):
        return x + y

    future = pool.submit(simple_task, 10, 20)
    result = future.result(timeout=5)

    assert result == 30, f"Expected 30, got {result}"


def test_thread_pool_async_execution():
    """Test that thread pool can execute async tasks via asyncio.run."""
    pool = get_thread_pool()

    async def async_task(x, y):
        await asyncio.sleep(0.1)  # Simulate async work
        return x * y

    # Submit async task to thread pool
    future = pool.submit(asyncio.run, async_task(5, 6))
    result = future.result(timeout=5)

    assert result == 30, f"Expected 30, got {result}"


def test_thread_pool_logging():
    """Test that thread pool logs task submission and completion."""
    from melting.core.infrastructure.logging import app_logger

    with patch.object(app_logger, 'info') as mock_info:
        pool = get_thread_pool()

        def dummy_task():
            return "done"

        future = pool.submit(dummy_task)
        result = future.result(timeout=5)

        # Wait a bit for the completion callback to fire
        time.sleep(0.1)

        # Check that logging occurred
        assert mock_info.called, "Logger should have been called"

        # Check for submission log
        submission_logged = False
        completion_logged = False

        for call in mock_info.call_args_list:
            call_str = str(call)
            if "Thread pool task submitted" in call_str:
                submission_logged = True
            if "Thread pool task completed" in call_str:
                completion_logged = True

        assert submission_logged, "Task submission should be logged"
        assert completion_logged, "Task completion should be logged"


def test_thread_pool_error_handling():
    """Test that thread pool handles errors properly."""
    pool = get_thread_pool()

    def failing_task():
        raise ValueError("Test error")

    future = pool.submit(failing_task)

    # Should not raise immediately
    assert future is not None

    # Should raise when result is accessed
    with pytest.raises(ValueError, match="Test error"):
        future.result(timeout=5)


def test_thread_pool_error_logging():
    """Test that thread pool logs errors properly."""
    from melting.core.infrastructure.logging import app_logger

    with patch.object(app_logger, 'error') as mock_error:
        pool = get_thread_pool()

        def failing_task():
            raise ValueError("Test error")

        future = pool.submit(failing_task)

        # Try to get result (will raise)
        try:
            future.result(timeout=5)
        except ValueError:
            pass

        # Wait for error callback
        time.sleep(0.1)

        # Check that error was logged
        assert mock_error.called, "Error should have been logged"

        # Verify error message contains relevant info
        logged = False
        for call in mock_error.call_args_list:
            call_str = str(call)
            if "Thread pool task failed" in call_str:
                logged = True
                break

        assert logged, "Task failure should be logged"


def test_thread_pool_multiple_tasks():
    """Test that thread pool can handle multiple concurrent tasks."""
    pool = get_thread_pool()

    def task_with_delay(task_id, delay):
        time.sleep(delay)
        return f"Task {task_id} completed"

    # Submit multiple tasks
    futures = []
    for i in range(5):
        future = pool.submit(task_with_delay, i, 0.1)
        futures.append(future)

    # Wait for all to complete
    results = [f.result(timeout=10) for f in futures]

    assert len(results) == 5, f"Expected 5 results, got {len(results)}"
    for i, result in enumerate(results):
        assert result == f"Task {i} completed", f"Unexpected result: {result}"


def test_get_thread_pool_size_default():
    """Test default thread pool size calculation."""
    import os

    # Clear environment variable
    with patch.dict(os.environ, {}, clear=True):
        size = _get_thread_pool_size()

        # Should be 2 * CPU count + 1, capped at 32
        cpu_count = os.cpu_count() or 4
        expected = min(2 * cpu_count + 1, 32)

        assert size == expected, f"Expected {expected}, got {size}"
        assert size <= 32, "Thread pool size should be capped at 32"


def test_get_thread_pool_size_from_env():
    """Test thread pool size from environment variable."""
    import os

    # Set custom size via environment
    with patch.dict(os.environ, {'MELTING_THREAD_POOL_SIZE': '16'}):
        size = _get_thread_pool_size()
        assert size == 16, f"Expected 16, got {size}"


def test_get_thread_pool_size_invalid_env():
    """Test thread pool size with invalid environment variable."""
    import os
    from melting.core.exceptions import SystemOperationException

    # Set invalid value
    with patch.dict(os.environ, {'MELTING_THREAD_POOL_SIZE': 'invalid'}):
        with pytest.raises(SystemOperationException):
            _get_thread_pool_size()


def test_get_thread_pool_size_zero_env():
    """Test thread pool size with zero value (should use default)."""
    import os

    # Set zero value (should use default)
    with patch.dict(os.environ, {'MELTING_THREAD_POOL_SIZE': '0'}):
        size = _get_thread_pool_size()

        # Should use default calculation
        cpu_count = os.cpu_count() or 4
        expected = min(2 * cpu_count + 1, 32)

        assert size == expected, f"Expected default {expected}, got {size}"


def test_logging_executor_caller_info():
    """Test that LoggingThreadPoolExecutor captures caller information."""
    from melting.core.infrastructure.logging import app_logger

    with patch.object(app_logger, 'info') as mock_info:
        pool = get_thread_pool()

        def test_function():
            return "result"

        # Submit from this specific line for verification
        future = pool.submit(test_function)
        result = future.result(timeout=5)

        # Check that caller info was logged
        assert mock_info.called, "Logger should have been called"

        # Verify caller information is present
        caller_logged = False
        for call in mock_info.call_args_list:
            call_str = str(call)
            if "caller=" in call_str and "test_thread_pool.py" in call_str:
                caller_logged = True
                break

        assert caller_logged, "Caller information should be logged"


def test_thread_pool_concurrent_access():
    """Test thread pool with concurrent access from multiple threads."""
    import threading

    pool = get_thread_pool()
    results = []
    errors = []

    def thread_task(thread_id):
        try:
            def work():
                time.sleep(0.05)
                return f"Thread {thread_id} completed"

            future = pool.submit(work)
            result = future.result(timeout=5)
            results.append(result)
        except Exception as e:
            errors.append(e)

    # Create multiple threads submitting tasks
    threads = [threading.Thread(target=thread_task, args=(i,)) for i in range(5)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    # All tasks should complete successfully
    assert len(errors) == 0, f"Errors occurred: {errors}"
    assert len(results) == 5, f"Expected 5 results, got {len(results)}"


def test_thread_pool_task_cancellation():
    """Test that tasks can be cancelled before execution."""
    pool = get_thread_pool()

    def slow_task():
        time.sleep(10)
        return "completed"

    # Submit task
    future = pool.submit(slow_task)

    # Attempt to cancel (may or may not succeed depending on execution state)
    cancelled = future.cancel()

    # If cancelled, should not have a result
    if cancelled:
        assert future.cancelled(), "Future should be marked as cancelled"


def test_thread_pool_prefix():
    """Test that worker threads have correct prefix."""
    import threading

    pool = get_thread_pool()
    thread_name = None

    def capture_thread_name():
        nonlocal thread_name
        thread_name = threading.current_thread().name
        return "done"

    future = pool.submit(capture_thread_name)
    future.result(timeout=5)

    # Thread name should have melting-worker prefix
    assert thread_name is not None, "Thread name should be captured"
    assert "melting-worker" in thread_name, f"Thread name should contain 'melting-worker', got {thread_name}"
