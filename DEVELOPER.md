# DEVELOPER — how this project is built

This file is for whoever maintains the code. Every file exists for a reason; here is what each one does and how to change it without breaking the rest.

## The idea in two sentences

The bot receives a Telegram message, sends the model the message plus the list of tools it may use, and the model either answers directly or asks for a tool. The tool runs, its result goes back into the conversation, and the loop repeats until the model writes a final answer. That loop is what lets the bot answer with real data instead of guessing.

## Files one by one

**`run.py`**
Entry point. Reads settings, opens the database, builds the tools, the model client and the router, then runs the polling loop: ask Telegram for new updates, hand each one to the router. `--check` prints a configuration report, `--demo` runs a single offline turn with the scripted model, `--once` does one polling pass.

**`config/settings.py`**
All configuration is read here. `load_dotenv` parses a `.env` file without an extra dependency, and `env_int`, `env_bool`, `env_list` convert values to their types. `Settings` is a frozen dataclass holding everything the app needs, and `missing_requirements()` names exactly what is absent.

**`storage/db.py`**
SQLite connection plus schema. Four tables: `messages` (the conversation per user), `facts` (stable details such as name and city), `usage` (per-user consumption and plan) and `events` (a general log you can write to). All access goes through `execute`, `fetchall` and `fetchone`.

**`agent/models.py`**
The shapes that move through the app: `Message` (one turn, optionally carrying tool calls), `ToolCall`, `ToolResult`, `LLMResponse` (the model's reply) and `AgentTurn` (the whole result: reply, tools used, steps, stop reason).

**`agent/prompts.py`**
Builds the system prompt: behaviour rules, the current time, and the facts stored about the user. Change the bot's personality or add a rule here.

**`agent/memory.py`**
Reads and writes memory. `append` stores a message, `history` returns the last N messages in order, `remember` and `forget` manage facts, `clear` wipes one user. Everything is keyed by `user_id`, so users never see each other's data.

**`agent/core.py`**
The heart: `AgentLoop`. It assembles the messages (system, history, the new user message), calls the model, executes any tool calls through the registry, appends the results, and repeats. `max_steps` caps the loop, and when the budget runs out it returns a fallback reply instead of leaving the user with silence.

**`agent/errors.py`**
`AgentError`, `ToolError`, `LLMError`, `QuotaExceeded`. Having named errors makes it easy to catch one kind without catching everything.

**`llm/base.py`**
One contract: every model client implements `complete(messages, tools)`.

**`llm/gemini.py`**
That contract for Gemini. Converts our messages into Google's shape (`systemInstruction`, `contents`, `functionDeclarations`), sends the request, and reads the answer: text, `functionCall`, or both. HTTP errors and empty candidates become `LLMError`.

**`llm/scripted.py`**
A fake model that needs no network and no key. It takes a list of prepared responses and returns them in order, so the demo and the test suite can exercise the whole loop for free. Swap in a new provider by writing a class with `complete`.

**`llm/factory.py`**
Picks the client from `LLM_PROVIDER`. To add a provider, write the class and add one line here.

**`tools/base.py`**
The shape of a tool: name, description, JSON schema for the arguments, and the handler.

**`tools/registry.py`**
One place holding every tool. It exports the schemas to the model and executes whatever the model asks for. Exceptions inside a tool become a failed tool result instead of crashing the bot, and long output is trimmed to 6000 characters.

**`tools/clock.py`** Current date and time, with an optional IANA timezone.
**`tools/fetch_page.py`** Downloads a page and turns the HTML into readable text, dropping script and style blocks.
**`tools/web_search.py`** Web search through Tavily, with a clear error when no key is configured.
**`tools/files.py`** Reads and writes files inside `WORKSPACE_DIR` only; any path that escapes the directory is rejected.
**`tools/browser.py`** A real Playwright browser for pages that need JavaScript. Off by default until `BROWSER_ENABLED=true`.
**`tools/defaults.py`** Assembles every tool into one registry according to the settings.

**`limits/quota.py`**
Daily limits. Each user has a row in `usage`: plan, seconds consumed, the day the window started. When the day changes the counter resets. `set_plan` upgrades a user and stores an expiry; an expired plan falls back to `free` automatically.

**`channel/client.py`**
Talks to the Telegram Bot API: `getUpdates`, `sendMessage`, `getMe`. It splits long replies, and any response with `ok: false` becomes a `TelegramError` carrying the site's own message.

**`channel/router.py`**
Handles one update: checks the allowlist, handles commands (`/start`, `/usage`, `/plan`, `/facts`, `/remember`, `/forget`), checks the daily limit, then calls the agent and sends the reply. Agent failures reach the user as a readable message, never a traceback.

**`channel/formatting.py`**
Splits long text on line boundaries, and escapes text when you want Markdown.

**`scripts/mock_telegram.py`**
A local fake Telegram server. It answers `getUpdates`, `sendMessage` and `getMe` and records everything sent, which lets the whole pipeline run without a real token.

**`scripts/demo.py`** Prints one complete turn (message, tool, answer) in a readable form.
**`scripts/e2e_telegram_demo.py`** Runs the real bot against the fake server and prints the messages it sent.

**`tests/`**
The pytest suite. Each file covers one layer: settings, memory, quotas, tools, the loop, Gemini mapping, the Telegram client, the router, and one end-to-end pass through a fake Telegram server.

## Adding a tool

1. Create a file in `tools/` with a `build()` that returns a `Tool` (name, description, schema, handler).
2. Register it in `tools/defaults.py`.
3. Add a test for it under `tests/`.

The schema reaches the model automatically; no prompt edit is needed.

## Changing limits or plans

Plans live in `limits/quota.py` inside `DEFAULT_PLANS`, and the free allowance comes from `FREE_DAILY_MINUTES` in `.env`. To give a plan a different daily allowance, edit its `daily_minutes`.

## Deliberately missing

- **Billing**: no payment provider. The seam is `set_plan` when you connect Stripe or similar.
- **Webhooks**: the bot uses long polling. For a webhook, add a small route that forwards the update to `router.handle_update`.
- **Admin panel**: commands only. Read `usage` and `events` if you build one.

## Running it safely

- Run `python run.py --check` before deploying.
- Keep `ADMIN_USER_IDS` to your own id at first.
- Back up `data/agent.db`; memory and usage both live there.
