from celery import Celery
from celery.schedules import crontab
from src.core.config import get_settings

settings = get_settings()

celery_app = Celery(
    "xiaohongshu_agent",
    broker=settings.celery_broker_url,
    backend=settings.celery_result_backend,
    include=[
        "src.workers.content_tasks",
        "src.workers.publish_tasks",
        "src.workers.engage_tasks",
        "src.workers.analytics_tasks",
    ],
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="Asia/Shanghai",
    enable_utc=True,
    task_track_started=True,
    task_time_limit=30 * 60,  # 30 minutes max per task
    task_soft_time_limit=25 * 60,
    worker_max_tasks_per_child=50,
    worker_prefetch_multiplier=1,
)

# Scheduled beat tasks
celery_app.conf.beat_schedule = {
    # Content generation — daily at 7:00 AM Beijing time
    "daily-topic-fetch": {
        "task": "src.workers.content_tasks.fetch_hot_topics",
        "schedule": crontab(hour=7, minute=0),
        "options": {"queue": "content"},
    },
    # Daily content generation — 8:00 AM
    "daily-content-generate": {
        "task": "src.workers.content_tasks.generate_daily_content",
        "schedule": crontab(hour=8, minute=0),
        "options": {"queue": "content"},
    },
    # Publish scheduled posts — check every 30 minutes during waking hours
    "check-publish-schedule": {
        "task": "src.workers.publish_tasks.process_publish_queue",
        "schedule": crontab(minute="*/30", hour="8-22"),
        "options": {"queue": "publish"},
    },
    # Engage — check comments every 2 hours
    "check-comments": {
        "task": "src.workers.engage_tasks.check_and_reply_comments",
        "schedule": crontab(minute=0, hour="*/2"),
        "options": {"queue": "engage"},
    },
    # Analytics snapshot — every 4 hours
    "analytics-snapshot": {
        "task": "src.workers.analytics_tasks.collect_analytics_snapshot",
        "schedule": crontab(minute=0, hour="*/4"),
        "options": {"queue": "analytics"},
    },
    # Daily counter reset — 00:05
    "reset-daily-counters": {
        "task": "src.workers.publish_tasks.reset_daily_counters",
        "schedule": crontab(hour=0, minute=5),
        "options": {"queue": "publish"},
    },
    # Daily report generation — 23:00
    "daily-report": {
        "task": "src.workers.analytics_tasks.generate_daily_report",
        "schedule": crontab(hour=23, minute=0),
        "options": {"queue": "analytics"},
    },
}
