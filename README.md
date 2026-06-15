# Lofi-PD: An Autonomous ACP Agents for Daily Lofi Music-Video Creation & Upload

**This project was developed as the Final Project for the ‘Generative AI and Blockchain (2026)’ course at GIST, under the supervision of Professor Heung-No Lee.**


### 👤 Team & Author

* **Team:** Lofi-PD (solo — 1 person)
* **Member:** Hyungmin Park — Information and Computing / Department of AI Convergence, Gwangju Institute of Science and Technology (GIST)
* **Primary project type:** Personal AI Butler (autonomous multi-agent system)

---

### 📖 Project Overview

**Lofi-PD** is a self-operating *Personal AI Butler* built on the **OpenClaw** multi-agent framework. Two AI agents collaborate through an **Agent Client Protocol (ACP)** workflow to run a Lofi-music YouTube channel **completely hands-free**: every day at **01:00 KST**, with no human prompt, the system picks a theme, generates a Lofi music video (AI image + AI music + `ffmpeg` render), uploads it to YouTube as a **public** video, and reports the result back on Telegram.

The system features:

* **Fully autonomous daily operation** via OpenClaw `cron` — zero user intervention
* **A2A role split** — `Lofi (main)` = **Creator + Uploader + Orchestrator** (holds the MCP tools); `youtubi (sub)` = **Curator / Reviewer**
* A **custom (private) MCP server** `lofi-studio-mcp` that encapsulates image → music → render → upload as callable tools
* **Async job pattern + robustness** (network retry, freshness guard) for reliable unattended runs

---



### 🎥 Demo Video

[![Demo Video](https://img.youtube.com/vi/7RQ0YQFiNAk/0.jpg)](https://youtu.be/7RQ0YQFiNAk)



---


### Project Diagram

![Lofi-PD Workflow](./assets/workflow_diagram.png)








---

### 🎯 Objectives

* Operate a **real YouTube Lofi channel fully unattended** — no prompt, no human in the loop
* Demonstrate an **A2A multi-agent division of labor** (a creator agent + a curator agent)
* Build a **custom MCP server** that gives an LLM agent real "hands" (generate media, render video, upload)
* Achieve **reliable daily automation** through OpenClaw `cron` with status reporting

---

### 📌 Scope

This project is a **minimum viable product (MVP)** focused on a single end-to-end pipeline (theme → image → music → 5-minute video → public upload → report) that runs **daily and unattended**. It currently demonstrates:

* **ACP delegation** between a main agent and a sub-agent via OpenClaw `sessions_spawn` / `sessions_yield`
* A **custom private MCP server** exposing three tools (`create_lofi_music_video` / `check_video_status` / `upload_to_youtube`)
* An **async generation + polling** scheme that beats the agent gateway's tool-call timeout
* **Full daily automation** via `cron`, delivering a report to Telegram

---

### ❓ Problem Statement & Target User

Running a content channel (such as a Lofi YouTube channel) is **repetitive daily labor**: choose a theme → generate visuals → generate audio → render a heavy video → upload → report. More specifically:

* An LLM agent can *reason*, but it **cannot natively take real actions** (generate media, render, upload) without external tools.
* Media generation is **long-running (1–2+ min)** and exceeds the agent gateway's MCP tool-call timeout (~60 s), causing `Connection closed` failures.
* A naive single agent can **silently re-upload stale content** when a step fails, making failures look like successes.

Lofi-PD solves the above by:

* A **custom MCP server** that gives the agent real tools (image / music / render / upload)
* An **async job pattern** — return a `job_id` immediately and poll for completion — to avoid gateway timeouts
* **Robustness** — automatic retries (timeout / 429 / NSFW) and a **freshness guard** that refuses to upload a video older than 30 minutes
* **Hands-free daily automation** via `cron`

**Target users.** (1) The **channel operator** — a solo creator who wants to run a Lofi channel without the daily manual work of theming, generating, rendering, and uploading; (2) the **listeners/viewers** (students, remote workers) who want fresh, copyright-safe ambient Lofi to study or relax to.

---

### 🆚 Differentiation vs Big-Tech Assistants / Platforms

Lofi-PD is a **self-hosted, autonomous operator**, not a chat tool that a person prompts each time:

* **No human in the loop.** Big-tech assistants (ChatGPT, Gemini, Copilot) are request–response: a person must prompt them every time. Lofi-PD runs itself on a daily `cron` schedule and *creates and publishes* the result with zero prompts.
* **Owns the full action, not just text.** General assistants return text or snippets; Lofi-PD actually generates the media, renders the video, and uploads it to YouTube through a purpose-built tool layer (a custom MCP server).
* **Local-first & private.** It runs on a personal PC with local LLMs (Ollama) and keeps every credential on the machine; only the GPU-heavy media generation is offloaded to an API. Big-tech platforms centralize the workflow and the data on their servers.
* **Customizable multi-agent design.** The creator/curator split, the tools, and the schedule are fully under the user's control (editable `AGENTS.md`, custom MCP, `cron`) — not a fixed, closed product.

---

### ✅ Claims & Achievements

* **ACP multi-agent pipeline** — `Lofi (main)` autonomously creates and uploads, while `youtubi (sub)` curates the metadata; the two collaborate through OpenClaw's A2A / ACP mechanisms.
* **Custom private MCP server** — `lofi-studio-mcp` exposes `create_lofi_music_video`, `check_video_status`, and `upload_to_youtube`, encapsulating SDXL + MusicGen + `ffmpeg` + the YouTube Data API behind three clean tools.
* **Async job pattern** — solves the ~60 s gateway MCP timeout so that minute-long renders complete reliably (immediate `job_id` return + background thread + status polling).
* **Unattended reliability** — automatic retries and a **30-minute freshness guard** prevent stale re-uploads and absorb transient external-API errors.
* **End-to-end autonomy** — every day at 01:00 KST the entire pipeline runs and reports **without any human input**.

---

### 🧠 AI Methods Used

* **Multi-agent orchestration (LLMs):** Ollama `gemma4:31b-cloud` drives the main creator/orchestrator agent; `gemma4:latest` runs the curator sub-agent. They coordinate through OpenClaw A2A / ACP (`sessions_spawn` / `sessions_yield`).
* **Image generation:** Replicate **Stable Diffusion XL (SDXL)** produces a `1344×768` (16:9) Lofi background image.
* **Music generation:** Replicate **MusicGen** (`stereo-large`) generates a 30-second Lofi chillhop track.
* **Tool use via MCP:** a custom **FastMCP** server exposes the generation/upload pipeline as three callable tools; the agent selects a category, writes a prompt, and drives `create → poll → upload`.

---

### 🧪 Experimental Results

**1. Experimental Environment**

| Item | Details |
|---|---|
| **HW** | NVIDIA RTX 4060 (8 GB VRAM, NVENC) |
| **OS** | Windows 11 |
| **Agent Runtime** | OpenClaw 2026.6.1 (gateway kept resident) |
| **Python** | `venv` (CUDA 12.4 torch for the local fallback path) |
| **LLMs** | Ollama `gemma4:31b-cloud` (main) / `gemma4:latest` (sub) |
| **Image / Music** | Replicate `stability-ai/sdxl` / `meta/musicgen` |
| **Render** | `ffmpeg` (libx264 / aac) — 5 min, 1280×720 (16:9) |
| **Upload** | YouTube Data API v3 (OAuth) |
| **Automation** | OpenClaw `cron` — `0 1 * * *` @ Asia/Seoul |
| **User Channel** | Telegram (group chat) |

**2. Scenario & Result**

* At **01:00 KST** the `cron` job (`lofi-daily-auto`) wakes the main agent in an isolated session with an `AUTO_LOFI_DAILY` trigger.
* The main agent **picks a category**, writes an English image/mood prompt, calls `create_lofi_music_video` (async), **polls** `check_video_status` until the `.mp4` is ready, then calls `upload_to_youtube` (public).
* It finally **reports the real YouTube URL** to the Telegram group — all with **zero human prompt**.
* Failure cases are handled gracefully: transient Replicate errors are retried, and the freshness guard blocks any stale re-upload (a failed run reports an error instead of uploading an old video).






---

### 📅 7-Day Usage Log Summary

The system ran fully unattended every day at 01:00 KST. Each row is a scheduled run that completed and delivered its report to Telegram on its own; timestamps, status, and duration come from the OpenClaw `cron` run log, and the category and URL are the agent's own report. Full evidence (logs + Telegram/YouTube screenshots) is in [`usage.log/USAGE_LOG.md`](./usage.log/USAGE_LOG.md).

| Day | Date (KST) | Trigger | Category | Status | Duration | YouTube video |
|:--:|---|:--:|---|:--:|--:|---|
| 1 | 2026-06-08 | 01:00 | cozy-study | OK · delivered | 199 s | https://www.youtube.com/watch?v=Rye2Myer5P8 |
| 2 | 2026-06-09 | 01:00 | rainy-night | OK · delivered | 240 s | https://www.youtube.com/watch?v=JEQ-AgPx0Oc |
| 3 | 2026-06-10 | 01:00 | cozy-study | OK · delivered | 259 s | https://www.youtube.com/watch?v=3nMcJkn1uY0 |
| 4 | 2026-06-11 | 01:00 | cozy-study | OK · delivered | 300 s | https://www.youtube.com/watch?v=IwHurj-dI7c |
| 5 | 2026-06-12 | 01:00 | rainy-night | OK · delivered | 387 s | https://www.youtube.com/watch?v=2WQ9fBiDZ60 |
| 6 | 2026-06-13 | 01:00 | rainy-night | OK · delivered | 271 s | https://www.youtube.com/watch?v=5cq_gtJnpUE |
| 7 | 2026-06-14 | 01:00 | cozy-study | OK · delivered | 150 s | https://www.youtube.com/watch?v=hUqicDdtn2Q |
| 8* | 2026-06-15 | 01:00 | cozy-study | OK · delivered | 219 s | https://www.youtube.com/watch?v=r3Wk1XTTDys |

\* Day 8 (2026-06-15) is the run on the day this log was compiled; the required 7-day window is Days 1–7 (2026-06-08 – 06-14).

**Summary:** 7 consecutive days (and counting) of fully unattended daily operation. Every scheduled run finished with status `ok` and delivered its report to Telegram. End-to-end run time averaged about **4 minutes** (≈150–387 s), confirming that a new video was generated on each run rather than an old file being re-used.

---

### 💰 Cost Estimate & Local/Cloud Stack

**Stack split (local-first, selective cloud):**

* **Local (free, on-device):** the OpenClaw runtime and gateway, both Ollama LLMs (`gemma4:31b-cloud`, `gemma4:latest`), `ffmpeg` rendering, OAuth-token storage, and the `cron` scheduler — all on a personal PC (RTX 4060, 8 GB VRAM).
* **Cloud (paid per use):** only the GPU-heavy generative inference — image (SDXL) and music (MusicGen) — is offloaded to **Replicate**. Upload uses the **YouTube Data API** (free quota).

**Cost estimate:**

* Per run, the only marginal cost is Replicate inference (one SDXL image + one 30-second MusicGen track): **≈ \$0.03–0.06 per video**.
* Rendering and the LLMs run locally and YouTube upload is free, so daily operation costs roughly **\$1–2 per month** (plus already-owned PC electricity).
* **Human labor cost: \$0** — the pipeline is fully unattended.

This keeps the recurring cost minimal while still offloading the generation an 8 GB GPU cannot do quickly on its own.

---

### 🔒 Privacy & Security

* **Credentials stay local.** All secrets (Telegram bot tokens, Replicate token, YouTube OAuth client/token, gateway token) live only on the local machine in `code/.env`, `code/credentials/`, and `~/.openclaw/openclaw.json` — **none are committed**. The repository ships only redacted examples (`.env.example`, `openclaw.config.example.json`).
* **Least privilege.** The curator sub-agent is denied media/messaging tools, and the YouTube OAuth scope is limited to upload only.
* **Local-first processing.** Reasoning and rendering happen on-device; only prompt-derived generation requests (no personal data) are sent to external APIs.
* **No central data logging.** No third-party backend stores prompts or outputs; logs and generated media stay on the local machine, aside from the public videos the user chooses to publish.
* **Protected by `.gitignore`** — `.env`, credentials, `openclaw.json`, virtualenvs, and generated media are excluded from the repository.

---

### 📄 Paper, Report & Slides

* **Paper (IEEE format):** [`paper/Lofi-PD_paper.tex`](./paper/Lofi-PD_paper.tex) — see the [`paper/`](./paper/) folder
* **Presentation slides:** [`slides/`](./slides/)
* **7-day usage log:** [`usage.log/USAGE_LOG.md`](./usage.log/USAGE_LOG.md)
* **Demo video:** https://youtu.be/7RQ0YQFiNAk (≤ 5 minutes)

---

### 🚀 How To Run

1. **Clone the repository:**
   ```bash
   git clone https://github.com/<your-id>/Lofi-PD.git
   cd Lofi-PD
   ```

2. **Install the agent runtime (OpenClaw) and Ollama, then pull the models:**
   ```bash
   ollama pull gemma4:31b-cloud
   ollama pull gemma4:latest
   ```

3. **Set up the custom MCP server (`code/lofi-studio-mcp`):**
   ```bash
   cd code/lofi-studio-mcp
   python -m venv venv
   venv\Scripts\activate          # Windows
   pip install -r requirements.txt
   ```

4. **Configure secrets (`code/.env`, see `code/.env.example`):**
   - `REPLICATE_API_TOKEN`
   - YouTube OAuth client + token under `code/credentials/`
   - `FFMPEG_PATH`

5. **Register the MCP server and the two agents in `openclaw.json`:**
   - `main` = **Lofi** (`gemma4:31b-cloud`), `youtube-pd` = **youtubi** (`gemma4:latest`)
   - Two Telegram bot accounts, the `lofi-studio-mcp` server, and `tools.agentToAgent` enabled.

6. **Register the daily cron job:**
   ```bash
   openclaw cron add --name lofi-daily-auto --schedule "0 1 * * *" \
     --tz Asia/Seoul --agent main --session isolated --wake now
   openclaw cron edit <job-id> \
     --message "AUTO_LOFI_DAILY ... (5-step instruction)" \
     --announce --channel telegram --to <group-chat-id>
   ```

7. **Run:** keep the gateway resident — the job runs automatically every day at 01:00 KST.
   To test on demand:
   ```bash
   openclaw cron run <job-id> --wait
   ```

---

### 📚 File Structure

```bash
Lofi-PD
├── code/
│   ├── lofi-studio-mcp/                # custom private MCP server (FastMCP / Python)
│   │   ├── server.py                   # 3 tools: create_lofi_music_video / check_video_status / upload_to_youtube
│   │   ├── requirements.txt
│   │   └── output/                     # generated visual_*.png / audio_*.wav / lofi_mv_*.mp4
│   ├── credentials/                    # YouTube OAuth client + token (gitignored)
│   ├── .env.example                    # secret/template (no real keys)
│   └── openclaw.config.example.json    # agents / tools / mcp / cron (redacted)
├── slides/                             # final presentation PDF
├── paper/                              # term paper (Lofi-PD report, Part 1 / Part 2)
├── usage.log/                          # 7-day daily-use evidence (logs + screenshots)
├── demo_video/                         # ≤ 5-minute screen capture
├── assets/                             # README images (workflow diagram, etc.)
└── README.md
```

> Secrets (`code/.env`, `code/credentials/*`, `openclaw.json`) are **never committed** — only redacted example files are included.
