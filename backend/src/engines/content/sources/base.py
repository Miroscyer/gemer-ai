"""Base classes for game information sources."""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional


@dataclass
class GameTopic:
    """Standardized game topic from any source."""

    game_name: str
    topic_type: str  # new_game_review, hidden_gem, game_comparison, guide_tips, game_ranking, industry_news, funny_moment
    title: str
    source_url: str
    source_type: str  # steam, taptap, bilibili, nga

    # Enriched data
    description: str = ""
    rating: Optional[float] = None
    tags: list[str] = field(default_factory=list)
    key_points: list[str] = field(default_factory=list)
    reference_material: str = ""  # Aggregated text for LLM to use as reference

    # Scores
    hot_score: float = 0.0
    relevance_score: float = 0.0

    # Metadata
    fetched_at: str = field(default_factory=lambda: datetime.now().isoformat())
    language: str = "zh"


@dataclass
class SourceResult:
    """Result from a single source fetch."""

    source_type: str
    topics: list[GameTopic]
    fetch_time_ms: float
    success: bool
    error: str = ""


class BaseSource(ABC):
    """Abstract base for a game information source."""

    source_type: str = "unknown"

    @abstractmethod
    async def fetch_trending(self, limit: int = 10) -> SourceResult:
        """Fetch currently trending / hot games from this source."""
        ...

    @abstractmethod
    async def search_game(self, game_name: str) -> SourceResult:
        """Search for info about a specific game."""
        ...

    @abstractmethod
    async def fetch_new_releases(self, limit: int = 10) -> SourceResult:
        """Fetch recently released or upcoming games."""
        ...
