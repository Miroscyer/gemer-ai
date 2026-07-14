"""Automation settings & control API."""

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from src.core.config import get_settings

router = APIRouter()


class AutomationStatus(BaseModel):
    mode: str  # auto, semi, manual
    auto_publish_enabled: bool
    auto_reply_enabled: bool
    daily_post_limit: int
    active_tasks: list[str]


class UpdateAutomationRequest(BaseModel):
    auto_publish_enabled: bool | None = None
    auto_reply_enabled: bool | None = None
    daily_post_limit: int | None = None


class TriggerTaskRequest(BaseModel):
    task_name: str  # "fetch_topics" | "generate_content" | "publish"


@router.get("/automation/status", response_model=AutomationStatus)
async def get_automation_status():
    """Get current automation status."""
    settings = get_settings()
    return AutomationStatus(
        mode="semi" if not settings.auto_publish_enabled else "auto",
        auto_publish_enabled=settings.auto_publish_enabled,
        auto_reply_enabled=settings.auto_reply_enabled,
        daily_post_limit=settings.daily_post_limit,
        active_tasks=[
            "daily-topic-fetch (07:00)",
            "daily-content-generate (08:00)",
            "check-publish-schedule (每30分钟)",
            "check-comments (每2小时)",
            "analytics-snapshot (每4小时)",
            "daily-report (23:00)",
        ],
    )


@router.put("/automation/settings")
async def update_automation_settings(body: UpdateAutomationRequest):
    """Update automation settings. (Note: requires app restart to take full effect.)"""
    settings = get_settings()

    # Runtime updates (these take effect immediately for new tasks)
    if body.auto_publish_enabled is not None:
        settings.auto_publish_enabled = body.auto_publish_enabled
    if body.auto_reply_enabled is not None:
        settings.auto_reply_enabled = body.auto_reply_enabled
    if body.daily_post_limit is not None:
        settings.daily_post_limit = body.daily_post_limit

    return {
        "ok": True,
        "message": "Settings updated. Some changes require app restart.",
        "settings": {
            "auto_publish_enabled": settings.auto_publish_enabled,
            "auto_reply_enabled": settings.auto_reply_enabled,
            "daily_post_limit": settings.daily_post_limit,
        },
    }


@router.post("/automation/trigger")
async def trigger_task(body: TriggerTaskRequest):
    """Manually trigger a scheduled task."""
    import asyncio

    task_map = {
        "fetch_topics": "src.workers.content_tasks.fetch_hot_topics",
        "generate_content": "src.workers.content_tasks.generate_daily_content",
        "publish": "src.workers.publish_tasks.process_publish_queue",
    }

    task_name = task_map.get(body.task_name)
    if not task_name:
        raise HTTPException(400, f"Unknown task: {body.task_name}. Available: {list(task_map.keys())}")

    # Execute synchronously for the API response
    from celery import Celery
    from src.core.celery_app import celery_app

    result = celery_app.send_task(task_name)

    return {
        "ok": True,
        "task": body.task_name,
        "celery_task_id": result.id,
    }
