"""NGA (nga.cn) data source — fetches hot gaming forum discussions."""

import time
from typing import Optional

import httpx
from bs4 import BeautifulSoup
from loguru import logger

from src.engines.content.sources.base import BaseSource, GameTopic, SourceResult


class NgaSource(BaseSource):
    """Fetches trending game discussions from NGA (bbs.nga.cn).

    NGA is one of the largest Chinese gaming forums — excellent source for
    real player sentiment, hot topics, and community discussions.
    """

    source_type = "nga"

    # Key gaming sub-forums to monitor
    GAME_FORUMS = [
        428,   # 游戏综合讨论
        489,   # PC游戏
    ]

    BASE_URL = "https://bbs.nga.cn"
    API_URL = "https://ngabbs.com"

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
                    "Accept-Language": "zh-CN,zh;q=0.9",
                },
            )
        return self._client

    async def close(self):
        if self._client:
            await self._client.aclose()
            self._client = None

    async def fetch_trending(self, limit: int = 10) -> SourceResult:
        """Fetch hot threads from NGA gaming forums."""
        start = time.perf_counter()
        topics: list[GameTopic] = []

        try:
            for forum_id in self.GAME_FORUMS:
                forum_topics = await self._fetch_forum_hot_threads(forum_id, limit // 2)
                topics.extend(forum_topics)

            logger.info(f"[NGA] Fetched {len(topics)} trending threads")
            return SourceResult(
                source_type="nga",
                topics=topics[:limit],
                fetch_time_ms=(time.perf_counter() - start) * 1000,
                success=True,
            )
        except Exception as e:
            logger.error(f"[NGA] fetch_trending failed: {e}")
            return SourceResult(
                source_type="nga",
                topics=topics,
                fetch_time_ms=(time.perf_counter() - start) * 1000,
                success=False,
                error=str(e),
            )

    async def search_game(self, game_name: str) -> SourceResult:
        """Search NGA for a specific game's discussion threads."""
        start = time.perf_counter()
        topics: list[GameTopic] = []

        try:
            url = f"{self.BASE_URL}/search.php"
            params = {"key": game_name, "fid": self.GAME_FORUMS[0]}
            resp = await self.client.get(url, params=params)
            resp.raise_for_status()

            soup = BeautifulSoup(resp.text, "lxml")
            rows = soup.select("table.topic-table tbody tr")[:5]

            for row in rows:
                title_el = row.select_one("a.topic")
                if not title_el:
                    continue
                title = title_el.text.strip()
                href = title_el.get("href", "")
                replies_el = row.select_one(".replies")
                replies = int(replies_el.text.strip()) if replies_el else 0

                topic = GameTopic(
                    game_name=game_name,
                    topic_type="new_game_review",
                    title=f"NGA讨论: {title[:80]}",
                    source_url=f"{self.BASE_URL}/{href}" if href else "",
                    source_type="nga",
                    description=f"NGA玩家讨论 {game_name}: {title[:150]}",
                    key_points=[title[:80], f"回复数: {replies}"],
                    reference_material=f"游戏: {game_name}\nNGA帖子: {title}\n回复: {replies}",
                    hot_score=min(9.0, replies / 20.0) if replies > 0 else 5.0,
                )
                topics.append(topic)

            return SourceResult(
                source_type="nga",
                topics=topics,
                fetch_time_ms=(time.perf_counter() - start) * 1000,
                success=True,
            )
        except Exception as e:
            return SourceResult(
                source_type="nga",
                topics=topics,
                fetch_time_ms=(time.perf_counter() - start) * 1000,
                success=False,
                error=str(e),
            )

    async def fetch_new_releases(self, limit: int = 10) -> SourceResult:
        """Fetch new game discussion threads."""
        return await self.fetch_trending(limit)

    async def _fetch_forum_hot_threads(self, forum_id: int, limit: int) -> list[GameTopic]:
        """Fetch hot threads from a specific NGA forum."""
        topics = []

        try:
            url = f"{self.BASE_URL}/thread.php"
            params = {"fid": forum_id, "order_by": "postdatedesc", "page": 1}
            resp = await self.client.get(url, params=params)
            resp.raise_for_status()

            soup = BeautifulSoup(resp.text, "lxml")
            rows = soup.select("table.topic-table tbody tr")[:limit]

            for row in rows:
                title_el = row.select_one("a.topic")
                if not title_el:
                    continue

                title = title_el.text.strip()
                href = title_el.get("href", "")

                # Extract game name from title brackets
                game_name = "未知游戏"
                if "[" in title and "]" in title:
                    bracket_content = title[title.index("[") + 1:title.index("]")]
                    if len(bracket_content) < 20:
                        game_name = bracket_content

                replies_el = row.select_one(".replies")
                replies = int(replies_el.text.strip()) if replies_el else 0

                topic = GameTopic(
                    game_name=game_name,
                    topic_type="new_game_review",
                    title=title[:80],
                    source_url=f"{self.BASE_URL}/{href}" if href else "",
                    source_type="nga",
                    description=f"NGA热门讨论: {title[:150]}",
                    key_points=[title[:80], f"回复数: {replies}"],
                    reference_material=f"NGA讨论帖: {title}\n回复数: {replies}",
                    hot_score=min(9.0, 3.0 + replies / 30.0) if replies > 0 else 3.0,
                )
                topics.append(topic)

        except Exception as e:
            logger.warning(f"[NGA] Forum {forum_id} fetch failed: {e}")

        return topics
