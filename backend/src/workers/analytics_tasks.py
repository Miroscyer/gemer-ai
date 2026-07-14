"""Analytics / Growth engine Celery tasks."""

from celery import shared_task
from loguru import logger


@shared_task(name="src.workers.analytics_tasks.collect_analytics_snapshot", queue="analytics")
def collect_analytics_snapshot():
    """Periodically collect post performance data."""
    logger.info("[Analytics] Collecting analytics snapshot...")
    # Phase 4: Implement Analytics data collection
    return {"status": "ok", "snapshots_collected": 0, "message": "Not yet implemented — Phase 4"}


@shared_task(name="src.workers.analytics_tasks.generate_daily_report", queue="analytics")
def generate_daily_report():
    """Generate daily performance report."""
    logger.info("[Analytics] Generating daily report...")
    # Phase 4: Implement daily report generation
    return {"status": "ok", "message": "Not yet implemented — Phase 4"}
