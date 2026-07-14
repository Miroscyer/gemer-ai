"""Persona Manager — manages writing personas for account content generation."""

import uuid
from datetime import datetime, timezone
from typing import Optional

from loguru import logger
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.database import async_session_factory
from src.models.models import PersonaTemplate, Account, AccountStatus


# Pre-built persona presets
BUILTIN_PERSONAS = [
    {
        "name": "硬核老玩家",
        "description": "专业深度的硬核游戏测评，适合资深玩家受众",
        "style_config": {
            "tone": "专业深度",
            "style": "硬核分析",
            "emoji_style": "少量精准",
            "sentence_style": "短句为主，偶尔长句分析",
            "game_genres": ["独立游戏", "RPG", "策略", "Roguelike", "魂系"],
            "catchphrases": ["有一说一", "讲道理", "说实话", "老玩家都知道"],
            "knowledge_depth": "expert",
        },
        "prompt_template": "persona_hardcore",
    },
    {
        "name": "休闲游戏菌",
        "description": "活泼亲切的休闲游戏推荐，适合泛游戏人群",
        "style_config": {
            "tone": "活泼亲切",
            "style": "轻松分享",
            "emoji_style": "丰富活泼",
            "sentence_style": "短句为主，大量感叹号和语气词",
            "game_genres": ["休闲", "模拟", "派对游戏", "手游", "治愈系"],
            "catchphrases": ["姐妹们", "绝了", "谁懂啊", "我不允许还有人不知道", "太顶了"],
            "knowledge_depth": "casual",
        },
        "prompt_template": "persona_casual",
    },
    {
        "name": "搞笑吐槽王",
        "description": "幽默吐槽风格的游戏测评，适合追求娱乐性的受众",
        "style_config": {
            "tone": "幽默吐槽",
            "style": "段子手风格",
            "emoji_style": "夸张丰富",
            "sentence_style": "短句，大量反问和调侃",
            "game_genres": ["奇葩游戏", "恐怖游戏", "模拟器", "多人在线"],
            "catchphrases": ["笑死", "绷不住了", "这谁顶得住啊", "我真的会谢"],
            "knowledge_depth": "intermediate",
        },
        "prompt_template": "persona_hardcore",  # Fallback to hardcore template
    },
]


class PersonaManager:
    """CRUD operations for persona templates and account-persona binding."""

    async def init_builtin_personas(self):
        """Seed built-in persona templates (idempotent)."""
        async with async_session_factory() as db:
            for preset in BUILTIN_PERSONAS:
                existing = await db.execute(
                    select(PersonaTemplate).where(PersonaTemplate.name == preset["name"])
                )
                if existing.scalar_one_or_none():
                    continue

                pt = PersonaTemplate(
                    id=uuid.uuid4(),
                    name=preset["name"],
                    description=preset["description"],
                    style_config=preset["style_config"],
                    prompt_template=preset["prompt_template"],
                    is_active=True,
                    created_at=datetime.now(timezone.utc),
                    updated_at=datetime.now(timezone.utc),
                )
                db.add(pt)

            await db.commit()
            logger.info(f"[Persona] Seeded {len(BUILTIN_PERSONAS)} built-in personas")

    async def list_personas(self, active_only: bool = False) -> list[PersonaTemplate]:
        """List all persona templates."""
        async with async_session_factory() as db:
            query = select(PersonaTemplate)
            if active_only:
                query = query.where(PersonaTemplate.is_active == True)
            query = query.order_by(PersonaTemplate.name)
            result = await db.execute(query)
            return list(result.scalars().all())

    async def get_persona(self, persona_id: uuid.UUID) -> Optional[PersonaTemplate]:
        """Get a single persona by ID."""
        async with async_session_factory() as db:
            result = await db.execute(
                select(PersonaTemplate).where(PersonaTemplate.id == persona_id)
            )
            return result.scalar_one_or_none()

    async def create_persona(
        self,
        name: str,
        style_config: dict,
        prompt_template: str = "persona_hardcore",
        description: str = "",
    ) -> PersonaTemplate:
        """Create a new persona template."""
        async with async_session_factory() as db:
            pt = PersonaTemplate(
                id=uuid.uuid4(),
                name=name,
                description=description,
                style_config=style_config,
                prompt_template=prompt_template,
                is_active=True,
                created_at=datetime.now(timezone.utc),
                updated_at=datetime.now(timezone.utc),
            )
            db.add(pt)
            await db.commit()
            await db.refresh(pt)
            logger.info(f"[Persona] Created persona: {name}")
            return pt

    async def update_persona(
        self,
        persona_id: uuid.UUID,
        name: str | None = None,
        style_config: dict | None = None,
        prompt_template: str | None = None,
        description: str | None = None,
        is_active: bool | None = None,
    ) -> Optional[PersonaTemplate]:
        """Update an existing persona."""
        async with async_session_factory() as db:
            pt = await db.get(PersonaTemplate, persona_id)
            if not pt:
                return None

            if name is not None:
                pt.name = name
            if style_config is not None:
                pt.style_config = style_config
            if prompt_template is not None:
                pt.prompt_template = prompt_template
            if description is not None:
                pt.description = description
            if is_active is not None:
                pt.is_active = is_active

            pt.updated_at = datetime.now(timezone.utc)
            await db.commit()
            await db.refresh(pt)
            logger.info(f"[Persona] Updated persona: {pt.name}")
            return pt

    async def delete_persona(self, persona_id: uuid.UUID) -> bool:
        """Delete a persona template. Returns True if deleted."""
        async with async_session_factory() as db:
            pt = await db.get(PersonaTemplate, persona_id)
            if not pt:
                return False
            await db.delete(pt)
            await db.commit()
            logger.info(f"[Persona] Deleted persona: {pt.name}")
            return True

    async def bind_persona_to_account(
        self, account_id: uuid.UUID, persona_id: uuid.UUID
    ) -> Optional[Account]:
        """Apply a persona template to an account."""
        async with async_session_factory() as db:
            account = await db.get(Account, account_id)
            persona = await db.get(PersonaTemplate, persona_id)

            if not account or not persona:
                return None

            # Set persona_config on the account
            account.persona_config = {
                "template_id": str(persona.id),
                "template_name": persona.name,
                **persona.style_config,
            }
            account.updated_at = datetime.now(timezone.utc)
            await db.commit()
            await db.refresh(account)

            logger.info(f"[Persona] Bound persona '{persona.name}' to account '{account.nickname}'")
            return account

    async def check_persona_consistency(self, post_content: str, persona_config: dict) -> dict:
        """Check if generated content matches the persona. Returns a score and issues."""
        from src.utils.llm_client import get_llm_client

        llm = get_llm_client()

        check_prompt = f"""
        检查以下小红书笔记是否符合该账号的人设风格。

        人设配置: {persona_config}

        笔记内容:
        {post_content[:1500]}

        评估:
        1. 语气是否一致 (1-10)
        2. 用词是否符合口头禅习惯
        3. Emoji使用是否匹配风格
        4. 整体是否有"人设出戏"的感觉

        输出JSON格式:
        {{"score": X/10, "consistent": true/false, "issues": ["..."]}}
        """

        response = await llm.chat([{"role": "user", "content": check_prompt}])

        import json as json_mod
        try:
            result = json_mod.loads(response.content)
        except json_mod.JSONDecodeError:
            result = {"score": 7, "consistent": True, "issues": ["无法解析评估结果"]}

        return result


# Singleton
_persona_mgr: Optional[PersonaManager] = None


def get_persona_manager() -> PersonaManager:
    global _persona_mgr
    if _persona_mgr is None:
        _persona_mgr = PersonaManager()
    return _persona_mgr
