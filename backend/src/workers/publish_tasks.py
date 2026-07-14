"""Publish engine Celery tasks — scheduled posting."""

import asyncio
from datetime import datetime, timezone, timedelta

from celery import shared_task
from loguru import logger
from sqlalchemy import select, update

from src.core.database import async_session_factory
from src.models.models import Post, PostStatus, PublishSchedule, Account, AccountStatus


def _run_async(coro):
    """Helper to run async code inside a Celery task."""
    try:
        loop = asyncio.get_event_loop()
        if loop.is_running():
            return asyncio.new_event_loop().run_until_complete(coro)
        return loop.run_until_complete(coro)
    except RuntimeError:
        return asyncio.run(coro)


@shared_task(name="src.workers.publish_tasks.process_publish_queue", queue="publish")
def process_publish_queue():
    """Check and process the publishing queue.

    Runs every 30 minutes during waking hours (8:00-22:00 Beijing time).
    1. Find approved posts that need publishing
    2. Schedule them at optimal times
    3. Publish any posts whose scheduled time has arrived
    """
    logger.info("[Publish Task] Processing publish queue...")

    try:
        from src.engines.publish.publisher import get_publisher
        from src.engines.publish.account_mgr import get_account_manager

        publisher = get_publisher()
        account_mgr = get_account_manager()

        # Schedule approved posts without a schedule
        _run_async(_schedule_approved_posts(account_mgr))

        # Publish posts due now
        results = _run_async(_publish_due_posts(publisher, account_mgr))

        published = sum(1 for r in results if r.success)
        failed = sum(1 for r in results if not r.success)

        logger.info(f"[Publish Task] Queue processed: {published} published, {failed} failed")
        return {"status": "ok", "posts_published": published, "posts_failed": failed}

    except Exception as e:
        logger.error(f"[Publish Task] process_publish_queue failed: {e}")
        return {"status": "error", "error": str(e)}


async def _schedule_approved_posts(account_mgr) -> int:
    """Find approved posts without scheduled time and assign them optimal times."""
    from src.engines.publish.publisher import PublishStrategy

    scheduled = 0
    strategy = PublishStrategy()

    async with async_session_factory() as db:
        result = await db.execute(
            select(Post).where(
                Post.publish_status == PostStatus.APPROVED,
                Post.scheduled_time.is_(None),
            )
        )
        posts = result.scalars().all()

        for post in posts:
            # Assign optimal publish time
            next_time = strategy.get_next_publish_time(str(post.account_id))

            await db.execute(
                update(Post)
                .where(Post.id == post.id)
                .values(
                    scheduled_time=next_time,
                    publish_status=PostStatus.SCHEDULED,
                )
            )

            # Create schedule entry
            schedule = PublishSchedule(
                id=__import__("uuid").uuid4(),
                account_id=post.account_id,
                post_id=post.id,
                scheduled_time=next_time,
                status="pending",
            )
            db.add(schedule)
            scheduled += 1

            logger.info(f"[Publish Task] Scheduled '{post.title[:30]}...' for {next_time}")

        await db.commit()

    return scheduled


async def _publish_due_posts(publisher, account_mgr) -> list:
    """Find and publish posts whose scheduled time has arrived."""
    now = datetime.now(timezone.utc)
    window_start = now - timedelta(minutes=30)
    window_end = now + timedelta(minutes=5)

    async with async_session_factory() as db:
        result = await db.execute(
            select(Post).where(
                Post.publish_status == PostStatus.SCHEDULED,
                Post.scheduled_time <= window_end,
                Post.scheduled_time >= window_start - timedelta(hours=2),  # Include overdue
                Post.retry_count < 3,
            )
        )
        posts = result.scalars().all()

    logger.info(f"[Publish Task] {len(posts)} posts due for publishing")

    results = []
    for post in posts:
        result = await publisher.publish_post(
            post_id=post.id,
            account_id=post.account_id,
        )
        results.append(result)

        # If using browser, close after batch
        if result.success:
            # Reset daily counter if we've crossed midnight Beijing time
            pass

    # Cleanup: close browsers after batch to free resources
    publisher.browser_mgr.close_all()

    return results


@shared_task(name="src.workers.publish_tasks.reset_daily_counters", queue="publish")
def reset_daily_counters():
    """Reset daily post counters — runs at midnight Beijing time."""
    from src.engines.publish.account_mgr import get_account_manager
    account_mgr = get_account_manager()
    _run_async(account_mgr.reset_daily_counters())
    logger.info("[Publish Task] Daily counters reset")
    return {"status": "ok"}
