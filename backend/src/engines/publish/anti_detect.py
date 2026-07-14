"""Anti-Detection Layer — browser fingerprint management and behavior simulation.

Uses DrissionPage (ChromiumPage) for browser automation because:
- CDP-based: harder to detect than WebDriver-based approaches
- Built-in stealth features
- Supports proxy per instance
- Handles fingerprint randomization

Architecture:
  BrowserPool → manages browser instances
  FingerprintManager → randomizes device fingerprints
  BehaviorSimulator → human-like mouse/keyboard patterns
"""

import random
import time
import asyncio
from typing import Optional, Any
from dataclasses import dataclass, field
from pathlib import Path

from loguru import logger

from src.core.config import get_settings

settings = get_settings()


# ── Fingerprint Configurations ─────────────────────────

@dataclass
class Fingerprint:
    """A browser fingerprint profile."""

    user_agent: str
    viewport_width: int
    viewport_height: int
    platform: str
    language: str = "zh-CN,zh;q=0.9,en;q=0.8"
    timezone: str = "Asia/Shanghai"
    hardware_concurrency: int = 8
    device_memory: int = 8
    touch_support: bool = False

    # Canvas / WebGL noise
    canvas_noise: bool = True
    webgl_vendor: str = "Google Inc. (Intel)"
    webgl_renderer: str = "ANGLE (Intel, Intel(R) UHD Graphics 630 Direct3D11 vs_5_0 ps_5_0, D3D11)"

    # Geolocation (Beijing area)
    latitude: float = 39.9042
    longitude: float = 116.4074


# Pool of realistic Chinese user fingerprints
FINGERPRINT_POOL = [
    Fingerprint(
        user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
        viewport_width=1920, viewport_height=1080, platform="Win32",
    ),
    Fingerprint(
        user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36 Edg/124.0.0.0",
        viewport_width=1536, viewport_height=864, platform="Win32",
    ),
    Fingerprint(
        user_agent="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
        viewport_width=1680, viewport_height=1050, platform="MacIntel",
        webgl_vendor="Apple Inc.", webgl_renderer="ANGLE (Apple, Apple M1 Pro, OpenGL 4.1)",
    ),
    Fingerprint(
        user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36",
        viewport_width=1440, viewport_height=900, platform="Win32",
        hardware_concurrency=4, device_memory=4,
    ),
]


class FingerprintManager:
    """Manages browser fingerprint randomization."""

    def __init__(self):
        self._used_fingerprints: set[int] = set()

    def get_random_fingerprint(self, account_id: str | None = None) -> Fingerprint:
        """Get a random fingerprint, optionally deterministic per account."""
        if account_id:
            # Deterministic: same account always gets the same fingerprint
            seed = hash(account_id) % len(FINGERPRINT_POOL)
            return FINGERPRINT_POOL[seed]

        # Random, avoiding recently used
        available = [i for i in range(len(FINGERPRINT_POOL)) if i not in self._used_fingerprints]
        if not available:
            self._used_fingerprints.clear()
            available = list(range(len(FINGERPRINT_POOL)))

        idx = random.choice(available)
        self._used_fingerprints.add(idx)
        return FINGERPRINT_POOL[idx]

    def get_stealth_scripts(self) -> list[str]:
        """JavaScript snippets to inject for anti-detection."""
        return [
            # Override navigator properties
            """
            Object.defineProperty(navigator, 'webdriver', { get: () => false });
            Object.defineProperty(navigator, 'plugins', { get: () => [1, 2, 3, 4, 5] });
            Object.defineProperty(navigator, 'languages', { get: () => ['zh-CN', 'zh', 'en'] });

            // Override chrome.runtime
            window.chrome = { runtime: {} };

            // Override permissions
            const originalQuery = window.navigator.permissions.query;
            window.navigator.permissions.query = (parameters) => (
                parameters.name === 'notifications' ?
                Promise.resolve({ state: Notification.permission }) :
                originalQuery(parameters)
            );
            """,
        ]


# ── Behavior Simulation ────────────────────────────────

class BehaviorSimulator:
    """Simulates human-like mouse and keyboard behavior."""

    @staticmethod
    def human_delay(min_ms: int = 200, max_ms: int = 1500):
        """Random delay between min and max milliseconds."""
        time.sleep(random.randint(min_ms, max_ms) / 1000.0)

    @staticmethod
    async def async_human_delay(min_ms: int = 200, max_ms: int = 1500):
        """Async version of human delay."""
        await asyncio.sleep(random.randint(min_ms, max_ms) / 1000.0)

    @staticmethod
    def typing_delay(char: str) -> float:
        """Realistic typing delay based on character type."""
        if char in " \n":
            return random.uniform(0.05, 0.15)
        if char in "，。！？、；："": ""''（）【】":
            return random.uniform(0.08, 0.2)
        return random.uniform(0.03, 0.12)

    @staticmethod
    def generate_mouse_path(
        from_x: float, from_y: float,
        to_x: float, to_y: float,
        steps: int = 30,
    ) -> list[tuple[int, int]]:
        """Generate a human-like mouse movement path with Bezier curves."""
        # Add random control point for curvature
        cx = from_x + (to_x - from_x) * random.uniform(0.3, 0.7) + random.randint(-50, 50)
        cy = from_y + (to_y - from_y) * random.uniform(0.3, 0.7) + random.randint(-30, 30)

        path = []
        for i in range(steps):
            t = i / (steps - 1)
            # Quadratic Bezier
            x = (1 - t) ** 2 * from_x + 2 * (1 - t) * t * cx + t ** 2 * to_x
            y = (1 - t) ** 2 * from_y + 2 * (1 - t) * t * cy + t ** 2 * to_y
            # Add micro-jitter
            x += random.gauss(0, 1.5)
            y += random.gauss(0, 1.5)
            path.append((int(x), int(y)))

        return path

    @staticmethod
    def random_scroll(page: Any, min_scrolls: int = 2, max_scrolls: int = 6):
        """Simulate random scrolling behavior."""
        import time
        for _ in range(random.randint(min_scrolls, max_scrolls)):
            delta = random.randint(200, 800)
            page.scroll.down(delta)
            time.sleep(random.uniform(0.5, 2.0))

    @staticmethod
    def simulate_human_browsing(page: Any, duration_seconds: float = 5.0):
        """Simulate a human browsing a page for a duration."""
        import time
        start = time.time()
        while time.time() - start < duration_seconds:
            action = random.choice(["scroll", "pause", "micro_move"])
            if action == "scroll":
                page.scroll.down(random.randint(100, 400))
                time.sleep(random.uniform(0.5, 1.5))
            elif action == "pause":
                time.sleep(random.uniform(1.0, 3.0))
            else:
                # Micro mouse move (implemented by the specific browser driver)
                time.sleep(random.uniform(0.3, 0.8))


# ── Browser Manager ────────────────────────────────────

class BrowserManager:
    """Manages DrissionPage browser instances with anti-detection.

    Each account gets:
    - Its own browser profile (data dir)
    - Unique fingerprint
    - Dedicated proxy (if configured)
    """

    def __init__(self):
        self.fingerprint_mgr = FingerprintManager()
        self.behavior = BehaviorSimulator()
        self._active_browsers: dict[str, Any] = {}

    def create_browser(
        self,
        account_id: str,
        proxy_url: str | None = None,
        headless: bool = False,
    ) -> Any:
        """Create a new DrissionPage ChromiumPage with anti-detection.

        Args:
            account_id: Account to create browser for
            proxy_url: Optional proxy URL (e.g., 'http://user:pass@ip:port')
            headless: Whether to run headless (NOT recommended for anti-detection)

        Returns:
            DrissionPage ChromiumPage instance
        """
        try:
            from DrissionPage import ChromiumPage, ChromiumOptions

            fp = self.fingerprint_mgr.get_random_fingerprint(account_id)

            co = ChromiumOptions()

            # Anti-detection settings
            co.set_argument("--disable-blink-features=AutomationControlled")
            co.set_argument(f"--window-size={fp.viewport_width},{fp.viewport_height}")
            co.set_argument(f"--user-agent={fp.user_agent}")
            co.set_argument("--disable-infobars")
            co.set_argument("--no-sandbox")
            co.set_argument("--disable-gpu")
            co.set_argument("--disable-dev-shm-usage")
            co.set_argument("--lang=zh-CN")

            # Disable automation flags
            co.set_argument("--disable-features=TranslateUI")
            co.set_argument("--disable-features=OptimizationHints")

            # Browser data directory (per account for persistent sessions)
            user_data_dir = Path(settings.__class__.model_config.get(
                "user_data_dir",
                str(Path.home() / ".xhs_agent" / "browser_data" / account_id[:8])
            ))
            co.set_paths(user_data_path=str(user_data_dir))

            # Proxy
            if proxy_url:
                co.set_argument(f"--proxy-server={proxy_url}")

            if headless:
                co.headless(True)

            # Auto port
            co.auto_port()

            page = ChromiumPage(co)

            # Inject stealth scripts
            tab = page.get_tab()
            if tab:
                for script in self.fingerprint_mgr.get_stealth_scripts():
                    try:
                        tab.run_js(script)
                    except Exception:
                        pass  # Best effort

            self._active_browsers[account_id] = page
            logger.info(f"[BrowserMgr] Browser created for {account_id[:8]}... UA: {fp.user_agent[:60]}...")
            return page

        except ImportError:
            logger.error(
                "[BrowserMgr] DrissionPage not installed. "
                "Install with: pip install DrissionPage"
            )
            raise
        except Exception as e:
            logger.error(f"[BrowserMgr] Failed to create browser: {e}")
            raise

    def get_browser(self, account_id: str) -> Optional[Any]:
        """Get an existing browser instance for an account."""
        return self._active_browsers.get(account_id)

    def close_browser(self, account_id: str):
        """Close and remove a browser instance."""
        browser = self._active_browsers.pop(account_id, None)
        if browser:
            try:
                browser.quit()
            except Exception as e:
                logger.warning(f"[BrowserMgr] Error closing browser: {e}")
            logger.info(f"[BrowserMgr] Browser closed for {account_id[:8]}...")

    def close_all(self):
        """Close all browsers."""
        for account_id in list(self._active_browsers.keys()):
            self.close_browser(account_id)


# ── Global Instances ───────────────────────────────────

_browser_mgr: Optional[BrowserManager] = None
_behavior: Optional[BehaviorSimulator] = None
_fingerprint: Optional[FingerprintManager] = None


def get_browser_manager() -> BrowserManager:
    global _browser_mgr
    if _browser_mgr is None:
        _browser_mgr = BrowserManager()
    return _browser_mgr


def get_behavior() -> BehaviorSimulator:
    global _behavior
    if _behavior is None:
        _behavior = BehaviorSimulator()
    return _behavior


def get_fingerprint_manager() -> FingerprintManager:
    global _fingerprint
    if _fingerprint is None:
        _fingerprint = FingerprintManager()
    return _fingerprint
