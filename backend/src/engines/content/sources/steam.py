"""Steam data source — uses Steam Store API (no auth required) and SteamSpy."""

import time
import asyncio
from typing import Optional

import httpx
from loguru import logger

from src.engines.content.sources.base import BaseSource, GameTopic, SourceResult


class SteamSource(BaseSource):
    """Fetches game data from Steam public APIs.

    Uses:
    - Steam Store API (store.steampowered.com/api) — no auth needed
    - SteamSpy API (steamspy.com/api.php) — for player counts
    """

    source_type = "steam"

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

    # ── Public API ──────────────────────────────────────

    async def fetch_trending(self, limit: int = 10) -> SourceResult:
        """Fetch top sellers and popular upcoming games from Steam."""
        start = time.perf_counter()
        topics: list[GameTopic] = []

        try:
            # Fetch top sellers
            top_sellers = await self._fetch_top_sellers(limit)
            topics.extend(top_sellers)

            # Fetch popular upcoming
            upcoming = await self._fetch_popular_upcoming(max(5, limit // 2))
            topics.extend(upcoming)

            # Fetch SteamSpy data for hotness scoring
            await self._enrich_with_steamspy(topics[:15])

            logger.info(f"[Steam] Fetched {len(topics)} trending topics")
            return SourceResult(
                source_type="steam",
                topics=topics[:limit],
                fetch_time_ms=(time.perf_counter() - start) * 1000,
                success=True,
            )
        except Exception as e:
            logger.error(f"[Steam] fetch_trending failed: {e}")
            return SourceResult(
                source_type="steam",
                topics=topics,
                fetch_time_ms=(time.perf_counter() - start) * 1000,
                success=False,
                error=str(e),
            )

    async def search_game(self, game_name: str) -> SourceResult:
        """Search for a specific game on Steam."""
        start = time.perf_counter()
        topics: list[GameTopic] = []

        try:
            url = "https://store.steampowered.com/api/storesearch/"
            params = {"term": game_name, "l": "schinese", "cc": "CN"}
            resp = await self.client.get(url, params=params)
            resp.raise_for_status()
            data = resp.json()

            for item in data.get("items", [])[:5]:
                app_id = item.get("id")
                if app_id:
                    detail = await self._fetch_app_details(app_id)
                    topic = self._parse_app_to_topic(detail)
                    if topic:
                        topics.append(topic)

            return SourceResult(
                source_type="steam",
                topics=topics,
                fetch_time_ms=(time.perf_counter() - start) * 1000,
                success=True,
            )
        except Exception as e:
            logger.error(f"[Steam] search_game({game_name}) failed: {e}")
            return SourceResult(
                source_type="steam",
                topics=topics,
                fetch_time_ms=(time.perf_counter() - start) * 1000,
                success=False,
                error=str(e),
            )

    async def fetch_new_releases(self, limit: int = 10) -> SourceResult:
        """Fetch recently released Steam games."""
        start = time.perf_counter()
        topics: list[GameTopic] = []

        try:
            # Steam "New & Trending" tab
            url = "https://store.steampowered.com/api/featuredcategories/"
            resp = await self.client.get(url, params={"l": "schinese", "cc": "CN"})
            resp.raise_for_status()
            data = resp.json()

            new_releases = data.get("new_releases", {}).get("items", [])
            for item in new_releases[:limit]:
                topic = self._parse_app_to_topic(item)
                if topic:
                    topic.topic_type = "new_game_review"
                    topics.append(topic)

            return SourceResult(
                source_type="steam",
                topics=topics,
                fetch_time_ms=(time.perf_counter() - start) * 1000,
                success=True,
            )
        except Exception as e:
            logger.error(f"[Steam] fetch_new_releases failed: {e}")
            return SourceResult(
                source_type="steam",
                topics=topics,
                fetch_time_ms=(time.perf_counter() - start) * 1000,
                success=False,
                error=str(e),
            )

    # ── Private Methods ─────────────────────────────────

    async def _fetch_top_sellers(self, limit: int) -> list[GameTopic]:
        """Fetch Steam global top sellers."""
        url = "https://store.steampowered.com/api/featuredcategories/"
        resp = await self.client.get(url, params={"l": "schinese"})
        resp.raise_for_status()
        data = resp.json()

        topics = []
        top_sellers = data.get("top_sellers", {}).get("items", [])
        for item in top_sellers[:limit]:
            topic = self._parse_app_to_topic(item)
            if topic:
                topic.hot_score = 8.0  # Top sellers are inherently hot
                topics.append(topic)

        return topics

    async def _fetch_popular_upcoming(self, limit: int) -> list[GameTopic]:
        """Fetch popular upcoming releases."""
        url = "https://store.steampowered.com/api/featuredcategories/"
        resp = await self.client.get(url, params={"l": "schinese"})
        resp.raise_for_status()
        data = resp.json()

        topics = []
        upcoming = data.get("popular_upcoming", {}).get("items", [])
        for item in upcoming[:limit]:
            topic = self._parse_app_to_topic(item)
            if topic:
                topic.topic_type = "new_game_review"
                topic.hot_score = 6.0
                topics.append(topic)

        return topics

    async def _fetch_app_details(self, app_id: int) -> dict:
        """Fetch detailed info for a single app."""
        url = "https://store.steampowered.com/api/appdetails/"
        params = {"appids": app_id, "l": "schinese", "cc": "CN"}
        resp = await self.client.get(url, params=params)
        resp.raise_for_status()
        data = resp.json()
        return data.get(str(app_id), {}).get("data", {})

    async def _enrich_with_steamspy(self, topics: list[GameTopic]):
        """Add player count data from SteamSpy."""
        for topic in topics:
            try:
                name = topic.game_name
                url = "https://steamspy.com/api.php"
                resp = await self.client.get(url, params={"request": "appdetails", "appid": name})
                if resp.status_code == 200:
                    spydata = resp.json()
                    owners = spydata.get("owners", "0..0")
                    # Parse "2000000..5000000" format
                    try:
                        parts = owners.replace(",", "").split("..")
                        if len(parts) == 2:
                            avg_owners = (int(parts[0]) + int(parts[1])) / 2
                            # Score: log scale, 1M+ owners = ~8 hotness
                            import math
                            topic.hot_score += min(3.0, math.log10(max(1, avg_owners)) - 3)
                            topic.reference_material += f"\nSteamSpy estimated owners: {owners}"
                    except (ValueError, IndexError):
                        pass
            except Exception:
                pass  # SteamSpy is best-effort
            await asyncio.sleep(0.3)  # Rate limit

    def _parse_app_to_topic(self, item: dict) -> Optional[GameTopic]:
        """Parse a Steam API item into a GameTopic."""
        if not item or not item.get("name"):
            return None

        app_id = item.get("id") or item.get("appid", "")
        name = item.get("name", "Unknown Game")
        desc = item.get("short_description", "")
        header = item.get("header_image", "")

        # Build reference material
        ref_parts = [f"Game: {name}"]
        if desc:
            ref_parts.append(f"Description: {desc}")

        # Determine tags
        tags = []
        if isinstance(item.get("tags"), dict):
            for tag_name in list(item["tags"].keys())[:5]:
                tags.append(tag_name)
        elif isinstance(item.get("genres"), list):
            for g in item.get("genres", []):
                tags.append(g.get("description", ""))

        if tags:
            ref_parts.append(f"Tags/Genres: {', '.join(tags[:5])}")

        # Price info
        if "price_overview" in item:
            price = item["price_overview"]
            ref_parts.append(
                f"Price: {price.get('final_formatted', 'N/A')} "
                f"(Discount: {price.get('discount_percent', 0)}%)"
            )

        # Review summary
        if item.get("review_summary"):
            ref_parts.append(f"Reviews: {item['review_summary']}")

        # Determine topic type
        topic_type = "new_game_review"
        release_date = item.get("release_date", {})
        if release_date.get("coming_soon"):
            topic_type = "new_game_review"
        elif item.get("discount_percent", 0) > 30:
            topic_type = "game_ranking"  # Good for "games on sale" list

        return GameTopic(
            game_name=name,
            topic_type=topic_type,
            title=f"Steam热门: {name}",
            source_url=f"https://store.steampowered.com/app/{app_id}",
            source_type="steam",
            description=desc[:200] if desc else "",
            rating=item.get("metacritic", {}).get("score"),
            tags=tags[:8],
            reference_material="\n".join(ref_parts),
            hot_score=5.0,
        )
