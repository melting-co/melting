"""Jobs domain - job search and management"""
from melting.core.dao import jobs_dao
from melting.core.jobs.job_manager import get_job_manager, job_manager

__all__ = ["job_manager", "get_job_manager", "jobs_dao"]
