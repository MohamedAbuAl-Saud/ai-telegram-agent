DEFAULT_LIMIT = 3900


def split_text(text, limit=DEFAULT_LIMIT):
    text = (text or "").strip()
    if not text:
        return []
    if len(text) <= limit:
        return [text]
    chunks = []
    current = []
    size = 0
    for line in text.splitlines(keepends=True):
        if size + len(line) > limit and current:
            chunks.append("".join(current).rstrip())
            current = []
            size = 0
        while len(line) > limit:
            chunks.append(line[:limit])
            line = line[limit:]
        current.append(line)
        size += len(line)
    if current:
        chunks.append("".join(current).rstrip())
    return [chunk for chunk in chunks if chunk]


def escape_markdown_v2(text):
    special = "_*[]()~`>#+-=|{}.!"
    return "".join(f"\\{char}" if char in special else char for char in text)
