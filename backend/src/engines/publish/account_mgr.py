"""Account Manager — manages Xiaohongshu account sessions, proxies, and health."""

import uuid
from datetime import datetime, timezone
from typing import Optional
from dataclasses import dataclass, field

from loguru import logger
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.database import async_session_factory
from src.models.models import Account, AccountStatus


@dataclass
class AccountSession:
    """Runtime representation of an active account session."""
    account_id: uuid.UUID
    nickname: str
    cookie_data: dict = field(default_factory=dict)
    proxy_config: dict = field(default_factory=dict)
    is_logged_in: bool = False
    last_health_check: Optional[datetime] = None
    rate_limited_until: Optional[datetime] = None
    daily_post_count: int = 0
    consecutive_failures: int = 0


class AccountManager:
    """Manages Xiaohongshu account lifecycle.

    Responsibilities:
    - Session persistence (cookies in DB)
    - Proxy binding per account
    - Health monitoring and scoring
    - Rate limit tracking
    - Auto-tagging accounts for review when unhealthy
    """

    # Health score thresholds
    HEALTHY_THRESHOLD = 70.0
    WARNING_THRESHOLD = 40.0
    MAX_CONSECUTIVE_FAILURES = 3
    MAX_DAILY_POSTS_DEFAULT = 2

    def __init__(self):
        self._active_sessions: dict[str, AccountSession] = {}

    # ── Session Management ──────────────────────────────

    async def load_account(self, account_id: uuid.UUID) -> Optional[AccountSession]:
        """Load an account's session from the database."""
        if str(account_id) in self._active_sessions:
            return self._active_sessions[str(account_id)]

        async with async_session_factory() as db:
            account = await db.get(Account, account_id)
            if not account:
                logger.error(f"[AccountMgr] Account {account_id} not found")
                return None

            session = AccountSession(
                account_id=account.id,
                nickname=account.nickname,
                cookie_data=account.cookie_data or {},
                proxy_config=account.proxy_config or {},
                is_logged_in=account.status == AccountStatus.ACTIVE,
                daily_post_count=0,
                consecutive_failures=0,
            )
            self._active_sessions[str(account_id)] = session
            return session

    async def save_session(self, session: AccountSession):
        """Persist session cookies back to the database."""
        async with async_session_factory() as db:
            await db.execute(
                update(Account)
                .where(Account.id == session.account_id)
                .values(
                    cookie_data=session.cookie_data,
                    updated_at=datetime.now(timezone.utc),
                )
            )
            await db.commit()
        logger.debug(f"[AccountMgr] Saved session for {session.nickname}")

    async def set_login_status(self, account_id: uuid.UUID, logged_in: bool):
        """Update the login status of an account."""
        async with async_session_factory() as db:
            status = AccountStatus.ACTIVE if logged_in else AccountStatus.OFFLINE
            await db.execute(
                update(Account)
                .where(Account.id == account_id)
                .values(status=status, updated_at=datetime.now(timezone.utc))
            )
            await db.commit()

        session = self._active_sessions.get(str(account_id))
        if session:
            session.is_logged_in = logged_in

    # ── Health Monitoring ───────────────────────────────

    async def health_check(self, account_id: uuid.UUID) -> float:
        """Run a health check on an account. Returns a health score (0-100)."""
        session = self._active_sessions.get(str(account_id))
        if not session:
            session = await self.load_account(account_id)
        if not session:
            return 0.0

        score = 100.0

        # Penalty for not being logged in
        if not session.is_logged_in:
            score -= 30.0

        # Penalty for consecutive failures
        score -= session.consecutive_failures * 15.0

        # Penalty for rate limiting
        if session.rate_limited_until and session.rate_limited_until > datetime.now(timezone.utc):
            score -= 25.0

        # Penalty for exceeding daily limit
        if session.daily_post_count >= self.MAX_DAILY_POSTS_DEFAULT:
            score -= 10.0

        score = max(0.0, min(100.0, score))

        # Persist health score
        async with async_session_factory() as db:
            await db.execute(
                update(Account)
                .where(Account.id == account_id)
                .values(
                    health_score=score,
                    status=self._score_to_status(score),
                    updated_at=datetime.now(timezone.utc),
                )
            )
            await db.commit()

        session.last_health_check = datetime.now(timezone.utc)
        logger.info(f"[AccountMgr] Health check for {session.nickname}: {score:.0f}/100 ({self._score_to_status(score).value})")
        return score

    async def record_post_success(self, account_id: uuid.UUID):
        """Record a successful post for an account."""
        session = self._active_sessions.get(str(account_id))
        if session:
            session.daily_post_count += 1
            session.consecutive_failures = 0

        async with async_session_factory() as db:
            account = await db.get(Account, account_id)
            if account:
                account.total_posts += 1
                account.updated_at = datetime.now(timezone.utc)
                await db.commit()

    async def record_post_failure(self, account_id: uuid.UUID, error: str):
        """Record a failed post attempt."""
        session = self._active_sessions.get(str(account_id))
        if session:
            session.consecutive_failures += 1

            # Auto-disable if too many failures
            if session.consecutive_failures >= self.MAX_CONSECUTIVE_FAILURES:
                logger.warning(
                    f"[AccountMgr] {session.nickname} has {session.consecutive_failures} "
                    f"consecutive failures — marking as LIMITED"
                )
                await self._update_status(account_id, AccountStatus.LIMITED)

    async def record_rate_limit(self, account_id: uuid.UUID, until: datetime):
        """Record that an account has been rate limited."""
        session = self._active_sessions.get(str(account_id))
        if session:
            session.rate_limited_until = until
        logger.warning(f"[AccountMgr] Account {account_id} rate limited until {until}")

    # ── Proxy Management ────────────────────────────────

    async def set_proxy(self, account_id: uuid.UUID, proxy_config: dict):
        """Bind a proxy to an account."""
        async with async_session_factory() as db:
            await db.execute(
                update(Account)
                .where(Account.id == account_id)
                .values(proxy_config=proxy_config, updated_at=datetime.now(timezone.utc))
            )
            await db.commit()

        session = self._active_sessions.get(str(account_id))
        if session:
            session.proxy_config = proxy_config
        logger.info(f"[AccountMgr] Proxy configured for {account_id}")

    def get_proxy_for_session(self, session: AccountSession) -> Optional[str]:
        """Get the proxy URL for a session, if configured."""
        cfg = session.proxy_config or {}
        if cfg.get("enabled") and cfg.get("url"):
            return cfg["url"]
        return None

    # ── Daily Reset ─────────────────────────────────────

    async def reset_daily_counters(self):
        """Reset daily post counters for all active sessions."""
        for session in self._active_sessions.values():
            session.daily_post_count = 0
        logger.info("[AccountMgr] Daily counters reset")

    async def get_available_accounts(self) -> list[AccountSession]:
        """Get all accounts that are healthy enough to post."""
        async with async_session_factory() as db:
            result = await db.execute(
                select(Account).where(
                    Account.status.in_([AccountStatus.ACTIVE]),
                    Account.health_score >= self.HEALTHY_THRESHOLD,
                )
            )
            accounts = result.scalars().all()

        sessions = []
        for account in accounts:
            session = await self.load_account(account.id)
            if session and session.daily_post_count < account.daily_post_limit:
                sessions.append(session)

        return sessions

    # ── Helpers ─────────────────────────────────────────

    @staticmethod
    def _score_to_status(score: float) -> AccountStatus:
        if score >= AccountManager.HEALTHY_THRESHOLD:
            return AccountStatus.ACTIVE
        elif score >= AccountManager.WARNING_THRESHOLD:
            return AccountStatus.LIMITED
        else:
            return AccountStatus.BANNED

    async def _update_status(self, account_id: uuid.UUID, status: AccountStatus):
        async with async_session_factory() as db:
            await db.execute(
                update(Account)
                .where(Account.id == account_id)
                .values(status=status, updated_at=datetime.now(timezone.utc))
            )
            await db.commit()


# Singleton
_account_mgr: Optional[AccountManager] = None


def get_account_manager() -> AccountManager:
    global _account_mgr
    if _account_mgr is None:
        _account_mgr = AccountManager()
    return _account_mgr
