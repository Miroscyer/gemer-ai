"""Initial schema — all core tables

Revision ID: 001_initial
Revises:
Create Date: 2026-07-14
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "001_initial"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # ── accounts ──
    op.create_table(
        "accounts",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("nickname", sa.String(100), nullable=False),
        sa.Column("avatar_url", sa.String(500)),
        sa.Column("bio", sa.String(500)),
        sa.Column("red_id", sa.String(100), unique=True),
        sa.Column("persona_config", postgresql.JSONB),
        sa.Column("cookie_data", postgresql.JSONB),
        sa.Column("proxy_config", postgresql.JSONB),
        sa.Column("status", sa.Enum("active", "limited", "banned", "offline", name="accountstatus"), default="offline"),
        sa.Column("health_score", sa.Float, default=100.0),
        sa.Column("follower_count", sa.Integer, default=0),
        sa.Column("following_count", sa.Integer, default=0),
        sa.Column("total_likes", sa.Integer, default=0),
        sa.Column("total_posts", sa.Integer, default=0),
        sa.Column("daily_post_limit", sa.Integer, default=2),
        sa.Column("auto_reply_enabled", sa.Boolean, default=False),
        sa.Column("proactive_engage_enabled", sa.Boolean, default=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )

    # ── topics ──
    op.create_table(
        "topics",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("game_name", sa.String(200), nullable=False),
        sa.Column("topic_type", sa.Enum(
            "new_game_review", "hidden_gem", "game_comparison",
            "guide_tips", "game_ranking", "industry_news", "funny_moment",
            name="topictype",
        ), nullable=False),
        sa.Column("title", sa.String(200)),
        sa.Column("source_url", sa.String(1000)),
        sa.Column("source_type", sa.String(50)),
        sa.Column("reference_material", sa.Text),
        sa.Column("key_points", postgresql.JSONB),
        sa.Column("hot_score", sa.Float, default=0.0),
        sa.Column("potential_score", sa.Float),
        sa.Column("status", sa.Enum("pending", "selected", "generated", "published", "skipped", name="topicstatus"), default="pending"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )

    # ── posts ──
    op.create_table(
        "posts",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("account_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("accounts.id", ondelete="CASCADE"), nullable=False),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("content", sa.Text, nullable=False),
        sa.Column("tags", postgresql.JSONB),
        sa.Column("topic_tags", postgresql.JSONB),
        sa.Column("topic_type", sa.Enum(
            "new_game_review", "hidden_gem", "game_comparison",
            "guide_tips", "game_ranking", "industry_news", "funny_moment",
            name="topictype",
        )),
        sa.Column("game_name", sa.String(200)),
        sa.Column("topic_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("topics.id", ondelete="SET NULL")),
        sa.Column("cover_image_url", sa.String(500)),
        sa.Column("images", postgresql.JSONB),
        sa.Column("video_url", sa.String(500)),
        sa.Column("publish_status", sa.Enum("draft", "reviewing", "approved", "scheduled", "published", "failed", name="poststatus"), default="draft"),
        sa.Column("scheduled_time", sa.DateTime(timezone=True)),
        sa.Column("published_time", sa.DateTime(timezone=True)),
        sa.Column("xhs_note_id", sa.String(100)),
        sa.Column("publish_error", sa.Text),
        sa.Column("retry_count", sa.Integer, default=0),
        sa.Column("stats", postgresql.JSONB),
        sa.Column("quality_score", sa.Float),
        sa.Column("originality_score", sa.Float),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )

    # ── comments ──
    op.create_table(
        "comments",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("post_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("posts.id", ondelete="CASCADE"), nullable=False),
        sa.Column("account_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("accounts.id", ondelete="CASCADE"), nullable=False),
        sa.Column("content", sa.Text, nullable=False),
        sa.Column("author_name", sa.String(100)),
        sa.Column("parent_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("comments.id", ondelete="CASCADE")),
        sa.Column("is_auto_reply", sa.Boolean, default=False),
        sa.Column("reply_to_comment_id", sa.String(100)),
        sa.Column("xhs_comment_id", sa.String(100)),
        sa.Column("sentiment", sa.Enum("positive", "neutral", "negative", name="sentiment")),
        sa.Column("needs_attention", sa.Boolean, default=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )

    # ── analytics_snapshots ──
    op.create_table(
        "analytics_snapshots",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("post_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("posts.id", ondelete="CASCADE"), nullable=False),
        sa.Column("views", sa.Integer, default=0),
        sa.Column("likes", sa.Integer, default=0),
        sa.Column("collects", sa.Integer, default=0),
        sa.Column("comments_count", sa.Integer, default=0),
        sa.Column("shares", sa.Integer, default=0),
        sa.Column("followers_gained", sa.Integer, default=0),
        sa.Column("engagement_rate", sa.Float),
        sa.Column("extra_data", postgresql.JSONB),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )

    # ── publish_schedule ──
    op.create_table(
        "publish_schedule",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("account_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("accounts.id", ondelete="CASCADE"), nullable=False),
        sa.Column("post_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("posts.id", ondelete="CASCADE"), nullable=False),
        sa.Column("scheduled_time", sa.DateTime(timezone=True), nullable=False),
        sa.Column("status", sa.String(20), default="pending"),
        sa.Column("retry_count", sa.Integer, default=0),
        sa.Column("error_message", sa.Text),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )

    # ── persona_templates ──
    op.create_table(
        "persona_templates",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("name", sa.String(100), nullable=False, unique=True),
        sa.Column("description", sa.Text),
        sa.Column("style_config", postgresql.JSONB, nullable=False),
        sa.Column("prompt_template", sa.Text, nullable=False),
        sa.Column("is_active", sa.Boolean, default=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )

    # ── Indexes ──
    op.create_index("ix_accounts_status", "accounts", ["status"])
    op.create_index("ix_posts_account_id", "posts", ["account_id"])
    op.create_index("ix_posts_publish_status", "posts", ["publish_status"])
    op.create_index("ix_posts_published_time", "posts", ["published_time"])
    op.create_index("ix_comments_post_id", "comments", ["post_id"])
    op.create_index("ix_analytics_snapshots_post_id", "analytics_snapshots", ["post_id"])
    op.create_index("ix_publish_schedule_status", "publish_schedule", ["status"])
    op.create_index("ix_publish_schedule_scheduled_time", "publish_schedule", ["scheduled_time"])


def downgrade() -> None:
    op.drop_table("publish_schedule")
    op.drop_table("analytics_snapshots")
    op.drop_table("comments")
    op.drop_table("posts")
    op.drop_table("topics")
    op.drop_table("persona_templates")
    op.drop_table("accounts")

    # Drop enums
    sa.Enum(name="accountstatus").drop(op.get_bind(), checkfirst=True)
    sa.Enum(name="topictype").drop(op.get_bind(), checkfirst=True)
    sa.Enum(name="topicstatus").drop(op.get_bind(), checkfirst=True)
    sa.Enum(name="poststatus").drop(op.get_bind(), checkfirst=True)
    sa.Enum(name="sentiment").drop(op.get_bind(), checkfirst=True)
