"""GameInfoFetcher — orchestrates multi-source game data collection.

Aggregates topics from Steam, TapTap, Bilibili, and NGA.
Deduplicates, scores, and stores topics in the database.
"""

import time
import asyncio
import uuid
from typing import Optional
from datetime import datetime, timezone

from loguru import logger
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.database import async_session_factory
from src.engines.content.sources import (
    SteamSource,
    TapTapSource,
    BilibiliSource,
    NgaSource,
    GameTopic,
    SourceResult,
)
from src.models.models import Topic, TopicType, TopicStatus


class GameInfoFetcher:
    """Multi-source game information aggregator."""

    def __init__(self):
        self._sources: dict[str, object] = {}

    async def _get_source(self, name: str):
        """Lazy-load a source."""
        if name not in self._sources:
            if name == "steam":
                self._sources[name] = SteamSource()
            elif name == "taptap":
                self._sources[name] = TapTapSource()
            elif name == "bilibili":
                self._sources[name] = BilibiliSource()
            elif name == "nga":
                self._sources[name] = NgaSource()
        return self._sources[name]

    async def close(self):
        """Close all source clients."""
        for src in self._sources.values():
            if hasattr(src, "close"):
                await src.close()

    # ── Public API ──────────────────────────────────────

    async def fetch_all_trending(
        self,
        sources: list[str] | None = None,
        limit_per_source: int = 10,
    ) -> list[GameTopic]:
        """Fetch trending games from all (or specified) sources in parallel.

        Args:
            sources: List of source names, e.g. ["steam", "bilibili"]. None = all.
            limit_per_source: Max topics per source.

        Returns:
            Deduplicated and ranked list of GameTopics.
        """
        sources = sources or ["steam", "taptap", "bilibili", "nga"]

        start = time.perf_counter()
        logger.info(f"[Fetcher] Fetching trending from {len(sources)} sources...")

        # Parallel fetch from all sources
        tasks = []
        for name in sources:
            tasks.append(self._fetch_source_trending(name, limit_per_source))

        results: list[SourceResult] = await asyncio.gather(*tasks, return_exceptions=True)

        # Collect and score
        all_topics: list[GameTopic] = []
        for result in results:
            if isinstance(result, Exception):
                logger.error(f"[Fetcher] Source error: {result}")
                continue
            if result and result.success:
                all_topics.extend(result.topics)

        # Deduplicate by game name similarity
        deduped = self._deduplicate(all_topics)

        # Score and rank
        ranked = sorted(deduped, key=lambda t: t.hot_score, reverse=True)

        elapsed = (time.perf_counter() - start) * 1000
        logger.info(
            f"[Fetcher] Complete: {len(all_topics)} raw → {len(deduped)} unique "
            f"from {len(results)} sources in {elapsed:.0f}ms"
        )

        return ranked

    async def fetch_and_store(
        self,
        sources: list[str] | None = None,
        limit_per_source: int = 10,
    ) -> int:
        """Fetch trending topics and persist them to the database.

        Returns:
            Number of new topics stored.
        """
        ranked = await self.fetch_all_trending(sources, limit_per_source)

        async with async_session_factory() as db:
            stored = await self._store_topics(db, ranked)

        return stored

    async def search_game_across_sources(self, game_name: str) -> list[GameTopic]:
        """Search for a specific game across all sources."""
        sources = ["steam", "taptap", "bilibili"]
        tasks = []
        for name in sources:
            tasks.append(self._search_source(name, game_name))

        results = await asyncio.gather(*tasks, return_exceptions=True)

        all_topics = []
        for result in results:
            if isinstance(result, Exception):
                continue
            if result and result.success:
                all_topics.extend(result.topics)

        return self._deduplicate(all_topics)

    # ── Private Methods ─────────────────────────────────

    async def _fetch_source_trending(self, name: str, limit: int) -> Optional[SourceResult]:
        """Fetch trending from a single source with error handling."""
        try:
            source = await self._get_source(name)
            return await source.fetch_trending(limit)
        except Exception as e:
            logger.warning(f"[Fetcher] Source '{name}' failed: {e}")
            return SourceResult(
                source_type=name, topics=[],
                fetch_time_ms=0, success=False, error=str(e),
            )

    async def _search_source(self, name: str, game_name: str) -> Optional[SourceResult]:
        """Search a single source with error handling."""
        try:
            source = await self._get_source(name)
            return await source.search_game(game_name)
        except Exception as e:
            return SourceResult(
                source_type=name, topics=[],
                fetch_time_ms=0, success=False, error=str(e),
            )

    def _deduplicate(self, topics: list[GameTopic]) -> list[GameTopic]:
        """Simple deduplication by normalized game name."""
        seen: set[str] = set()
        unique: list[GameTopic] = []

        for topic in sorted(topics, key=lambda t: t.hot_score, reverse=True):
            # Normalize: lowercase, remove special chars
            key = "".join(c.lower() for c in topic.game_name if c.isalnum())
            # Also deduplicate by source URL
            url_key = topic.source_url.split("?")[0] if topic.source_url else ""

            if key not in seen and url_key not in seen:
                seen.add(key)
                if url_key:
                    seen.add(url_key)
                unique.append(topic)

        return unique

    async def _store_topics(self, db: AsyncSession, topics: list[GameTopic]) -> int:
        """Persist GameTopics to the topics table. Skip duplicates."""
        stored = 0

        for gt in topics:
            # Check if already exists by source URL
            existing = await db.execute(
                select(Topic).where(Topic.source_url == gt.source_url)
            )
            if existing.scalar_one_or_none():
                continue

            # Map topic type string to enum
            topic_type = self._map_topic_type(gt.topic_type)

            topic = Topic(
                id=uuid.uuid4(),
                game_name=gt.game_name,
                topic_type=topic_type,
                title=gt.title,
                source_url=gt.source_url,
                source_type=gt.source_type,
                reference_material=gt.reference_material,
                key_points=gt.key_points,
                hot_score=gt.hot_score,
                status=TopicStatus.PENDING,
                created_at=datetime.now(timezone.utc),
                updated_at=datetime.now(timezone.utc),
            )

            db.add(topic)
            stored += 1

        await db.commit()
        logger.info(f"[Fetcher] Stored {stored} new topics in database")
        return stored

    @staticmethod
    def _map_topic_type(raw: str) -> TopicType:
        """Map raw topic type string to enum."""
        mapping = {
            "new_game_review": TopicType.NEW_GAME_REVIEW,
            "hidden_gem": TopicType.HIDDEN_GEM,
            "game_comparison": TopicType.GAME_COMPARISON,
            "guide_tips": TopicType.GUIDE_TIPS,
            "game_ranking": TopicType.GAME_RANKING,
            "industry_news": TopicType.INDUSTRY_NEWS,
            "funny_moment": TopicType.FUNNY_MOMENT,
        }
        return mapping.get(raw, TopicType.NEW_GAME_REVIEW)


# Singleton
_fetcher: Optional[GameInfoFetcher] = None


def get_fetcher() -> GameInfoFetcher:
    global _fetcher
    if _fetcher is None:
        _fetcher = GameInfoFetcher()
    return _fetcher
