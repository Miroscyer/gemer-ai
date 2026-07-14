"""Accounts API — CRUD for Xiaohongshu accounts."""

import uuid
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.database import get_db
from src.models.models import Account, AccountStatus, PersonaTemplate

router = APIRouter()


class AccountOut(BaseModel):
    id: str
    nickname: str
    avatar_url: Optional[str] = None
    bio: Optional[str] = None
    red_id: Optional[str] = None
    persona_config: Optional[dict] = None
    status: str
    health_score: float
    follower_count: int
    following_count: int
    total_likes: int
    total_posts: int
    daily_post_limit: int
    auto_reply_enabled: bool
    proactive_engage_enabled: bool
    created_at: str
    updated_at: str

    model_config = {"from_attributes": True}


class AccountListOut(BaseModel):
    total: int
    accounts: list[AccountOut]


class CreateAccountRequest(BaseModel):
    nickname: str
    bio: Optional[str] = None
    red_id: Optional[str] = None
    persona_config: Optional[dict] = None


class UpdateAccountRequest(BaseModel):
    nickname: Optional[str] = None
    bio: Optional[str] = None
    persona_config: Optional[dict] = None
    daily_post_limit: Optional[int] = None
    auto_reply_enabled: Optional[bool] = None
    proactive_engage_enabled: Optional[bool] = None


class BindPersonaRequest(BaseModel):
    persona_id: str


# ── Routes ─────────────────────────────────────────────

@router.get("/accounts", response_model=AccountListOut)
async def list_accounts(
    status: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
):
    """List all accounts."""
    query = select(Account)
    if status:
        query = query.where(Account.status == status)

    count_query = select(func.count()).select_from(query.subquery())
    total = (await db.execute(count_query)).scalar() or 0

    accounts = (await db.execute(query.order_by(Account.created_at.desc()))).scalars().all()

    return AccountListOut(
        total=total,
        accounts=[_account_to_out(a) for a in accounts],
    )


@router.get("/accounts/{account_id}", response_model=AccountOut)
async def get_account(account_id: str, db: AsyncSession = Depends(get_db)):
    """Get a single account."""
    account = await db.get(Account, uuid.UUID(account_id))
    if not account:
        raise HTTPException(404, "Account not found")
    return _account_to_out(account)


@router.post("/accounts", response_model=AccountOut)
async def create_account(
    body: CreateAccountRequest,
    db: AsyncSession = Depends(get_db),
):
    """Create a new account."""
    account = Account(
        id=uuid.uuid4(),
        nickname=body.nickname,
        bio=body.bio,
        red_id=body.red_id,
        persona_config=body.persona_config,
        status=AccountStatus.OFFLINE,
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc),
    )
    db.add(account)
    await db.commit()
    await db.refresh(account)
    return _account_to_out(account)


@router.put("/accounts/{account_id}", response_model=AccountOut)
async def update_account(
    account_id: str,
    body: UpdateAccountRequest,
    db: AsyncSession = Depends(get_db),
):
    """Update an account."""
    account = await db.get(Account, uuid.UUID(account_id))
    if not account:
        raise HTTPException(404, "Account not found")

    for field, value in body.model_dump(exclude_unset=True).items():
        setattr(account, field, value)

    account.updated_at = datetime.now(timezone.utc)
    await db.commit()
    await db.refresh(account)
    return _account_to_out(account)


@router.delete("/accounts/{account_id}")
async def delete_account(account_id: str, db: AsyncSession = Depends(get_db)):
    """Delete an account."""
    account = await db.get(Account, uuid.UUID(account_id))
    if not account:
        raise HTTPException(404, "Account not found")
    await db.delete(account)
    await db.commit()
    return {"ok": True}


@router.post("/accounts/{account_id}/bind-persona", response_model=AccountOut)
async def bind_persona(
    account_id: str,
    body: BindPersonaRequest,
    db: AsyncSession = Depends(get_db),
):
    """Bind a persona template to an account."""
    from src.engines.content.persona_mgr import get_persona_manager

    pm = get_persona_manager()
    account = await pm.bind_persona_to_account(
        uuid.UUID(account_id),
        uuid.UUID(body.persona_id),
    )
    if not account:
        raise HTTPException(404, "Account or Persona not found")
    return _account_to_out(account)


# ── Topics routes (sub-resource of accounts for convenience) ──

@router.get("/topics")
async def list_topics(
    status: Optional[str] = None,
    limit: int = Query(50, le=200),
    db: AsyncSession = Depends(get_db),
):
    """List topics in the pool."""
    from src.models.models import Topic, TopicStatus
    query = select(Topic)
    if status:
        query = query.where(Topic.status == status)
    query = query.order_by(Topic.hot_score.desc()).limit(limit)
    topics = (await db.execute(query)).scalars().all()
    return {
        "total": len(topics),
        "topics": [
            {
                "id": str(t.id),
                "game_name": t.game_name,
                "topic_type": t.topic_type.value if t.topic_type else None,
                "title": t.title,
                "source_url": t.source_url,
                "source_type": t.source_type,
                "hot_score": t.hot_score,
                "status": t.status.value if t.status else None,
                "created_at": t.created_at.isoformat() if t.created_at else "",
            }
            for t in topics
        ],
    }


# ── Personas routes ──

@router.get("/personas")
async def list_personas(db: AsyncSession = Depends(get_db)):
    """List all persona templates."""
    from src.engines.content.persona_mgr import get_persona_manager
    pm = get_persona_manager()

    # Seed built-in personas if empty
    await pm.init_builtin_personas()

    query = select(PersonaTemplate).order_by(PersonaTemplate.name)
    personas = (await db.execute(query)).scalars().all()

    return {
        "total": len(personas),
        "personas": [
            {
                "id": str(p.id),
                "name": p.name,
                "description": p.description,
                "style_config": p.style_config,
                "is_active": p.is_active,
                "created_at": p.created_at.isoformat() if p.created_at else "",
            }
            for p in personas
        ],
    }


# ── Helpers ────────────────────────────────────────────

def _account_to_out(a: Account) -> AccountOut:
    return AccountOut(
        id=str(a.id),
        nickname=a.nickname,
        avatar_url=a.avatar_url,
        bio=a.bio,
        red_id=a.red_id,
        persona_config=a.persona_config,
        status=a.status.value if a.status else "offline",
        health_score=a.health_score,
        follower_count=a.follower_count,
        following_count=a.following_count,
        total_likes=a.total_likes,
        total_posts=a.total_posts,
        daily_post_limit=a.daily_post_limit,
        auto_reply_enabled=a.auto_reply_enabled,
        proactive_engage_enabled=a.proactive_engage_enabled,
        created_at=a.created_at.isoformat() if a.created_at else "",
        updated_at=a.updated_at.isoformat() if a.updated_at else "",
    )
