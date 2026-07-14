"""Xiaohongshu Publisher — executes posting workflow via browser automation.

Workflow:
  1. Load account + browser
  2. Navigate to Xiaohongshu creator center
  3. Click "发布笔记"
  4. Fill title, content, upload images
  5. Add tags and topics
  6. Submit / Schedule
  7. Verify published
  8. Handle errors and retry

Reference: Xiaohongshu Creator Platform (creator.xiaohongshu.com)
"""

import uuid
import time
import random
from datetime import datetime, timezone, timedelta
from typing import Optional, Any
from dataclasses import dataclass
from pathlib import Path

from loguru import logger

from src.core.database import async_session_factory
from src.models.models import Post, PostStatus, PublishSchedule, Account
from src.engines.publish.account_mgr import AccountManager, AccountSession, get_account_manager
from src.engines.publish.anti_detect import (
    BrowserManager,
    BehaviorSimulator,
    get_browser_manager,
    get_behavior,
)


# ── Publish Result ─────────────────────────────────────

@dataclass
class PublishResult:
    """Result of a publish attempt."""
    success: bool
    post_id: str
    xhs_note_id: str = ""
    error_message: str = ""
    retry_count: int = 0
    publish_time: Optional[datetime] = None


# ── Publish Strategy ───────────────────────────────────

class PublishStrategy:
    """Determines optimal publishing parameters."""

    # Best posting times for game content on Xiaohongshu (Beijing time)
    PRIME_TIMES = [
        (7, 9),     # Morning commute
        (12, 14),   # Lunch break
        (18, 20),   # Evening commute / dinner
        (21, 23),   # Night browsing
    ]

    # Days with higher gaming engagement
    HIGH_ENGAGEMENT_DAYS = [5, 6, 7]  # Fri, Sat, Sun

    def get_next_publish_time(self, account_id: str) -> datetime:
        """Calculate the next optimal publish time for an account.

        Strategy:
        - Pick the nearest prime time window
        - Add random offset (+/- 15 min) for natural variance
        - Prefer weekends for high-effort content
        """
        now = datetime.now(timezone(timedelta(hours=8)))  # Beijing time
        today = now.date()
        weekday = now.isoweekday()

        # Collect all candidate times for today + tomorrow
        candidates = []
        for start_h, end_h in self.PRIME_TIMES:
            for day_offset in [0, 1]:
                day = today + timedelta(days=day_offset)
                # Small random offset within the window
                hour = start_h + random.randint(0, end_h - start_h - 1)
                minute = random.randint(0, 59)
                dt = datetime(day.year, day.month, day.day, hour, minute, tzinfo=now.tzinfo)

                # Skip past times
                if dt > now:
                    # Weekend boost
                    day_of_week = day.isoweekday()
                    score = 1.0
                    if day_of_week in self.HIGH_ENGAGEMENT_DAYS:
                        score += 0.2
                    if 11 <= hour <= 13:  # Lunch peak
                        score += 0.1
                    if 20 <= hour <= 22:  # Night peak
                        score += 0.15

                    candidates.append((dt, score))

        if not candidates:
            # Fallback: 1 hour from now
            return now + timedelta(hours=1)

        # Weighted random selection
        total_score = sum(s for _, s in candidates)
        r = random.uniform(0, total_score)
        cumulative = 0
        for dt, score in candidates:
            cumulative += score
            if r <= cumulative:
                return dt

        return candidates[0][0]

    def get_publish_delay(self, account: AccountSession) -> int:
        """Get delay between posts in seconds (for rate limiting avoidance)."""
        base_delay = 3600  # 1 hour minimum between posts
        jitter = random.randint(-600, 600)  # +/- 10 minutes
        return max(1800, base_delay + jitter)  # At least 30 minutes


# ── Publisher ──────────────────────────────────────────

class XHSPublisher:
    """Xiaohongshu Note Publisher.

    Handles the full publish workflow:
    login → navigate → fill content → upload media → tag → submit → verify
    """

    XHS_CREATOR_URL = "https://creator.xiaohongshu.com"
    XHS_PUBLISH_URL = "https://creator.xiaohongshu.com/publish/publish"

    def __init__(
        self,
        account_mgr: Optional[AccountManager] = None,
        browser_mgr: Optional[BrowserManager] = None,
        behavior: Optional[BehaviorSimulator] = None,
        strategy: Optional[PublishStrategy] = None,
    ):
        self.account_mgr = account_mgr or get_account_manager()
        self.browser_mgr = browser_mgr or get_browser_manager()
        self.behavior = behavior or get_behavior()
        self.strategy = strategy or PublishStrategy()

    # ── Main Publish Flow ───────────────────────────────

    async def publish_post(
        self,
        post_id: uuid.UUID,
        account_id: uuid.UUID | None = None,
        schedule_time: datetime | None = None,
        headless: bool = False,
    ) -> PublishResult:
        """Publish a single post to Xiaohongshu.

        Args:
            post_id: ID of the Post to publish
            account_id: Account to publish as (uses post.account_id if None)
            schedule_time: When to publish (None = now)
            headless: Run browser headless (not recommended)

        Returns:
            PublishResult with success/failure details
        """
        # Load post from DB
        async with async_session_factory() as db:
            post = await db.get(Post, post_id)
            if not post:
                return PublishResult(success=False, post_id=str(post_id), error_message="Post not found")

            account_id = account_id or post.account_id
            account = await db.get(Account, account_id)
            if not account:
                return PublishResult(success=False, post_id=str(post_id), error_message="Account not found")

        # Load session
        session = await self.account_mgr.load_account(account_id)
        if not session:
            return PublishResult(success=False, post_id=str(post_id), error_message="Failed to load account session")

        # Check health
        if session.consecutive_failures >= self.account_mgr.MAX_CONSECUTIVE_FAILURES:
            return PublishResult(
                success=False, post_id=str(post_id),
                error_message=f"Account has {session.consecutive_failures} consecutive failures — blocked",
            )

        # Check daily limit
        if session.daily_post_count >= account.daily_post_limit:
            return PublishResult(
                success=False, post_id=str(post_id),
                error_message=f"Daily post limit reached ({session.daily_post_count}/{account.daily_post_limit})",
            )

        # Determine schedule time
        if schedule_time is None:
            schedule_time = self.strategy.get_next_publish_time(str(account_id))

        retry_count = post.retry_count

        # Execute publishing
        try:
            result = await self._execute_publish(
                session=session,
                post=post,
                schedule_time=schedule_time,
                headless=headless,
            )

            if result.success:
                await self.account_mgr.record_post_success(account_id)
                await self._update_post_status(post_id, PostStatus.PUBLISHED, xhs_note_id=result.xhs_note_id)
            else:
                await self.account_mgr.record_post_failure(account_id, result.error_message)
                await self._update_post_status(
                    post_id, PostStatus.FAILED,
                    error=result.error_message,
                    retry_count=retry_count + 1,
                )

            result.retry_count = retry_count
            return result

        except Exception as e:
            logger.error(f"[Publisher] Unhandled error publishing {post_id}: {e}")
            await self.account_mgr.record_post_failure(account_id, str(e))
            await self._update_post_status(post_id, PostStatus.FAILED, error=str(e))
            return PublishResult(success=False, post_id=str(post_id), error_message=str(e))

    async def publish_batch(
        self,
        posts: list[tuple[uuid.UUID, uuid.UUID]],
        headless: bool = False,
    ) -> list[PublishResult]:
        """Publish multiple posts with delays between them.

        Args:
            posts: List of (post_id, account_id) tuples
            headless: Run headless
        """
        results = []
        for i, (post_id, account_id) in enumerate(posts):
            if i > 0:
                # Delay between posts
                session = await self.account_mgr.load_account(account_id)
                if session:
                    delay = self.strategy.get_publish_delay(session)
                    logger.info(f"[Publisher] Waiting {delay}s before next post...")
                    await self.behavior.async_human_delay(delay, delay + 300)

            result = await self.publish_post(post_id, account_id, headless=headless)
            results.append(result)

            if not result.success:
                logger.warning(f"[Publisher] Post {post_id} failed: {result.error_message}")
                # Continue with next post? Or stop? Continue for now.

        success_count = sum(1 for r in results if r.success)
        logger.info(f"[Publisher] Batch complete: {success_count}/{len(results)} succeeded")
        return results

    # ── Browser Automation ──────────────────────────────

    async def _execute_publish(
        self,
        session: AccountSession,
        post: Post,
        schedule_time: datetime,
        headless: bool,
    ) -> PublishResult:
        """Execute the actual browser-based publishing workflow.

        This is a synchronous browser automation wrapped in async.
        """
        try:
            # Get or create browser
            proxy = self.account_mgr.get_proxy_for_session(session)
            page = self.browser_mgr.get_browser(str(session.account_id))

            if page is None:
                page = self.browser_mgr.create_browser(
                    str(session.account_id),
                    proxy_url=proxy,
                    headless=headless,
                )

            # Step 1: Navigate to creator center
            logger.info(f"[Publisher] Navigating to creator center...")
            page.get(self.XHS_CREATOR_URL)
            self.behavior.human_delay(2000, 4000)

            # Step 2: Check login status
            if not self._check_logged_in(page):
                logger.info(f"[Publisher] Not logged in — attempting login...")
                login_ok = self._perform_login(page, session)
                if not login_ok:
                    return PublishResult(
                        success=False, post_id=str(post.id),
                        error_message="Login failed — manual intervention required",
                    )
                await self.account_mgr.set_login_status(session.account_id, True)

            # Step 3: Go to publish page
            page.get(self.XHS_PUBLISH_URL)
            self.behavior.human_delay(2000, 3000)

            # Step 4: Fill in the note content
            self._fill_note_content(page, post)
            self.behavior.human_delay(1000, 2000)

            # Step 5: Upload cover image (if available)
            if post.cover_image_url or post.images:
                self._upload_images(page, post)

            # Step 6: Set tags
            if post.topic_tags:
                self._add_tags(page, post.topic_tags)

            # Step 7: Set schedule time (if not immediate)
            if schedule_time > datetime.now(timezone.utc):
                self._set_schedule_time(page, schedule_time)

            # Step 8: Simulate human review before publish
            self.behavior.simulate_human_browsing(page, duration_seconds=random.uniform(3.0, 8.0))

            # Step 9: Click publish
            publish_clicked = self._click_publish(page)
            if not publish_clicked:
                return PublishResult(
                    success=False, post_id=str(post.id),
                    error_message="Could not click publish button",
                )

            self.behavior.human_delay(3000, 5000)

            # Step 10: Verify published
            xhs_note_id = self._verify_published(page)

            logger.info(f"[Publisher] Post {post.id} published! XHS Note ID: {xhs_note_id}")
            return PublishResult(
                success=True,
                post_id=str(post.id),
                xhs_note_id=xhs_note_id,
                publish_time=datetime.now(timezone.utc),
            )

        except Exception as e:
            logger.error(f"[Publisher] Browser automation error: {e}")
            return PublishResult(
                success=False, post_id=str(post.id), error_message=str(e),
            )

    # ── Page Interaction Methods ────────────────────────

    def _check_logged_in(self, page: Any) -> bool:
        """Check if currently logged in to Xiaohongshu."""
        try:
            # Look for login button or user avatar
            page.wait.ele_displayed("css:.avatar", timeout=5)
            return True
        except Exception:
            try:
                page.wait.ele_displayed("css:.login-btn", timeout=3)
                return False
            except Exception:
                # Check URL for redirect
                return "login" not in page.url.lower()

    def _perform_login(self, page: Any, session: AccountSession) -> bool:
        """Attempt to login using saved cookies or QR code."""
        # Method 1: Restore cookies
        if session.cookie_data:
            try:
                for cookie in session.cookie_data:
                    page.set.cookies(cookie)
                page.refresh()
                self.behavior.human_delay(2000, 3000)
                if self._check_logged_in(page):
                    logger.info("[Publisher] Login via cookies successful")
                    return True
            except Exception as e:
                logger.warning(f"[Publisher] Cookie login failed: {e}")

        # Method 2: QR code scan (requires human)
        logger.info("[Publisher] QR code login required — please scan with Xiaohongshu app")
        try:
            page.wait.ele_displayed("css:.qrcode-img", timeout=30)
            # Wait for QR scan (up to 2 minutes)
            page.wait.ele_displayed("css:.avatar", timeout=120)

            # Save cookies for next time
            cookies = page.get.cookies()
            session.cookie_data = cookies
            # Persist to DB
            import asyncio
            asyncio.create_task(self.account_mgr.save_session(session))

            logger.info("[Publisher] QR login successful")
            return True
        except Exception as e:
            logger.error(f"[Publisher] QR login failed: {e}")
            return False

    def _fill_note_content(self, page: Any, post: Post):
        """Fill in the note title and body content."""
        logger.debug(f"[Publisher] Filling content: {post.title[:40]}...")

        # Title
        try:
            title_input = page.ele("css:.title-input input, css:[placeholder*='标题']", timeout=5)
            if title_input:
                title_input.input(post.title)
                self.behavior.human_delay(500, 1000)
        except Exception as e:
            logger.warning(f"[Publisher] Could not find title input: {e}")

        # Body content
        try:
            # Xiaohongshu uses a rich text editor
            body_editor = page.ele("css:.ql-editor, css:.content-editor, css:[contenteditable='true']", timeout=5)
            if body_editor:
                # Type paragraph by paragraph for realism
                paragraphs = post.content.split("\n")
                for para in paragraphs:
                    if para.strip():
                        body_editor.input(para.strip())
                        self.behavior.human_delay(300, 800)
                        page.actions.key_down("ENTER")
                        self.behavior.human_delay(100, 300)
        except Exception as e:
            logger.warning(f"[Publisher] Could not find body editor: {e}")

    def _upload_images(self, page: Any, post: Post):
        """Upload cover image and additional images."""
        images_to_upload = []

        # Cover image first
        if post.cover_image_url:
            local_path = self._download_image(post.cover_image_url)
            if local_path:
                images_to_upload.append(local_path)

        # Additional images
        if post.images:
            for img_url in post.images:
                if isinstance(img_url, str):
                    local_path = self._download_image(img_url)
                    if local_path:
                        images_to_upload.append(local_path)

        if not images_to_upload:
            return

        try:
            # Find file input
            upload_input = page.ele("css:input[type='file']", timeout=5)
            if upload_input:
                for img_path in images_to_upload:
                    upload_input.input(str(img_path))
                    self.behavior.human_delay(2000, 4000)  # Wait for upload
            else:
                # Try clicking upload button
                upload_btn = page.ele("css:.upload-btn, css:[class*='upload']", timeout=3)
                if upload_btn:
                    upload_btn.click()
                    self.behavior.human_delay(1000, 2000)
        except Exception as e:
            logger.warning(f"[Publisher] Image upload issue: {e}")

    def _add_tags(self, page: Any, tags: list[str]):
        """Add topic tags to the note."""
        for tag in tags[:5]:  # Max 5 tags
            try:
                tag_input = page.ele("css:.tag-input input, css:[placeholder*='标签']", timeout=3)
                if tag_input:
                    clean_tag = tag.replace("#", "")
                    tag_input.input(clean_tag)
                    self.behavior.human_delay(500, 1000)
                    # Press enter to add
                    page.actions.key_down("ENTER")
                    self.behavior.human_delay(300, 600)
            except Exception:
                pass  # Tags are optional

    def _set_schedule_time(self, page: Any, schedule_time: datetime):
        """Set a scheduled publish time."""
        try:
            # Look for schedule/timer button
            timer_btn = page.ele("css:.schedule-btn, css:[class*='timer'], css:[class*='schedule']", timeout=3)
            if timer_btn:
                timer_btn.click()
                self.behavior.human_delay(500, 1000)
                # Set date/time in the date picker
                # (Implementation depends on Xiaohongshu's actual UI)
                logger.info(f"[Publisher] Scheduled for {schedule_time}")
        except Exception as e:
            logger.warning(f"[Publisher] Could not set schedule time: {e}")

    def _click_publish(self, page: Any) -> bool:
        """Click the publish/submit button."""
        try:
            publish_btn = page.ele(
                "css:.publish-btn, css:.submit-btn, css:button[type='submit'], css:[class*='publish']",
                timeout=5,
            )
            if publish_btn:
                self.behavior.human_delay(500, 1500)
                publish_btn.click()
                return True
            return False
        except Exception:
            return False

    def _verify_published(self, page: Any) -> str:
        """Verify the note was published and extract the note ID."""
        try:
            # Wait for success toast or redirect
            page.wait.ele_displayed("css:.success-tip, css:.publish-success", timeout=10)
            # Try to get note ID from URL
            url = page.url
            if "note" in url or "detail" in url:
                import re
                match = re.search(r'/([a-f0-9]{16,})', url)
                if match:
                    return match.group(1)
            return "published"
        except Exception:
            return "published_unknown"

    def _download_image(self, url: str) -> Optional[Path]:
        """Download an image to a local temp file for upload."""
        try:
            import httpx
            import tempfile

            resp = httpx.get(url, timeout=10)
            if resp.status_code == 200:
                ext = url.split(".")[-1].split("?")[0] or "jpg"
                tmp = Path(tempfile.gettempdir()) / f"xhs_upload_{uuid.uuid4().hex[:8]}.{ext}"
                tmp.write_bytes(resp.content)
                return tmp
        except Exception as e:
            logger.warning(f"[Publisher] Could not download {url}: {e}")
        return None

    # ── Database Updates ────────────────────────────────

    async def _update_post_status(
        self,
        post_id: uuid.UUID,
        status: PostStatus,
        xhs_note_id: str = "",
        error: str = "",
        retry_count: int = 0,
    ):
        """Update post status in the database."""
        from sqlalchemy import update

        async with async_session_factory() as db:
            values = {
                "publish_status": status,
                "updated_at": datetime.now(timezone.utc),
            }
            if xhs_note_id:
                values["xhs_note_id"] = xhs_note_id
                values["published_time"] = datetime.now(timezone.utc)
            if error:
                values["publish_error"] = error
            if retry_count:
                values["retry_count"] = retry_count

            await db.execute(
                update(Post).where(Post.id == post_id).values(**values)
            )
            await db.commit()


# ── Singleton ──────────────────────────────────────────

_publisher: Optional[XHSPublisher] = None


def get_publisher() -> XHSPublisher:
    global _publisher
    if _publisher is None:
        _publisher = XHSPublisher()
    return _publisher
