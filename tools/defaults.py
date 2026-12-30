from tools import browser, clock, fetch_page, files, web_search
from tools.registry import ToolRegistry


def build_registry(settings):
    registry = ToolRegistry()
    registry.register(clock.build())
    registry.register(fetch_page.build(timeout=settings.request_timeout))
    registry.register(web_search.build(api_key=settings.search_api_key, timeout=settings.request_timeout))
    for tool in files.build(settings.workspace_dir):
        registry.register(tool)
    browser_tool, browser_session = browser.build(enabled=settings.browser_enabled)
    registry.register(browser_tool)
    return registry, browser_session
