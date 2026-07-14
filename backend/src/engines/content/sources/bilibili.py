"""Bilibili data source — fetches trending game videos and reviews."""

import time
from typing import Optional

import httpx
from loguru import logger

from src.engines.content.sources.base import BaseSource, GameTopic, SourceResult


class BilibiliSource(BaseSource):
    """Fetches game-related trending content from Bilibili (bilibili.com).

    Uses Bilibili public search/trending API endpoints (no auth needed).
    """

    source_type = "bilibili"

    # Common game review keywords to search for fresh content
    TRENDING_QUERIES = [
        "新游测评",
        "游戏推荐",
        "独立游戏",
        "Steam新游",
        "游戏评测",
        "3A大作",
        "手游推荐",
    ]

    def __init__(self):
        self._client: Optional[httpx.AsyncClient] = None

    @property
    def client(self) -> httpx.AsyncClient:
        if self._client is None:
            self._client = httpx.AsyncClient(
                timeout=15.0,
                headers={
                    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
                    "Referer": "https://www.bilibili.com",
                    "Accept-Language": "zh-CN,zh;q=0.9",
                },
            )
        return self._client

    async def close(self):
        if self._client:
            await self._client.aclose()
            self._client = None

    async def fetch_trending(self, limit: int = 10) -> SourceResult:
        """Fetch trending game review / recommendation videos."""
        start = time.perf_counter()
        topics: list[GameTopic] = []

        try:
            import random
            query = random.choice(self.TRENDING_QUERIES)

            url = "https://api.bilibili.com/x/web-interface/search/type"
            params = {
                "search_type": "video",
                "keyword": query,
                "order": "click",  # Most clicked (popular)
                "duration": 0,
                "page": 1,
            }

            resp = await self.client.get(url, params=params)
            resp.raise_for_status()
            data = resp.json()

            if data.get("code") != 0:
                logger.warning(f"[Bilibili] API error: {data.get('message')}")
                return SourceResult(
                    source_type="bilibili", topics=[],
                    fetch_time_ms=(time.perf_counter() - start) * 1000,
                    success=False, error=data.get("message", "Unknown API error"),
                )

            items = data.get("data", {}).get("result", [])[:limit]
            for item in items:
                topic = self._parse_video_item(item, query)
                if topic:
                    topics.append(topic)

            logger.info(f"[Bilibili] Fetched {len(topics)} trending topics for '{query}'")
            return SourceResult(
                source_type="bilibili",
                topics=topics[:limit],
                fetch_time_ms=(time.perf_counter() - start) * 1000,
                success=True,
            )
        except Exception as e:
            logger.error(f"[Bilibili] fetch_trending failed: {e}")
            return SourceResult(
                source_type="bilibili",
                topics=topics,
                fetch_time_ms=(time.perf_counter() - start) * 1000,
                success=False,
                error=str(e),
            )

    async def search_game(self, game_name: str) -> SourceResult:
        """Search Bilibili for a specific game's review content."""
        start = time.perf_counter()
        topics: list[GameTopic] = []

        try:
            url = "https://api.bilibili.com/x/web-interface/search/type"
            params = {
                "search_type": "video",
                "keyword": f"{game_name} 评测",
                "order": "totalrank",
                "page": 1,
            }

            resp = await self.client.get(url, params=params)
            resp.raise_for_status()
            data = resp.json()

            items = data.get("data", {}).get("result", [])[:5]
            for item in items:
                topic = self._parse_video_item(item, f"{game_name} 评测")
                if topic:
                    topic.game_name = game_name
                    topics.append(topic)

            return SourceResult(
                source_type="bilibili",
                topics=topics,
                fetch_time_ms=(time.perf_counter() - start) * 1000,
                success=True,
            )
        except Exception as e:
            return SourceResult(
                source_type="bilibili",
                topics=topics,
                fetch_time_ms=(time.perf_counter() - start) * 1000,
                success=False,
                error=str(e),
            )

    async def fetch_new_releases(self, limit: int = 10) -> SourceResult:
        """Alias for trending — Bilibili videos represent current hot content."""
        return await self.fetch_trending(limit)

    def _parse_video_item(self, item: dict, query: str) -> Optional[GameTopic]:
        """Parse a Bilibili video result into a GameTopic."""
        if not item or not item.get("title"):
            return None

        title = item.get("title", "").replace('<em class="keyword">', "").replace("</em>", "")
        description = item.get("description", "")
        author = item.get("author", "")
        video_id = item.get("bvid") or item.get("id", "")

        # Stats
        play = item.get("play", 0)
        danmaku = item.get("video_review", 0)  # Bilibili calls comments "video_review"

        # Try to extract game name from title
        game_name = title.split("】")[0].strip("【") if "】" in title else title[:30]
        if "评测" in title or "推荐" in title:
            parts = title.replace("评测", "|").replace("推荐", "|").split("|")
            game_name = parts[0].strip()

        # Build reference material
        ref_parts = [
            f"B站视频: {title}",
            f"UP主: {author}",
            f"播放量: {play}, 弹幕: {danmaku}",
        ]
        if description:
            ref_parts.append(f"简介: {description[:300]}")

        # Determine topic type
        topic_type = "new_game_review"
        if "推荐" in query or "推荐" in title:
            topic_type = "game_ranking"
        elif "攻略" in query or "攻略" in title:
            topic_type = "guide_tips"
        elif "独立游戏" in query:
            topic_type = "hidden_gem"

        # Hot score based on views
        import math
        hot_score = min(9.0, math.log10(max(1, play)) - 2) if play > 0 else 5.0

        return GameTopic(
            game_name=game_name[:50],
            topic_type=topic_type,
            title=f"B站热门: {title[:80]}",
            source_url=f"https://www.bilibili.com/video/{video_id}" if video_id else "",
            source_type="bilibili",
            description=f"B站UP主 {author} 的{query}视频: {title[:100]}",
            key_points=[f"{author}: {title[:60]}", f"播放: {play}"],
            reference_material="\n".join(ref_parts),
            hot_score=hot_score,
        )
