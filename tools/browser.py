from tools.base import Tool

PARAMETERS = {
    "type": "object",
    "properties": {
        "url": {"type": "string", "description": "Absolute URL to open."},
        "max_chars": {"type": "integer", "description": "Maximum characters to return. Default 3000."},
    },
    "required": ["url"],
}

MAX_TEXT = 3000


class BrowserSession:
    def __init__(self, headless=True, timeout=30000):
        self.headless = headless
        self.timeout = timeout
        self._playwright = None
        self._browser = None
        self._page = None

    def _ensure_page(self):
        if self._page is not None:
            return self._page
        try:
            from playwright.sync_api import sync_playwright
        except ImportError as exc:
            raise RuntimeError("playwright is not installed, so the browser tool is unavailable") from exc
        self._playwright = sync_playwright().start()
        self._browser = self._playwright.chromium.launch(headless=self.headless)
        self._page = self._browser.new_page()
        self._page.set_default_timeout(self.timeout)
        return self._page

    def read(self, url, max_chars=MAX_TEXT):
        if not url.startswith(("http://", "https://")):
            raise ValueError("url must start with http:// or https://")
        page = self._ensure_page()
        page.goto(url, wait_until="domcontentloaded")
        text = page.inner_text("body")
        title = page.title()
        return f"{title}\n{page.url}\n\n{text[:max_chars]}"

    def screenshot(self, path):
        page = self._ensure_page()
        page.screenshot(path=path, full_page=True)
        return path

    def close(self):
        if self._browser is not None:
            self._browser.close()
        if self._playwright is not None:
            self._playwright.stop()
        self._browser = None
        self._playwright = None
        self._page = None


def build(enabled=False):
    session = BrowserSession()

    def browse(arguments):
        if not enabled:
            raise ValueError("the browser tool is disabled; set BROWSER_ENABLED=true")
        return session.read(arguments.get("url", ""), int(arguments.get("max_chars") or MAX_TEXT))

    tool = Tool(
        name="browse_page",
        description="Open a page in a real headless browser and return its visible text. Use for pages that need JavaScript.",
        parameters=PARAMETERS,
        handler=browse,
    )
    return tool, session
