# ai-telegram-agent

A production-shaped Telegram assistant that runs a real tool loop: it reads a message, decides whether it needs a tool, calls it, reads the result, and only then answers. Per-user memory, per-user daily limits, and a clean provider boundary so the language model can be swapped without touching the rest of the code.

![architecture](assets/architecture.svg)

```
python 3.10+   ·   MIT   ·   53 tests
```

## Why this exists

Most Telegram "AI bots" are one HTTP call to a model and a `print`. That breaks the moment the user asks for something the model cannot know (today's date, a page's content, a file in the workspace). This project keeps the loop honest:

- the model sees **tool schemas**, not hardcoded if-statements;
- every tool call and its output is appended to the conversation, so the model reasons over real results;
- the loop is bounded (`MAX_TOOL_STEPS`), so a confused model cannot spin forever;
- every failure (unknown tool, tool crash, provider error) is a normal message back to the model or a clean error to the user, never a stack trace in chat.

## Features

- **Real agent loop** with bounded steps, tool call tracing and a deterministic fallback reply.
- **Six tools** out of the box: clock, HTTP page reader, web search, workspace read, workspace write, and a Playwright browser for JavaScript-heavy pages.
- **Two model providers behind one interface**: Gemini (REST, native function calling) and a scripted client used by tests and the offline demo.
- **Per-user isolation**: separate conversation history and facts per Telegram user id, stored in SQLite.
- **Daily usage limits** with plans, a rolling midnight window and an expiry date per plan.
- **Admin allowlist** (`ADMIN_USER_IDS`): when set, only those user ids can talk to the bot.
- **Commands**: `/start`, `/usage`, `/plan`, `/facts`, `/remember`, `/forget`.
- **Long message handling**: replies are split on line boundaries to respect the Telegram limit.
- **Config in one file**: everything adjustable lives in `.env`, nothing is hardcoded.
- **No secrets in the repo**: `.env.example` only, `.env` is gitignored.
- **Docker ready** with a single service and a data volume.

## Architecture

| Layer | Files | Responsibility |
| --- | --- | --- |
| Channel | `channel/client.py`, `channel/router.py` | Telegram transport, auth check, commands, quota gate, reply delivery |
| Loop | `agent/core.py` | Builds messages, calls the model, executes tools, records the turn |
| Tools | `tools/` | Tool definitions, JSON schemas, registry, execution and error wrapping |
| Model | `llm/gemini.py`, `llm/scripted.py` | One `complete(messages, tools)` contract, two implementations |
| Memory | `agent/memory.py`, `storage/db.py` | SQLite tables for messages, facts, usage, events |
| Limits | `limits/quota.py` | Daily windows, plans, consumption, resets |

A turn looks like this:

1. `getUpdates` returns a message.
2. `Router` checks the allowlist, handles `/commands`, checks the quota.
3. `AgentLoop` builds `[system, history..., user]` and calls the model with the tool schemas.
4. If the model returns `functionCall`, the registry executes it and the result goes back as a tool message. Repeat, at most `MAX_TOOL_STEPS` times.
5. The final text is stored in memory, charged against the quota, and sent back.

## Quick start

```bash
git clone https://github.com/MohamedAbuAlSaud/ai-telegram-agent.git
cd ai-telegram-agent
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Fill `.env`:

```dotenv
TELEGRAM_BOT_TOKEN=...        # from @BotFather
ADMIN_USER_IDS=...            # your numeric Telegram id
GEMINI_API_KEY=...            # from Google AI Studio
```

Validate the configuration, then run:

```bash
python run.py --check
python run.py
```

`--check` prints a JSON report and exits non-zero when something required is missing. `python run.py --once` does a single polling pass, which is handy for a smoke test.

The browser tool is optional. To use it:

```bash
pip install playwright
playwright install chromium
# then set BROWSER_ENABLED=true
```

## Configuration

| Variable | Default | Meaning |
| --- | --- | --- |
| `TELEGRAM_BOT_TOKEN` | none | Bot token from BotFather. Required. |
| `TELEGRAM_API_BASE` | `https://api.telegram.org` | Point it at a mock server for tests. |
| `ADMIN_USER_IDS` | empty | Comma separated allowlist. Empty means everyone. |
| `LLM_PROVIDER` | `gemini` | `gemini` or `scripted`. |
| `GEMINI_API_KEY` | none | Required when the provider is `gemini`. |
| `GEMINI_MODEL` | `gemini-2.0-flash` | Any model that supports function calling. |
| `DATABASE_PATH` | `data/agent.db` | SQLite file for memory and usage. |
| `WORKSPACE_DIR` | `data/files` | Sandbox root for `read_file` / `write_file`. |
| `FREE_DAILY_MINUTES` | `30` | Daily allowance for the free plan. |
| `MAX_TOOL_STEPS` | `6` | Hard cap on loop iterations per message. |
| `HISTORY_LIMIT` | `12` | How many stored messages are replayed to the model. |
| `MAX_REPLY_CHARS` | `3900` | Chunk size when splitting long replies. |
| `REQUEST_TIMEOUT` | `45` | Timeout for model and tool HTTP calls. |
| `POLL_TIMEOUT` | `25` | Long polling timeout in seconds. |
| `BROWSER_ENABLED` | `false` | Enables the Playwright tool. |
| `SEARCH_API_KEY` | empty | Tavily key for `web_search`. |
| `LOG_LEVEL` | `INFO` | Logging level. |

## Usage

Commands:

| Command | What it does |
| --- | --- |
| `/start` | Short help |
| `/usage` | Plan, minutes used today, reset time |
| `/plan` | Available plans and daily minutes |
| `/facts` | Everything the bot remembers about you |
| `/remember key=value` | Store a fact |
| `/forget key` | Delete a fact |

A normal turn with a tool call, printed by `python run.py --demo`:

![offline demo](assets/screenshot-demo.png)

The full pipeline against a mock Telegram API (real client, real router, real loop, real tools, fake Telegram):

![end to end](assets/screenshot-e2e.png)

## Tools

| Tool | Needs | Description |
| --- | --- | --- |
| `current_time` | nothing | Current date and time, optional IANA timezone |
| `fetch_page` | network | Downloads a page and returns readable text |
| `web_search` | `SEARCH_API_KEY` | Titles, links and snippets from Tavily |
| `read_file` | nothing | Reads a UTF-8 file inside the workspace |
| `write_file` | nothing | Writes a file inside the workspace |
| `browse_page` | `BROWSER_ENABLED` + Playwright | Real headless browser for JS-heavy pages |

Path traversal is blocked: the workspace resolver rejects any path that escapes `WORKSPACE_DIR`.

## Plans and limits

| Plan | Daily minutes |
| --- | --- |
| `free` | `FREE_DAILY_MINUTES` (30 by default) |
| `weekly` | 60 |
| `monthly` | 120 |
| `quarterly` | 180 |
| `biannual` | 240 |

The window rolls at midnight UTC. `QuotaService.set_plan(user_id, plan, days=30)` upgrades a user and stores an expiry; an expired plan silently falls back to `free`. Billing is intentionally not implemented, the plan table is the seam where a payment provider plugs in.

## Tests

```bash
pip install -r requirements-dev.txt
python -m pytest tests -q
```

![test run](assets/screenshot-tests.png)

53 tests cover the loop, memory isolation, quota windows and expiry, every tool, the Gemini payload and response mapping, the Telegram client against a mock API, the router's command and quota paths, and one end-to-end pass through a fake Telegram server.

## Docker

```bash
cp .env.example .env
docker compose up -d --build
docker compose logs -f
```

## Project layout

```
run.py                 entry point, wiring, polling loop
config/settings.py     .env loading and typed settings
agent/core.py          the tool loop
agent/memory.py        per-user history and facts
agent/prompts.py       system prompt builder
agent/models.py        Message, ToolCall, ToolResult, AgentTurn
channel/client.py      Telegram Bot API client
channel/router.py      update handling, commands, quota gate
channel/formatting.py  message splitting
llm/gemini.py          Gemini REST client with function calling
llm/scripted.py        deterministic client for tests and demo
tools/                 tool definitions and the registry
limits/quota.py        daily limits and plans
storage/db.py          SQLite schema and helpers
scripts/               offline demo and mock Telegram server
tests/                 pytest suite
```

## Adding a tool

```python
from tools.base import Tool

def build():
    return Tool(
        name="word_count",
        description="Count words in a text",
        parameters={"type": "object", "properties": {"text": {"type": "string"}}, "required": ["text"]},
        handler=lambda arguments: str(len(arguments["text"].split())),
    )
```

Register it in `tools/defaults.py`. The schema is sent to the model automatically, and the registry wraps exceptions into tool results.

## Security notes

- No credentials in the repository. Only `.env.example` ships.
- The admin allowlist should be set before exposing the bot to anyone.
- The workspace sandbox blocks `../` escapes, but the file tools are not a full jail: run the container as a non-root user if you host it publicly.
- `fetch_page` and `browse_page` reach the public internet by design. If you need an egress allowlist, put it in front of the container.

## License

MIT. See [LICENSE](LICENSE).

## Author

Mohamed Abu Al-Saud Izzat
Telegram: @A_Y_TR

## Copyright

© 2026 Mohamed Abu Al-Saud Izzat. All rights reserved.
