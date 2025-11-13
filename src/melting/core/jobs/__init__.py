"""Jobs domain - job search and management"""
from melting.core.jobs.job_manager import job_manager, get_job_manager
from melting.core.jobs.jobs_dao import jobs_dao

__all__ = ["job_manager", "get_job_manager", "jobs_dao"]
