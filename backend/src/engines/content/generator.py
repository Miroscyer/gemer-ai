"""ContentGenerator — multi-stage LLM pipeline for game review notes.

Pipeline:
  Topic Selection → Outline → Body → Title + Tags → Polish → Quality Check
"""

import asyncio
import re
import uuid
import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Optional

from loguru import logger
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.database import async_session_factory
from src.models.models import (
    Topic, TopicType, TopicStatus,
    Post, PostStatus,
    Account, AccountStatus,
    PersonaTemplate,
)
from src.utils.llm_client import LLMClient, LLMResponse, get_llm_client
from src.utils.prompt_manager import PromptManager, get_prompt_manager


@dataclass
class GeneratedContent:
    """Result of a full content generation run."""

    title: str
    content: str
    title_options: list[str] = field(default_factory=list)
    tags: list[str] = field(default_factory=list)
    topic_tags: list[str] = field(default_factory=list)
    engagement_prompt: str = ""
    quality_score: Optional[float] = None
    model_used: str = ""
    tokens_used: int = 0
    latency_ms: float = 0.0


class ContentGenerator:
    """Multi-stage content generation pipeline.

    Stage 1: Topic Selection — pick the best topic for today
    Stage 2: Outline — plan the note structure
    Stage 3: Draft — write the full body
    Stage 4: Title + Tags — generate click-worthy titles and SEO tags
    Stage 5: Polish — final refinement pass
    """

    def __init__(self, llm: Optional[LLMClient] = None, pm: Optional[PromptManager] = None):
        self.llm = llm or get_llm_client()
        self.pm = pm or get_prompt_manager()

    # ── Stage 1: Topic Selection ────────────────────────

    async def select_topic(
        self,
        persona_config: dict,
        candidate_topics: list[dict],
        historical_stats: str = "",
        trending_context: str = "",
    ) -> dict | None:
        """LLM-powered topic selection. Returns the chosen topic or None."""
        if not candidate_topics:
            logger.warning("[Generator] No candidate topics to select from")
            return None

        if len(candidate_topics) == 1:
            logger.info("[Generator] Only one topic, auto-selecting")
            return candidate_topics[0]

        prompt = self.pm.load("content/topic_selector")
        messages = [{
            "role": "user",
            "content": prompt.format(
                persona_config=json.dumps(persona_config, ensure_ascii=False),
                historical_stats=historical_stats or "暂无历史数据",
                candidate_topics=json.dumps(candidate_topics, ensure_ascii=False, indent=2),
                trending_context=trending_context or "暂无趋势数据",
            ),
        }]

        response = await self.llm.chat(messages, system=self._get_persona_system(persona_config))

        # Parse selection
        selected_idx = self._extract_field(response.content, "SELECTED_TOPIC")
        score = self._extract_field(response.content, "SCORE")
        reasoning = self._extract_field(response.content, "REASONING")
        angle = self._extract_field(response.content, "ANGLE_SUGGESTION")

        logger.info(
            f"[Generator] Topic selected: {selected_idx} (score: {score})\n"
            f"  Reasoning: {reasoning}\n  Angle: {angle}"
        )

        # Find the selected topic
        for i, topic in enumerate(candidate_topics):
            if str(i) in selected_idx or topic.get("title", "") in selected_idx:
                return topic

        # Fallback: return highest hot_score topic
        return max(candidate_topics, key=lambda t: t.get("hot_score", 0))

    # ── Stage 2-5: Full Content Generation ──────────────

    async def generate_full_note(
        self,
        persona_config: dict,
        game_info: dict,
        topic_type: str = "new_game_review",
        reference_material: str = "",
        key_points: list[str] | None = None,
    ) -> GeneratedContent:
        """Run the complete content generation pipeline.

        Returns a GeneratedContent with title, body, tags, etc.
        """
        import time
        start = time.perf_counter()
        total_tokens = 0
        model_used = ""

        # Load the game review prompt template
        prompt_template = self.pm.load("content/game_review")

        # Prepare the full prompt
        user_prompt = prompt_template.format(
            persona_config=json.dumps(persona_config, ensure_ascii=False),
            game_info=json.dumps(game_info, ensure_ascii=False),
            topic_type=topic_type,
            key_points="\n".join(key_points or []),
            reference_material=reference_material or "暂无额外参考资料",
        )

        system_prompt = self._get_persona_system(persona_config)

        logger.info(f"[Generator] Starting content generation for: {game_info.get('name', 'Unknown')}")

        # Generate
        response = await self.llm.chat(
            messages=[{"role": "user", "content": user_prompt}],
            system=system_prompt,
            temperature=0.75,
        )

        total_tokens += response.input_tokens + response.output_tokens
        model_used = response.model

        # Parse the structured output
        content = self._parse_generated_output(response.content)

        latency = (time.perf_counter() - start) * 1000

        logger.info(
            f"[Generator] Content generated in {latency:.0f}ms, "
            f"{total_tokens} tokens, model={model_used}"
        )

        return GeneratedContent(
            title=content["title"],
            content=content["body"],
            title_options=content.get("title_options", []),
            tags=content.get("tags", []),
            topic_tags=content.get("topic_tags", []),
            engagement_prompt=content.get("engagement_prompt", ""),
            model_used=model_used,
            tokens_used=total_tokens,
            latency_ms=latency,
        )

    # ── Pipeline Orchestrator ───────────────────────────

    async def generate_from_topic(
        self,
        topic: Topic,
        persona_config: dict,
    ) -> GeneratedContent:
        """Generate content from a Topic database object."""
        game_info = {
            "name": topic.game_name,
            "type": topic.topic_type.value if hasattr(topic.topic_type, 'value') else str(topic.topic_type),
        }
        return await self.generate_full_note(
            persona_config=persona_config,
            game_info=game_info,
            topic_type=game_info["type"],
            reference_material=topic.reference_material or "",
            key_points=topic.key_points or [],
        )

    async def generate_and_save(
        self,
        topic: Topic,
        account: Account,
    ) -> Post | None:
        """Generate content from a topic and save as a Post. Returns the Post."""
        persona = account.persona_config or {}

        generated = await self.generate_from_topic(topic, persona)

        async with async_session_factory() as db:
            post = Post(
                id=uuid.uuid4(),
                account_id=account.id,
                title=generated.title,
                content=generated.content,
                tags=generated.tags,
                topic_tags=generated.topic_tags,
                topic_type=topic.topic_type,
                game_name=topic.game_name,
                topic_id=topic.id,
                publish_status=PostStatus.DRAFT,
                quality_score=generated.quality_score,
                created_at=datetime.now(timezone.utc),
                updated_at=datetime.now(timezone.utc),
            )
            db.add(post)

            # Mark topic as generated
            topic.status = TopicStatus.GENERATED
            topic.updated_at = datetime.now(timezone.utc)

            await db.commit()
            await db.refresh(post)

            logger.info(f"[Generator] Post {post.id} saved: {post.title[:40]}...")
            return post

    async def generate_daily_posts(
        self,
        account_id: Optional[uuid.UUID] = None,
        max_posts: int = 2,
    ) -> list[Post]:
        """Daily content generation entry point. Called by Celery beat at 8:00am.

        1. Get all active accounts (or specific one)
        2. For each account:
           a. Select best pending topics
           b. Generate content
           c. Save as Post drafts
        3. Return created posts
        """
        created_posts: list[Post] = []

        async with async_session_factory() as db:
            # Get active accounts
            query = select(Account).where(
                Account.status == AccountStatus.ACTIVE
            )
            if account_id:
                query = query.where(Account.id == account_id)

            accounts = (await db.execute(query)).scalars().all()

            for account in accounts:
                # Get pending topics, sorted by hot_score
                topics_query = (
                    select(Topic)
                    .where(Topic.status == TopicStatus.PENDING)
                    .order_by(Topic.hot_score.desc())
                    .limit(max_posts * 2)  # Fetch extra for selection
                )
                topics = (await db.execute(topics_query)).scalars().all()

                if not topics:
                    logger.warning(f"[Generator] No pending topics for account {account.nickname}")
                    continue

                # Convert to dicts for topic selection
                topic_dicts = [
                    {
                        "title": t.title or t.game_name,
                        "game_name": t.game_name,
                        "topic_type": t.topic_type.value if hasattr(t.topic_type, 'value') else str(t.topic_type),
                        "hot_score": t.hot_score,
                        "source_type": t.source_type,
                        "key_points": t.key_points or [],
                        "reference_material": t.reference_material or "",
                    }
                    for t in topics
                ]

                persona = account.persona_config or {}

                for _ in range(min(max_posts, len(topics))):
                    # Select best topic
                    selected = await self.select_topic(persona, topic_dicts)
                    if not selected:
                        break

                    # Remove from candidates to avoid duplicates
                    topic_dicts = [t for t in topic_dicts if t["title"] != selected.get("title")]

                    # Find the Topic DB object
                    selected_topic = None
                    for t in topics:
                        if t.title == selected.get("title") or t.game_name == selected.get("game_name"):
                            selected_topic = t
                            break

                    if not selected_topic:
                        continue

                    # Generate and save
                    post = await self.generate_and_save(selected_topic, account)
                    if post:
                        created_posts.append(post)

        logger.info(f"[Generator] Daily run complete: {len(created_posts)} posts created")
        return created_posts

    # ── Helpers ─────────────────────────────────────────

    def _get_persona_system(self, persona_config: dict) -> str:
        """Build system prompt from persona config."""
        tone = persona_config.get("tone", "专业游戏测评")
        style = persona_config.get("style", "深度分析")
        catchphrases = persona_config.get("catchphrases", [])
        emoji_style = persona_config.get("emoji_style", "少量精准")
        genres = persona_config.get("game_genres", [])

        return (
            f"你是一个小红书游戏测评博主，风格为「{tone}」+「{style}」。\n"
            f"口头禅: {', '.join(catchphrases) if catchphrases else '自然使用'}\n"
            f"Emoji风格: {emoji_style}\n"
            f"擅长游戏类型: {', '.join(genres) if genres else '全类型'}\n"
            f"规则: 不使用markdown格式，像真人一样分享游戏体验，每段2-3句话，全文500-1000字。"
        )

    def _parse_generated_output(self, raw: str) -> dict:
        """Parse the structured LLM output into components.

        Expected format:
        ### TITLE
        - title option 1
        - title option 2
        - title option 3

        ### CONTENT
        (body text...)

        ### TAGS
        #tag1 #tag2 ...

        ### ENGAGEMENT PROMPT
        (call to action...)
        """
        result = {
            "title": "",
            "title_options": [],
            "body": "",
            "tags": [],
            "topic_tags": [],
            "engagement_prompt": "",
        }

        # Extract sections
        sections = re.split(r"\n###\s+", raw, flags=re.IGNORECASE)

        for section in sections:
            section = section.strip()

            if section.upper().startswith("TITLE"):
                # Parse title options
                text = section.replace("TITLE", "", 1).strip().lstrip(":").strip()
                for line in text.split("\n"):
                    line = line.strip().lstrip("- ").strip()
                    if line and len(line) > 5:
                        result["title_options"].append(line)
                if result["title_options"]:
                    result["title"] = result["title_options"][0]

            elif section.upper().startswith("CONTENT"):
                text = section.replace("CONTENT", "", 1).strip().lstrip(":").strip()
                result["body"] = text

            elif section.upper().startswith("TAG"):
                text = section.replace("TAGS", "", 1).replace("TAG", "", 1).strip().lstrip(":").strip()
                tags = re.findall(r"#(\S+)", text)
                result["topic_tags"] = [f"#{t}" for t in tags]
                result["tags"] = tags

            elif section.upper().startswith("ENGAGEMENT"):
                text = section.replace("ENGAGEMENT PROMPT", "", 1).replace("ENGAGEMENT", "", 1).strip().lstrip(":").strip()
                result["engagement_prompt"] = text

        # If parsing failed, use raw content as body and first line as title
        if not result["body"]:
            lines = raw.strip().split("\n")
            result["title"] = lines[0].strip("# -") if lines else ""
            result["body"] = raw

        return result

    @staticmethod
    def _extract_field(text: str, field: str) -> str:
        """Extract a field value from structured text."""
        pattern = rf"{field}\s*:\s*(.+?)(?:\n|$)"
        match = re.search(pattern, text, re.IGNORECASE)
        return match.group(1).strip() if match else ""


# Singleton
_generator: Optional[ContentGenerator] = None


def get_generator() -> ContentGenerator:
    global _generator
    if _generator is None:
        _generator = ContentGenerator()
    return _generator
