"""Core data models for Xiaohongshu Agent."""

import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import String, Text, Integer, Boolean, Float, ForeignKey, JSON, Enum as SAEnum
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.dialects.postgresql import UUID, JSONB

from src.core.database import Base
from src.models.base import TimestampMixin, UUIDMixin
import enum


# ── Enums ────────────────────────────────────────────────

class AccountStatus(str, enum.Enum):
    ACTIVE = "active"
    LIMITED = "limited"
    BANNED = "banned"
    OFFLINE = "offline"


class PostStatus(str, enum.Enum):
    DRAFT = "draft"
    REVIEWING = "reviewing"
    APPROVED = "approved"
    SCHEDULED = "scheduled"
    PUBLISHED = "published"
    FAILED = "failed"


class TopicType(str, enum.Enum):
    NEW_GAME_REVIEW = "new_game_review"       # 新游测评
    HIDDEN_GEM = "hidden_gem"                 # 冷门宝藏
    GAME_COMPARISON = "game_comparison"       # 游戏对比
    GUIDE_TIPS = "guide_tips"                 # 攻略技巧
    GAME_RANKING = "game_ranking"             # 游戏推荐榜单
    INDUSTRY_NEWS = "industry_news"           # 游戏圈资讯
    FUNNY_MOMENT = "funny_moment"             # 搞笑时刻


class TopicStatus(str, enum.Enum):
    PENDING = "pending"
    SELECTED = "selected"
    GENERATED = "generated"
    PUBLISHED = "published"
    SKIPPED = "skipped"


class Sentiment(str, enum.Enum):
    POSITIVE = "positive"
    NEUTRAL = "neutral"
    NEGATIVE = "negative"


# ── Models ───────────────────────────────────────────────

class Account(Base, UUIDMixin, TimestampMixin):
    """Xiaohongshu account managed by the agent."""

    __tablename__ = "accounts"

    nickname: Mapped[str] = mapped_column(String(100), nullable=False)
    avatar_url: Mapped[Optional[str]] = mapped_column(String(500))
    bio: Mapped[Optional[str]] = mapped_column(String(500))
    red_id: Mapped[Optional[str]] = mapped_column(String(100), unique=True)  # 小红书号

    # Persona configuration
    persona_config: Mapped[Optional[dict]] = mapped_column(JSONB)

    # Authentication data (encrypted in production)
    cookie_data: Mapped[Optional[dict]] = mapped_column(JSONB)
    proxy_config: Mapped[Optional[dict]] = mapped_column(JSONB)

    # Status & stats
    status: Mapped[AccountStatus] = mapped_column(
        SAEnum(AccountStatus), default=AccountStatus.OFFLINE
    )
    health_score: Mapped[float] = mapped_column(Float, default=100.0)
    follower_count: Mapped[int] = mapped_column(Integer, default=0)
    following_count: Mapped[int] = mapped_column(Integer, default=0)
    total_likes: Mapped[int] = mapped_column(Integer, default=0)
    total_posts: Mapped[int] = mapped_column(Integer, default=0)

    # Automation config per account
    daily_post_limit: Mapped[int] = mapped_column(Integer, default=2)
    auto_reply_enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    proactive_engage_enabled: Mapped[bool] = mapped_column(Boolean, default=False)

    # Relations
    posts: Mapped[list["Post"]] = relationship(back_populates="account", cascade="all, delete-orphan")
    comments: Mapped[list["Comment"]] = relationship(back_populates="account", cascade="all, delete-orphan")

    def __repr__(self):
        return f"<Account {self.nickname} [{self.status.value}]>"


class Post(Base, UUIDMixin, TimestampMixin):
    """A generated and/or published note (笔记)."""

    __tablename__ = "posts"

    account_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("accounts.id", ondelete="CASCADE"), nullable=False
    )

    # Content
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    tags: Mapped[Optional[list]] = mapped_column(JSONB)  # ["游戏测评", "Steam推荐", ...]
    topic_tags: Mapped[Optional[list]] = mapped_column(JSONB)  # ["#新游测评", "#独立游戏", ...]

    # Topic info
    topic_type: Mapped[Optional[TopicType]] = mapped_column(SAEnum(TopicType))
    game_name: Mapped[Optional[str]] = mapped_column(String(200))
    topic_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("topics.id", ondelete="SET NULL")
    )

    # Images
    cover_image_url: Mapped[Optional[str]] = mapped_column(String(500))
    images: Mapped[Optional[list]] = mapped_column(JSONB)  # ["url1", "url2", ...]

    # Video
    video_url: Mapped[Optional[str]] = mapped_column(String(500))

    # Publish status
    publish_status: Mapped[PostStatus] = mapped_column(
        SAEnum(PostStatus), default=PostStatus.DRAFT
    )
    scheduled_time: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    published_time: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    xhs_note_id: Mapped[Optional[str]] = mapped_column(String(100))  # 小红书 note ID
    publish_error: Mapped[Optional[str]] = mapped_column(Text)
    retry_count: Mapped[int] = mapped_column(Integer, default=0)

    # Post stats (updated periodically)
    stats: Mapped[Optional[dict]] = mapped_column(JSONB)  # {views, likes, collects, comments, shares, followers_gained}

    # Quality scores
    quality_score: Mapped[Optional[float]] = mapped_column(Float)  # 0-100 QA score
    originality_score: Mapped[Optional[float]] = mapped_column(Float)  # 0-100

    # Relations
    account: Mapped["Account"] = relationship(back_populates="posts")
    topic: Mapped[Optional["Topic"]] = relationship(back_populates="posts")
    comments: Mapped[list["Comment"]] = relationship(back_populates="post", cascade="all, delete-orphan")
    analytics_snapshots: Mapped[list["AnalyticsSnapshot"]] = relationship(back_populates="post", cascade="all, delete-orphan")

    def __repr__(self):
        return f"<Post {self.title[:30]}... [{self.publish_status.value}]>"


class Comment(Base, UUIDMixin, TimestampMixin):
    """Comments on posts (both incoming and outgoing auto-replies)."""

    __tablename__ = "comments"

    post_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("posts.id", ondelete="CASCADE"), nullable=False
    )
    account_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("accounts.id", ondelete="CASCADE"), nullable=False
    )

    content: Mapped[str] = mapped_column(Text, nullable=False)
    author_name: Mapped[Optional[str]] = mapped_column(String(100))  # Commenter nickname
    parent_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("comments.id", ondelete="CASCADE")
    )  # For threaded replies

    # Auto-reply tracking
    is_auto_reply: Mapped[bool] = mapped_column(Boolean, default=False)
    reply_to_comment_id: Mapped[Optional[str]] = mapped_column(String(100))  # XHS comment ID
    xhs_comment_id: Mapped[Optional[str]] = mapped_column(String(100))

    # Sentiment analysis
    sentiment: Mapped[Optional[Sentiment]] = mapped_column(SAEnum(Sentiment))
    needs_attention: Mapped[bool] = mapped_column(Boolean, default=False)  # Flag for manual review

    # Relations
    post: Mapped["Post"] = relationship(back_populates="comments")
    account: Mapped["Account"] = relationship(back_populates="comments")
    replies: Mapped[list["Comment"]] = relationship(
        "Comment", backref="parent", remote_side="Comment.id", cascade="all, delete-orphan"
    )


class Topic(Base, UUIDMixin, TimestampMixin):
    """Topic pool for content generation."""

    __tablename__ = "topics"

    game_name: Mapped[str] = mapped_column(String(200), nullable=False)
    topic_type: Mapped[TopicType] = mapped_column(SAEnum(TopicType), nullable=False)
    title: Mapped[Optional[str]] = mapped_column(String(200))

    # Source info
    source_url: Mapped[Optional[str]] = mapped_column(String(1000))
    source_type: Mapped[Optional[str]] = mapped_column(String(50))  # steam, taptap, bilibili, nga

    # Content references (for LLM generation)
    reference_material: Mapped[Optional[str]] = mapped_column(Text)  # Collected reference text
    key_points: Mapped[Optional[list]] = mapped_column(JSONB)  # ["point1", "point2", ...]

    # Scoring
    hot_score: Mapped[float] = mapped_column(Float, default=0.0)  # Real-time hotness
    potential_score: Mapped[Optional[float]] = mapped_column(Float)  # LLM-evaluated potential
    status: Mapped[TopicStatus] = mapped_column(
        SAEnum(TopicStatus), default=TopicStatus.PENDING
    )

    # Relations
    posts: Mapped[list["Post"]] = relationship(back_populates="topic")


class AnalyticsSnapshot(Base, UUIDMixin, TimestampMixin):
    """Periodic snapshot of post performance data."""

    __tablename__ = "analytics_snapshots"

    post_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("posts.id", ondelete="CASCADE"), nullable=False
    )

    # Metrics
    views: Mapped[int] = mapped_column(Integer, default=0)
    likes: Mapped[int] = mapped_column(Integer, default=0)
    collects: Mapped[int] = mapped_column(Integer, default=0)
    comments_count: Mapped[int] = mapped_column(Integer, default=0)
    shares: Mapped[int] = mapped_column(Integer, default=0)
    followers_gained: Mapped[int] = mapped_column(Integer, default=0)

    # Additional
    engagement_rate: Mapped[Optional[float]] = mapped_column(Float)  # (likes+collects+comments)/views
    extra_data: Mapped[Optional[dict]] = mapped_column(JSONB)

    # Relations
    post: Mapped["Post"] = relationship(back_populates="analytics_snapshots")


class PublishSchedule(Base, UUIDMixin, TimestampMixin):
    """Scheduled publishing queue."""

    __tablename__ = "publish_schedule"

    account_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("accounts.id", ondelete="CASCADE"), nullable=False
    )
    post_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("posts.id", ondelete="CASCADE"), nullable=False
    )

    scheduled_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="pending")  # pending, published, failed, cancelled
    retry_count: Mapped[int] = mapped_column(Integer, default=0)
    error_message: Mapped[Optional[str]] = mapped_column(Text)


class PersonaTemplate(Base, UUIDMixin, TimestampMixin):
    """Reusable persona / writing style templates."""

    __tablename__ = "persona_templates"

    name: Mapped[str] = mapped_column(String(100), nullable=False, unique=True)
    description: Mapped[Optional[str]] = mapped_column(Text)

    # Style configuration
    style_config: Mapped[dict] = mapped_column(JSONB, nullable=False)
    # Example: {
    #   "tone": "硬核专业",
    #   "emoji_style": "少量但精准",
    #   "sentence_style": "短句为主，偶尔长句分析",
    #   "game_genres": ["独立游戏", "RPG", "策略"],
    #   "catchphrases": ["有一说一", "兄弟们", "讲道理"],
    #   "knowledge_depth": "expert"
    # }

    # Prompt template for content generation
    prompt_template: Mapped[str] = mapped_column(Text, nullable=False)
    # Variables: {persona_config}, {game_info}, {topic_info}, {reference_material}

    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
