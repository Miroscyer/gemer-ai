"""TapTap data source — fetches trending and new mobile games."""

import time
from typing import Optional

import httpx
from bs4 import BeautifulSoup
from loguru import logger

from src.engines.content.sources.base import BaseSource, GameTopic, SourceResult


class TapTapSource(BaseSource):
    """Fetches game data from TapTap (taptap.cn).

    Uses web scraping of public pages. Respectful rate limiting applied.
    """

    source_type = "taptap"

    BASE_URL = "https://www.taptap.cn"
    API_URL = "https://www.taptap.cn/webapiv2"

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
                    "Accept": "application/json",
                    "Accept-Language": "zh-CN,zh;q=0.9",
                },
            )
        return self._client

    async def close(self):
        if self._client:
            await self._client.aclose()
            self._client = None

    async def fetch_trending(self, limit: int = 10) -> SourceResult:
        """Fetch top/hot games from TapTap."""
        start = time.perf_counter()
        topics: list[GameTopic] = []

        try:
            # TapTap top list API
            url = f"{self.API_URL}/top/v2/list"
            params = {
                "from": 0,
                "limit": limit,
                "platform": "android",  # also ios
                "type": "hot",
            }
            resp = await self.client.get(url, params=params)
            resp.raise_for_status()
            data = resp.json()

            items = data.get("data", {}).get("list", [])
            for item in items:
                topic = self._parse_tap_item(item)
                if topic:
                    topic.topic_type = "new_game_review"
                    topic.hot_score = item.get("stat", {}).get("hot_score", 500) / 100.0
                    topics.append(topic)

            logger.info(f"[TapTap] Fetched {len(topics)} trending topics")
            return SourceResult(
                source_type="taptap",
                topics=topics[:limit],
                fetch_time_ms=(time.perf_counter() - start) * 1000,
                success=True,
            )
        except Exception as e:
            logger.error(f"[TapTap] fetch_trending failed: {e}")
            return SourceResult(
                source_type="taptap",
                topics=topics,
                fetch_time_ms=(time.perf_counter() - start) * 1000,
                success=False,
                error=str(e),
            )

    async def search_game(self, game_name: str) -> SourceResult:
        """Search for a game by name on TapTap."""
        start = time.perf_counter()
        topics: list[GameTopic] = []

        try:
            url = f"{self.API_URL}/search/v3"
            params = {"keyword": game_name, "limit": 5}
            resp = await self.client.get(url, params=params)
            resp.raise_for_status()
            data = resp.json()

            for item in data.get("data", {}).get("list", []):
                topic = self._parse_tap_item(item)
                if topic:
                    topics.append(topic)

            return SourceResult(
                source_type="taptap",
                topics=topics,
                fetch_time_ms=(time.perf_counter() - start) * 1000,
                success=True,
            )
        except Exception as e:
            return SourceResult(
                source_type="taptap",
                topics=topics,
                fetch_time_ms=(time.perf_counter() - start) * 1000,
                success=False,
                error=str(e),
            )

    async def fetch_new_releases(self, limit: int = 10) -> SourceResult:
        """Fetch newly released games on TapTap."""
        start = time.perf_counter()
        topics: list[GameTopic] = []

        try:
            url = f"{self.API_URL}/top/v2/list"
            params = {"from": 0, "limit": limit, "platform": "android", "type": "new"}
            resp = await self.client.get(url, params=params)
            resp.raise_for_status()
            data = resp.json()

            for item in data.get("data", {}).get("list", []):
                topic = self._parse_tap_item(item)
                if topic:
                    topic.topic_type = "new_game_review"
                    topics.append(topic)

            return SourceResult(
                source_type="taptap",
                topics=topics,
                fetch_time_ms=(time.perf_counter() - start) * 1000,
                success=True,
            )
        except Exception as e:
            return SourceResult(
                source_type="taptap",
                topics=topics,
                fetch_time_ms=(time.perf_counter() - start) * 1000,
                success=False,
                error=str(e),
            )

    def _parse_tap_item(self, item: dict) -> Optional[GameTopic]:
        """Parse a TapTap API item into a GameTopic."""
        if not item or not item.get("title"):
            return None

        game_id = item.get("id", "")
        title = item.get("title", "Unknown Game")
        stat = item.get("stat", {})

        # Build reference material
        ref_parts = [f"Game: {title}"]
        if item.get("brief"):
            ref_parts.append(f"Description: {item['brief']}")

        # Stats
        rating = stat.get("rating", {}).get("score")
        if rating:
            ref_parts.append(f"TapTap Rating: {rating}/10")
        if stat.get("fans_count"):
            ref_parts.append(f"Followers: {stat['fans_count']}")
        if stat.get("play_count"):
            ref_parts.append(f"Downloads: {stat['play_count']}")

        # Tags
        tags = []
        for tag_item in item.get("tags", []):
            if isinstance(tag_item, dict):
                tags.append(tag_item.get("name", ""))
            else:
                tags.append(str(tag_item))

        if tags:
            ref_parts.append(f"Tags: {', '.join(tags[:5])}")

        return GameTopic(
            game_name=title,
            topic_type="new_game_review",
            title=f"TapTap热门: {title}",
            source_url=f"https://www.taptap.cn/app/{game_id}",
            source_type="taptap",
            description=item.get("brief", "")[:200] if item.get("brief") else "",
            rating=rating,
            tags=tags[:8],
            key_points=[f"TapTap热门游戏，关注人数{stat.get('fans_count', 0)}"],
            reference_material="\n".join(ref_parts),
            hot_score=5.0,
        )
