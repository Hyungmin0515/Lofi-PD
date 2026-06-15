# code/

Working source, install scripts, and configuration for **Lofi-PD**.

```
code/
├── lofi-studio-mcp/                # custom private MCP server (FastMCP / Python)
│   ├── server.py                   # 3 tools: create_lofi_music_video / check_video_status / upload_to_youtube
│   ├── requirements.txt
│   ├── preload_models.py           # (optional) pre-download local-fallback models
│   └── output/                     # generated media (gitignored)
├── credentials/                    # YouTube OAuth (real json files gitignored)
│   ├── auth_youtube.py             # one-time OAuth bootstrap
│   └── README.md
├── .env.example                    # environment template (copy to .env)
├── openclaw.config.example.json    # OpenClaw config (agents / tools / mcp / cron) — secrets redacted
└── .gitignore
```

## Quick start

1. **Install the MCP server deps**
   ```bash
   cd lofi-studio-mcp
   python -m venv venv
   venv\Scripts\activate            # Windows  (use: source venv/bin/activate on macOS/Linux)
   pip install -r requirements.txt
   ```
2. **Secrets** — copy `.env.example` → `.env`, then fill in `REPLICATE_API_TOKEN` (and `FFMPEG_PATH` if needed).
3. **YouTube OAuth** — see `credentials/README.md` (place the client json, run `auth_youtube.py`).
4. **OpenClaw config** — merge `openclaw.config.example.json` into your real `~/.openclaw/openclaw.json`
   (fill in the gateway token, two Telegram bot tokens, and the absolute paths to `venv/Scripts/python.exe` + `server.py`).
5. **Daily cron** — register the `lofi-daily-auto` job (see the repo-root `README.md` → *How To Run*).

> 🔴 Real secrets live ONLY in `.env`, `credentials/*.json`, and `~/.openclaw/openclaw.json` — all gitignored / never in this repo.
