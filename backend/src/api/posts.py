"""Posts API — CRUD for notes / posts with content generation triggers."""

import uuid
import asyncio
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.database import get_db
from src.models.models import Post, PostStatus, Topic, TopicStatus, TopicType, Account

router = APIRouter()


# ── Schemas ────────────────────────────────────────────

class PostOut(BaseModel):
    id: str
    account_id: str
    title: str
    content: str
    tags: Optional[list] = None
    topic_tags: Optional[list] = None
    game_name: Optional[str] = None
    topic_type: Optional[str] = None
    cover_image_url: Optional[str] = None
    publish_status: str
    scheduled_time: Optional[str] = None
    published_time: Optional[str] = None
    stats: Optional[dict] = None
    quality_score: Optional[float] = None
    created_at: str
    updated_at: str

    model_config = {"from_attributes": True}


class PostListOut(BaseModel):
    total: int
    posts: list[PostOut]


class GenerateContentRequest(BaseModel):
    topic_id: str
    account_id: str


class UpdatePostRequest(BaseModel):
    title: Optional[str] = None
    content: Optional[str] = None
    tags: Optional[list] = None
    publish_status: Optional[str] = None
    scheduled_time: Optional[str] = None


# ── Routes ─────────────────────────────────────────────

@router.get("/posts", response_model=PostListOut)
async def list_posts(
    status: Optional[str] = None,
    account_id: Optional[str] = None,
    limit: int = Query(50, le=100),
    offset: int = 0,
    db: AsyncSession = Depends(get_db),
):
    """List posts with optional filters."""
    query = select(Post)

    if status:
        query = query.where(Post.publish_status == status)
    if account_id:
        query = query.where(Post.account_id == account_id)

    # Total count
    count_query = select(func.count()).select_from(query.subquery())
    total = (await db.execute(count_query)).scalar() or 0

    # Paginated results
    query = query.order_by(Post.created_at.desc()).offset(offset).limit(limit)
    posts = (await db.execute(query)).scalars().all()

    return PostListOut(
        total=total,
        posts=[_post_to_out(p) for p in posts],
    )


@router.get("/posts/{post_id}", response_model=PostOut)
async def get_post(post_id: str, db: AsyncSession = Depends(get_db)):
    """Get a single post by ID."""
    post = await db.get(Post, uuid.UUID(post_id))
    if not post:
        raise HTTPException(404, "Post not found")
    return _post_to_out(post)


@router.put("/posts/{post_id}", response_model=PostOut)
async def update_post(
    post_id: str,
    body: UpdatePostRequest,
    db: AsyncSession = Depends(get_db),
):
    """Update a post."""
    post = await db.get(Post, uuid.UUID(post_id))
    if not post:
        raise HTTPException(404, "Post not found")

    if body.title is not None:
        post.title = body.title
    if body.content is not None:
        post.content = body.content
    if body.tags is not None:
        post.tags = body.tags
    if body.publish_status is not None:
        try:
            post.publish_status = PostStatus(body.publish_status)
        except ValueError:
            raise HTTPException(400, f"Invalid status: {body.publish_status}")
    if body.scheduled_time is not None:
        post.scheduled_time = datetime.fromisoformat(body.scheduled_time)

    post.updated_at = datetime.now(timezone.utc)
    await db.commit()
    await db.refresh(post)
    return _post_to_out(post)


@router.delete("/posts/{post_id}")
async def delete_post(post_id: str, db: AsyncSession = Depends(get_db)):
    """Delete a post."""
    post = await db.get(Post, uuid.UUID(post_id))
    if not post:
        raise HTTPException(404, "Post not found")
    await db.delete(post)
    await db.commit()
    return {"ok": True}


@router.post("/posts/generate", response_model=PostOut)
async def generate_post(
    body: GenerateContentRequest,
    db: AsyncSession = Depends(get_db),
):
    """Trigger content generation for a topic + account."""
    topic = await db.get(Topic, uuid.UUID(body.topic_id))
    account = await db.get(Account, uuid.UUID(body.account_id))

    if not topic:
        raise HTTPException(404, "Topic not found")
    if not account:
        raise HTTPException(404, "Account not found")

    from src.engines.content.generator import get_generator

    generator = get_generator()
    post = await generator.generate_and_save(topic, account)

    if not post:
        raise HTTPException(500, "Content generation failed")

    return _post_to_out(post)


# ── Helpers ────────────────────────────────────────────

def _post_to_out(p: Post) -> PostOut:
    return PostOut(
        id=str(p.id),
        account_id=str(p.account_id),
        title=p.title,
        content=p.content,
        tags=p.tags,
        topic_tags=p.topic_tags,
        game_name=p.game_name,
        topic_type=p.topic_type.value if p.topic_type else None,
        cover_image_url=p.cover_image_url,
        publish_status=p.publish_status.value if p.publish_status else "draft",
        scheduled_time=p.scheduled_time.isoformat() if p.scheduled_time else None,
        published_time=p.published_time.isoformat() if p.published_time else None,
        stats=p.stats,
        quality_score=p.quality_score,
        created_at=p.created_at.isoformat() if p.created_at else "",
        updated_at=p.updated_at.isoformat() if p.updated_at else "",
    )
