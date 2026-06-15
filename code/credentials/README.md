# credentials/

YouTube OAuth files live here. **None of the real secret files are committed** (see `code/.gitignore`).

| File | Source | Committed? |
|---|---|---|
| `youtube_oauth_client.json` | Google Cloud Console → APIs & Services → Credentials → OAuth client (**Desktop**) | ❌ never |
| `youtube_oauth_token.json` | auto-created by `auth_youtube.py` after the first OAuth flow (contains the refresh token) | ❌ never |
| `auth_youtube.py` | one-time OAuth bootstrap script | ✅ yes |

## Setup

1. In Google Cloud Console, enable **YouTube Data API v3**, create an **OAuth client (Desktop)**, download the JSON, and save it here as `youtube_oauth_client.json`.
2. Run the one-time auth flow:
   ```bash
   python auth_youtube.py
   ```
   A browser opens; after you approve, `youtube_oauth_token.json` is written here.
3. From then on, the MCP server's `upload_to_youtube` tool **auto-refreshes** the token and re-saves it as needed.

> 🔴 Never commit `youtube_oauth_client.json` or `youtube_oauth_token.json`.
