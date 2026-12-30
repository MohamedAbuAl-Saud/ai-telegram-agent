import re

import requests

from tools.base import Tool

PARAMETERS = {
    "type": "object",
    "properties": {
        "url": {"type": "string", "description": "Absolute http or https URL to read."},
        "max_chars": {"type": "integer", "description": "Maximum characters to return. Default 4000."},
    },
    "required": ["url"],
}

SCRIPT_BLOCK = re.compile(r"<(script|style|noscript)[^>]*>.*?</\1>", re.IGNORECASE | re.DOTALL)
TAG = re.compile(r"<[^>]+>")
SPACES = re.compile(r"[ \t\r\f\v]+")
BLANK_LINES = re.compile(r"\n{3,}")


def html_to_text(html):
    cleaned = SCRIPT_BLOCK.sub(" ", html)
    cleaned = TAG.sub(" ", cleaned)
    cleaned = SPACES.sub(" ", cleaned)
    cleaned = cleaned.replace("&nbsp;", " ").replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">")
    cleaned = BLANK_LINES.sub("\n\n", cleaned)
    return "\n".join(line.strip() for line in cleaned.splitlines() if line.strip())


def fetch_page(arguments, timeout=30):
    url = (arguments.get("url") or "").strip()
    if not url.startswith(("http://", "https://")):
        raise ValueError("url must start with http:// or https://")
    max_chars = int(arguments.get("max_chars") or 4000)
    response = requests.get(url, timeout=timeout, headers={"User-Agent": "ai-telegram-agent/1.0"})
    content_type = response.headers.get("content-type", "")
    if "html" in content_type:
        text = html_to_text(response.text)
    else:
        text = response.text
    header = f"{response.status_code} {url} ({content_type.split(';')[0] or 'unknown'})"
    return f"{header}\n\n{text[:max_chars]}"


def build(timeout=30):
    return Tool(
        name="fetch_page",
        description="Download a web page and return its readable text.",
        parameters=PARAMETERS,
        handler=lambda arguments: fetch_page(arguments, timeout=timeout),
    )
