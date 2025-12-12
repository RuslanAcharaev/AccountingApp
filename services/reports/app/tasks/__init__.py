"""Celery tasks"""

from app.tasks.fns_tasks import check_pending_fns_submissions
from app.tasks.report_tasks import generate_report_task

__all__ = [
    "generate_report_task",
    "check_pending_fns_submissions",
]
