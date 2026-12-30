import requests

from tools.base import Tool

PARAMETERS = {
    "type": "object",
    "properties": {
        "query": {"type": "string", "description": "Search query."},
        "limit": {"type": "integer", "description": "Number of results, 1 to 10. Default 5."},
    },
    "required": ["query"],
}

ENDPOINT = "https://api.tavily.com/search"


def web_search(arguments, api_key, timeout=30):
    if not api_key:
        raise ValueError("SEARCH_API_KEY is not configured, so web search is unavailable")
    query = (arguments.get("query") or "").strip()
    if not query:
        raise ValueError("query is required")
    limit = min(10, max(1, int(arguments.get("limit") or 5)))
    response = requests.post(
        ENDPOINT,
        json={"api_key": api_key, "query": query, "max_results": limit, "search_depth": "basic"},
        timeout=timeout,
    )
    response.raise_for_status()
    results = response.json().get("results", [])
    lines = []
    for index, item in enumerate(results[:limit], start=1):
        lines.append(f"{index}. {item.get('title', '').strip()}")
        lines.append(f"   {item.get('url', '').strip()}")
        snippet = (item.get("content") or "").strip().replace("\n", " ")
        if snippet:
            lines.append(f"   {snippet[:300]}")
    return "\n".join(lines) if lines else "no results"


def build(api_key, timeout=30):
    return Tool(
        name="web_search",
        description="Search the public web and return titles, links and snippets.",
        parameters=PARAMETERS,
        handler=lambda arguments: web_search(arguments, api_key, timeout=timeout),
    )
