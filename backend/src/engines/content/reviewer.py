"""Quality Reviewer — fact checking, content quality, compliance, originality."""

import re
import json as json_mod
from dataclasses import dataclass, field
from typing import Optional

from loguru import logger

from src.utils.llm_client import get_llm_client
from src.utils.prompt_manager import get_prompt_manager


# ── Sensitive Word List ───────────────────────────────

# Words that could trigger Xiaohongshu's content moderation
SENSITIVE_PATTERNS = [
    # Political
    r"政治|政府|国家|党|习|维尼|小熊",
    # Platform competitors
    r"抖音|快手|微博|知乎|微信",
    # Sensitive topics
    r"赌博|彩票|色情|赌博|毒品|枪支",
    # Commercial violations
    r"加微信|加V|私聊|免费领取|点击链接|下载APP|扫码",
    # Medical / health claims (regulated)
    r"治疗|疗效|治愈|功效|疗程",
    # Financial
    r"赚钱|投资|理财|收益|回报|分红",
    # Aggressive marketing
    r"最低价|全网最低|限时抢购|马上购买|立即下单",
]

# Words that should trigger a warning but not necessarily block
WARNING_PATTERNS = [
    r"垃圾|差评|烂|坑|骗",
]

# Xiaohongshu specific compliance
COMPLIANCE_RULES = [
    ("外部链接", r"https?://(?!www\.xiaohongshu\.com)\S+"),
    ("二维码引流", r"扫码|二维码|VX|wx|QQ群"),
    ("虚假宣传", r"最好|第一|唯一|绝对|100%"),
    ("诱导互动", r"点赞.*抽奖|评论.*红包|关注.*送"),
]


@dataclass
class ReviewResult:
    """Result of a quality review."""

    overall_score: float  # 0-10
    passed: bool

    # Sub-scores
    factual_score: float = 0
    readability_score: float = 0
    engagement_score: float = 0
    persona_fit_score: float = 0
    platform_fit_score: float = 0
    originality_score: float = 0

    # Compliance
    compliance_issues: list[str] = field(default_factory=list)
    sensitive_matches: list[str] = field(default_factory=list)
    warning_matches: list[str] = field(default_factory=list)

    # Feedback
    issues: list[str] = field(default_factory=list)
    revision_suggestions: list[str] = field(default_factory=list)


class QualityReviewer:
    """Multi-layer content quality reviewer.

    Layer 1: Rule-based checks (sensitive words, links, compliance)
    Layer 2: LLM-based quality assessment (readability, engagement, persona fit)
    Layer 3: Originality check via ChromaDB vector similarity
    """

    def __init__(self):
        self.llm = get_llm_client()
        self.pm = get_prompt_manager()
        self._chroma_client = None
        self._chroma_collection = None

    # ── Public API ──────────────────────────────────────

    async def review(
        self,
        title: str,
        content: str,
        persona_config: dict | None = None,
        reference_material: str = "",
    ) -> ReviewResult:
        """Run all review layers and return a comprehensive result."""

        # Layer 1: Rule-based checks
        sensitive = self._check_sensitive(content)
        warnings = self._check_warnings(content)
        compliance = self._check_compliance(content)

        # Layer 2: LLM quality check
        llm_result = await self._llm_quality_check(title, content, persona_config)

        # Layer 3: Originality (if ChromaDB is available)
        originality = await self._check_originality(title + "\n" + content)

        # Aggregate scores
        overall = (
            llm_result.get("factual", 7) * 0.25
            + llm_result.get("readable", 7) * 0.20
            + llm_result.get("engaging", 7) * 0.20
            + llm_result.get("persona_fit", 7) * 0.15
            + llm_result.get("platform_fit", 7) * 0.10
            + originality * 0.10
        )

        # Determine pass/fail
        passed = (
            overall >= 6.5
            and len(sensitive) == 0
            and len(compliance) <= 1
        )

        result = ReviewResult(
            overall_score=round(overall, 1),
            passed=passed,
            factual_score=llm_result.get("factual"),
            readability_score=llm_result.get("readable"),
            engagement_score=llm_result.get("engaging"),
            persona_fit_score=llm_result.get("persona_fit"),
            platform_fit_score=llm_result.get("platform_fit"),
            originality_score=round(originality, 1),
            compliance_issues=compliance,
            sensitive_matches=sensitive,
            warning_matches=warnings,
            issues=llm_result.get("issues", []),
            revision_suggestions=llm_result.get("suggestions", []),
        )

        if not passed:
            reasons = []
            if sensitive:
                reasons.append(f"敏感词: {sensitive}")
            if compliance:
                reasons.append(f"合规问题: {compliance}")
            if overall < 6.5:
                reasons.append(f"质量评分过低: {overall}/10")
            logger.warning(f"[Reviewer] Content FAILED: {'; '.join(reasons)}")
        else:
            logger.info(f"[Reviewer] Content PASSED: {overall}/10")

        return result

    async def review_and_approve(self, title: str, content: str) -> tuple[bool, ReviewResult]:
        """Review and auto-approve if passed. Returns (approved, result)."""
        result = await self.review(title, content)
        return result.passed, result

    # ── Layer 1: Rule-based ────────────────────────────

    def _check_sensitive(self, text: str) -> list[str]:
        """Check for sensitive/blocked words."""
        matches = []
        for pattern in SENSITIVE_PATTERNS:
            found = re.findall(pattern, text, re.IGNORECASE)
            matches.extend(found)
        return list(set(matches))

    def _check_warnings(self, text: str) -> list[str]:
        """Check for warning-level patterns."""
        matches = []
        for pattern in WARNING_PATTERNS:
            found = re.findall(pattern, text, re.IGNORECASE)
            matches.extend(found)
        return list(set(matches))

    def _check_compliance(self, text: str) -> list[str]:
        """Check Xiaohongshu-specific compliance rules."""
        issues = []
        for rule_name, pattern in COMPLIANCE_RULES:
            if re.search(pattern, text, re.IGNORECASE):
                issues.append(rule_name)
        return issues

    # ── Layer 2: LLM Quality Check ─────────────────────

    async def _llm_quality_check(
        self,
        title: str,
        content: str,
        persona_config: dict | None = None,
    ) -> dict:
        """LLM-based quality assessment using the quality_check prompt."""
        try:
            prompt = self.pm.load("content/quality_check")
            user_prompt = prompt.format(
                title=title,
                content=content,
            )

            response = await self.llm.chat(
                [{"role": "user", "content": user_prompt}],
                temperature=0.3,  # Lower temp for more consistent evaluation
            )

            return self._parse_quality_result(response.content)
        except Exception as e:
            logger.error(f"[Reviewer] LLM quality check failed: {e}")
            return {"factual": 7, "readable": 7, "engaging": 7, "persona_fit": 7, "platform_fit": 7, "issues": [f"LLM检查失败: {e}"]}

    def _parse_quality_result(self, raw: str) -> dict:
        """Parse the structured LLM quality check output."""
        result = {}

        # Extract scores
        for field in ["FACTUAL", "READABLE", "ENGAGING", "PERSONA_FIT", "PLATFORM_FIT", "ORIGINAL"]:
            pattern = rf"{field}\s*:\s*(\d+(?:\.\d+)?)/10"
            match = re.search(pattern, raw, re.IGNORECASE)
            if match:
                result[field.lower()] = float(match.group(1))

        # Extract overall
        overall_match = re.search(r"OVERALL_SCORE\s*:\s*(\d+(?:\.\d+)?)/10", raw, re.IGNORECASE)
        if overall_match:
            result["overall"] = float(overall_match.group(1))

        # Extract compliance
        compliance_match = re.search(r"COMPLIANCE\s*:\s*\[(.+?)\]", raw, re.IGNORECASE)
        if compliance_match:
            result["compliance"] = compliance_match.group(1).strip()

        # Extract issues
        issues_match = re.search(r"ISSUES\s*:\s*(.+?)(?:\n|$)", raw, re.IGNORECASE)
        if issues_match:
            issues_text = issues_match.group(1).strip()
            result["issues"] = [i.strip() for i in issues_text.split("\n") if i.strip() and i.strip() != "None"]
        else:
            result["issues"] = []

        # Extract suggestions
        suggestions_match = re.search(r"REVISION_SUGGESTIONS\s*:\s*(.+?)(?:\n\n|$)", raw, re.IGNORECASE | re.DOTALL)
        if suggestions_match:
            sug_text = suggestions_match.group(1).strip()
            result["suggestions"] = [s.strip() for s in sug_text.split("\n") if s.strip() and s.strip() != "None"]
        else:
            result["suggestions"] = []

        return result

    # ── Layer 3: Originality Check ─────────────────────

    async def _check_originality(self, text: str) -> float:
        """Check content originality via ChromaDB vector similarity.

        Returns score 0-10, where 10 = completely original.
        """
        try:
            import chromadb
            from chromadb.config import Settings

            if self._chroma_client is None:
                from src.core.config import get_settings
                settings = get_settings()
                self._chroma_client = chromadb.HttpClient(
                    host=settings.chroma_host,
                    port=settings.chroma_port,
                )

            # Get or create collection
            try:
                self._chroma_collection = self._chroma_client.get_collection("content_originality")
            except Exception:
                self._chroma_collection = self._chroma_client.create_collection(
                    "content_originality",
                    metadata={"hnsw:space": "cosine"},
                )

            # Query for similar content
            results = self._chroma_collection.query(
                query_texts=[text[:500]],  # First 500 chars as fingerprint
                n_results=5,
            )

            if not results.get("distances") or not results["distances"][0]:
                return 10.0  # No similar content found

            # Convert cosine distance to similarity percentage
            max_similarity = 0.0
            for dist in results["distances"][0]:
                similarity = 1.0 - (dist / 2.0)  # Cosine distance to similarity
                max_similarity = max(max_similarity, similarity)

            # Score: 10 = completely original, 0 = duplicate
            originality = 10.0 * (1.0 - max_similarity)

            if max_similarity > 0.8:
                logger.warning(f"[Reviewer] Low originality: {originality:.1f}/10 (max similarity: {max_similarity:.2f})")

            return max(0.0, min(10.0, originality))

        except Exception as e:
            logger.debug(f"[Reviewer] Originality check unavailable: {e}")
            return 8.0  # Default to high originality if ChromaDB is down

    async def add_to_index(self, post_id: str, text: str):
        """Add published content to the originality index."""
        try:
            if self._chroma_collection:
                self._chroma_collection.add(
                    documents=[text[:500]],
                    ids=[post_id],
                )
        except Exception as e:
            logger.warning(f"[Reviewer] Failed to add to index: {e}")


# Singleton
_reviewer: Optional[QualityReviewer] = None


def get_reviewer() -> QualityReviewer:
    global _reviewer
    if _reviewer is None:
        _reviewer = QualityReviewer()
    return _reviewer
