"""Content engine Celery tasks — topic fetching, content generation."""

import asyncio

from celery import shared_task
from loguru import logger


def _run_async(coro):
    """Helper to run async code inside a Celery task."""
    try:
        loop = asyncio.get_event_loop()
        if loop.is_running():
            # Running in an async context — create new loop
            return asyncio.new_event_loop().run_until_complete(coro)
        return loop.run_until_complete(coro)
    except RuntimeError:
        return asyncio.run(coro)


@shared_task(name="src.workers.content_tasks.fetch_hot_topics", queue="content")
def fetch_hot_topics():
    """Daily (7:00 AM): fetch trending game topics from all sources."""
    logger.info("[Content Task] Fetching hot game topics from all sources...")

    try:
        from src.engines.content.fetcher import get_fetcher

        fetcher = get_fetcher()
        stored = _run_async(fetcher.fetch_and_store(
            sources=None,  # All sources
            limit_per_source=10,
        ))
        _run_async(fetcher.close())

        logger.info(f"[Content Task] Topics fetch complete: {stored} new topics stored")
        return {"status": "ok", "topics_fetched": stored}

    except Exception as e:
        logger.error(f"[Content Task] fetch_hot_topics failed: {e}")
        return {"status": "error", "error": str(e)}


@shared_task(name="src.workers.content_tasks.generate_daily_content", queue="content")
def generate_daily_content():
    """Daily (8:00 AM): generate content for today's publishing slots."""
    logger.info("[Content Task] Generating daily content...")

    try:
        from src.engines.content.generator import get_generator

        generator = get_generator()
        posts = _run_async(generator.generate_daily_posts(max_posts=2))

        logger.info(f"[Content Task] Content generation complete: {len(posts)} posts created")
        return {
            "status": "ok",
            "posts_generated": len(posts),
            "post_ids": [str(p.id) for p in posts],
        }

    except Exception as e:
        logger.error(f"[Content Task] generate_daily_content failed: {e}")
        return {"status": "error", "error": str(e)}
