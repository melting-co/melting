"""
Scheduled tasks for Melting V2.

Tasks run via APScheduler within the FastAPI app lifespan.
"""

from melting_v2.tasks.scheduler import start_scheduler, stop_scheduler

__all__ = ["start_scheduler", "stop_scheduler"]
