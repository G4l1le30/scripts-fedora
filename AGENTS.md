# ~/scripts — Repo guide

Personal utility scripts collection. Flat structure, no build system.

## Python env

- Python 3.11.14 via pyenv at `/Users/mac/.pyenv/versions/3.11.14/bin/python`
- venv at `./venv/` (gitignored). Activate: `source venv/bin/activate`
- `requirements.txt` is incomplete — many scripts use unlisted deps (`ollama`, `ddgs`, `youtube-transcript-api`, `whisper`, `moviepy`, `playwright-stealth`, `pytesseract`, `PyPDF2`, `PyQt5`, `pynput`, `keyring`, `fastapi`, `sqlmodel`, `httpx`, `jinja2`, `bs4`, `markdownify`, `requests`, etc.)
- `.env` gitignored; holds `RAPIDAPI_KEY`, `RAPIDAPI_HOST`, `DEFAULT_USERNAME`, `DEFAULT_PASSWORD`, `OPENAI_API_KEY`

## Key scripts / projects

| file/dir | what it is |
|---|---|
| `loginS` | University attendance auto-login via Playwright+Stealth. Scheduled via crontab through `run_login.sh`. Tracks completed attendance in `successful_presences.log` |
| `ollama_agent.py` | Local Ollama-powered CLI agent with tool use, model routing (`gemma:2b`→router, `qwen2.5-coder:7b`→code, `llama3.1:8b`→general), persistent `memory.json`, and DuckDuckGo search |
| `brone_manager/` | FastAPI + SQLModel + Jinja2 assignment manager. `docker compose up` runs on port 8000. Data persisted in `data/` |
| `loginS` | (same as above) — run via `./run_login.sh --lecture "Name"` |
| `toggle` | Blocks/unblocks chatgpt.com + gemini.google.com via `/etc/hosts`. Requires `sudo` |
| `nsea` | CLI to generate Safe Exam Browser ConfigKeyHash from SEB `.seb` config XML |
| `ytr` | CLI to fetch YouTube transcripts (auto-fallback en→id→translate) |
| `thm_scraper` + `thm_to_obsidian` | Scrape TryHackMe rooms to HTML, then convert to Obsidian Markdown |
| `macos-autoclean.sh` / `fedora-autoclean.sh` | System cleanup scripts (brew, cache, logs, docker, npm, go) |
| `perplexity_chat.py` | CLI to chat with Perplexity using existing Firefox session (new chat, continue thread, interactive mode) |
| `gemini_chat.py` | CLI to chat with Google Gemini using existing Firefox session (new chat, continue thread, interactive mode, file upload) |

## Running things

- `./loginS --headless --lecture "Name"` — headless attendance
- `python3 ollama_agent.py` — start the local AI agent loop
- `python3 gemini_chat.py -i` — start interactive Gemini CLI chat
- `docker compose up` (in `brone_manager/`) — start assignment manager
- `sudo toggle [block|unblock]` — block/unblock AI sites

## Crontab

Active cron schedule lives in `crontab_new.txt` and is processed through `run_login.sh` to fire attendance scripts during lecture windows.

## Testing

No tests exist in this repo. No linting, formatting, or typechecking configured.
