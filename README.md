# 🎵 UA Music — AI Content Studio & Telegram Ecosystem

![Python](https://img.shields.io/badge/Python-3.13-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-REST%20API-009688?logo=fastapi&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-WAL%20Database-003B57?logo=sqlite&logoColor=white)
![Aiogram](https://img.shields.io/badge/Aiogram-3.x-26A5E4?logo=telegram&logoColor=white)
![Vue 3](https://img.shields.io/badge/Vue-3.5-4FC08D?logo=vuedotjs&logoColor=white)
![TypeScript](https://img.shields.io/badge/TypeScript-6.0-3178C6?logo=typescript&logoColor=white)
![Gemini AI](https://img.shields.io/badge/Google-Gemini%20AI-8E75B2?logo=googlegemini&logoColor=white)
![Pytest](https://img.shields.io/badge/Tests-Pytest-0A9EDC?logo=pytest&logoColor=white)

Full-stack monorepo built for the **UA Music** community: an AI-powered web editorial studio, SQLite-backed REST API with team authentication, content scheduling with auto-publish, and an Aiogram 3 Telegram bot for music metadata editing and publishing.

---

## ✨ Key Features

### 🖥️ Web Post Studio (`frontend/`)
- **Team Authentication & Roles:** Login screen backed by PBKDF2-SHA256 hashed passwords and revocable Bearer sessions (`admin` & `editor` roles), plus a **Team / Account** tab to create/disable/reset team accounts and update passwords.
- **Editorial Dashboard:** Create, search, filter (`draft`, `reviewed`, `approved`, `published`), edit, and manage posts with dark/light theme support.
- **Multi-Photo Albums & Lightbox Viewer:** Upload 1–10 photos per post (`.jpg`, `.png`, `.webp`) with full-screen zoomable gallery preview (`NImageGroup`), plus untouched music file attachment (`.mp3`, `.wav`, `.flac`, `.ogg`, `.m4a`, `.aac`) with `<audio>` preview.
- **Draft Auto-Save & Zero-Duplicate Editing:** `Create Post` automatically persists form fields in `localStorage` (and media across tab switches); editing from an existing draft in `Music Post` updates that draft in place without duplicating it.
- **Weekly Content Schedule (`Schedule` tab):** Visual Mon · Wed · Fri (Music) & Sat (Interactive) planner with quick 18:00 slots, `Assign Existing` / `+ New Post`, and per-post **Auto-Publish** toggle.
- **AI Generation Studio:** Generate concise, anti-cliché Ukrainian music posts from **YouTube URLs / song titles** or **album covers** using Google Gemini AI (structured JSON output).
- **Activity Logs Table:** Searchable, filterable audit table tracking **Time**, **User**, **Action**, and **Level** across Web UI users, Telegram Bot commands, and automated background jobs.

### ✈️ Smart Telegram Publishing, Sync & Auto-Publisher (`backend/`)
- **Multi-Photo Album + Next-Message Audio:** Publishes **1 photo + text** (`send_photo`) or **2–10 photos album + text** (`send_media_group`) together (automatically respecting Telegram's 1024-char caption limit), and sends the original **music file untouched** in the next message.
- **Background Auto-Publisher:** FastAPI `lifespan` scheduler checks every 30s and automatically publishes `APPROVED` posts with `auto_publish=true` once `scheduled_at` arrives (also triggerable via `POST /api/v1/posts/run-scheduled`).
- **Deleted-Post Auto-Sync:** Silently verifies published posts against Telegram Bot API (`POST /api/v1/posts/sync-telegram` + periodic sync). Posts deleted in Telegram automatically revert from `published` to `draft`.
- **SQLite Persistence:** Relational SQLite database (`ua_music.db` in WAL mode) with `users`, `posts`, `logs`, and `sessions` tables plus automatic schema migration and one-time import from legacy `posts.json` / `logs.json`.

### 🤖 Telegram Bot & MP3 Metadata Editor (`backend/bot/`)
- **Interactive `/mp3` (`/meta`) Metadata Editor:** Dedicated Telegram command with inline buttons to edit **track title (`TIT2`)**, **artist/performer (`TPE1`)**, and **embedded ID3v2.3 JPEG cover (`APIC`)** on the fly.
- **Bot AI & Editorial Commands:** `/song`, photo-to-post analysis, `/posts`, `/review`, `/edit`, `/approve`, `/delete`, `/rules`, `/all` team announcements, and `/cancel`.
- **Channel Auto-Comments:** Automatically replies with community links under audio posts in linked discussion groups.
- **Interactive CLI:** Manage and generate posts directly from the terminal (`python -m bot.console`).

---

## 🏗️ Architecture

```mermaid
flowchart LR
    UI["Vue 3 + Naive UI\nWeb Post Studio"] -->|REST API + Bearer Auth| API["FastAPI Backend\n/api/v1/* + Scheduler"]
    BOT["Aiogram 3\nTelegram Bot"] --> SVC["Shared Services\nGemini AI · yt-dlp · Mutagen/Pillow\nTelegramService · Auth · Storage · Logs"]
    API --> SVC
    SVC --> DB[("SQLite (WAL)\nusers · posts · logs · sessions\n+ media/")]
    SVC --> GEMINI["Google Gemini API"]
    SVC --> TG["Telegram Bot API\nChannel & Manager"]
```

---

## 🛠️ Tech Stack

| Layer | Technologies |
| :--- | :--- |
| **Backend API & Auth** | Python 3.13, FastAPI, Pydantic v2, Uvicorn, PBKDF2-SHA256 + Bearer Sessions |
| **Database** | SQLite 3 (WAL mode, foreign keys, automatic column migration) |
| **Telegram Bot** | Aiogram 3, FSM States, Inline Keyboards |
| **AI & Media Processing** | Google GenAI SDK (Gemini JSON mode), `yt-dlp`, Pillow, Mutagen (ID3v2.3) |
| **Frontend** | Vue 3, TypeScript, Vite, Naive UI (`NDataTable`, `NImageGroup`) |
| **Testing & Deployment** | Pytest, FastAPI TestClient (`httpx`), `vue-tsc`, Northflank / Render / Railway |

---

## 📁 Monorepo Structure

```text
UA-music-bot/
├── backend/
│   ├── api/                        # FastAPI app, DI, schemas & routes
│   │   ├── main.py                 # App factory, CORS & background auto-publish lifespan
│   │   ├── dependencies.py         # Service providers & Bearer auth guards
│   │   ├── schemas.py              # Request/response Pydantic models
│   │   └── routes/
│   │       ├── health.py           # Public healthcheck endpoints
│   │       ├── auth.py             # Login, logout, /me, password & admin team CRUD
│   │       ├── posts.py            # CRUD, AI gen, multi-photo/audio, publish, sync & scheduler
│   │       ├── telegram.py         # Live Telegram bot & channel status
│   │       └── logs.py             # Activity log query & admin clear endpoints
│   ├── bot/                        # Aiogram 3 Telegram bot & CLI console
│   │   ├── bot.py                  # Bot entry point & router wiring
│   │   ├── states.py               # FSM states for /mp3 metadata editing
│   │   ├── console.py              # Interactive CLI studio
│   │   └── handlers/               # autobot, channel, music (/mp3), rules, team
│   ├── shared/                     # Reusable core modules
│   │   ├── config.py               # Centralized env, DB, auth & scheduler config
│   │   ├── db.py                   # SQLite schema, migrations & default admin seeding
│   │   ├── security.py             # PBKDF2 password hashing & token utilities
│   │   ├── auth_service.py         # Team accounts & revocable session management
│   │   ├── scheduler.py            # Due scheduled post auto-publisher
│   │   ├── models.py               # PostItem, LogEntry, UserPublic & enums
│   │   ├── storage.py              # SQLite PostStorage
│   │   ├── logs.py                 # SQLite LogStorage
│   │   └── services/               # gemini_service, youtube_service, music, telegram_service
│   ├── test/                       # Unit & integration tests (pytest)
│   ├── Procfile                    # Deployment process definitions
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── api/client.ts           # Typed REST client with Bearer auth & media tokens
│   │   ├── types/post.ts           # Shared TypeScript interfaces
│   │   ├── utils/                  # createPostDraft.ts (localStorage), schedule.ts
│   │   ├── components/             # LoginView, PostsList, Schedule, CreatePost, AiStudio, MusicPost, TelegramBot, Logs, Team, EditPostModal
│   │   └── App.vue                 # Auth shell, navigation, auto-reconnect & sync
│   └── package.json
├── .gitignore
└── README.md
```

---

## 🔌 REST API Overview

| Method & Endpoint | Description |
| :--- | :--- |
| `GET /health` | Public service health check |
| `POST /api/v1/auth/login` | Authenticate team member and receive Bearer token |
| `POST /api/v1/auth/logout` | Revoke active session token |
| `GET /api/v1/auth/me` | Get current authenticated user profile |
| `POST /api/v1/auth/change-password` | Update current user's password |
| `GET / POST / PATCH / DELETE /api/v1/auth/users` | Admin team account management |
| `GET / POST /api/v1/posts` | List or create posts (supports `scheduled_at`, `post_type`, `auto_publish`) |
| `POST /api/v1/posts/generate/song` | Generate a post from a YouTube URL or track title via Gemini AI |
| `POST /api/v1/posts/generate/image` | Analyze an uploaded cover/photo via Gemini AI and attach it to the draft |
| `PATCH / DELETE /api/v1/posts/{id}` | Update post content/schedule/status or delete post with media cleanup |
| `POST /api/v1/posts/{id}/approve` | Mark post as `approved` |
| `POST /api/v1/posts/{id}/images` | Upload 1–10 photos to a post (up to 10 MB each) |
| `GET / DELETE /api/v1/posts/{id}/images/{image_id}` | Stream or delete an individual attached photo |
| `POST / GET / DELETE /api/v1/posts/{id}/audio` | Attach, stream, or remove an untouched music file (up to 50 MB) |
| `POST /api/v1/posts/{id}/publish` | Publish photo/album + text (and audio in the next message) to Telegram |
| `POST /api/v1/posts/sync-telegram` | Verify published posts in Telegram and revert deleted ones to `draft` |
| `POST /api/v1/posts/run-scheduled` | Run auto-publisher for all due `approved` scheduled posts |
| `GET /api/v1/telegram/status` | Check live bot connection, username, and target channel |
| `GET / DELETE /api/v1/logs` | Query filtered activity logs or clear log history (admin) |

Interactive Swagger documentation is available at `http://localhost:8000/docs` when the backend is running.

---

## 🚀 Quick Start

### 1. Clone the repository
```bash
git clone https://github.com/Kasen69/UA-music-bot.git
cd UA-music-bot
```

### 2. Backend Setup (FastAPI + SQLite + Telegram Bot)
```bash
python -m venv venv

# Windows PowerShell
.\venv\Scripts\Activate.ps1
# macOS / Linux
# source venv/bin/activate

cd backend
cp .env.example .env
# Configure TOKEN, CHANNEL_USERNAME, manager_id, GEMINI_API_KEY, and optional ADMIN_LOGIN/ADMIN_PASSWORD

python -m pip install -r requirements.txt

# Run REST API (http://localhost:8000/docs)
python -m uvicorn api.main:app --host 0.0.0.0 --port 8000 --reload

# Run Telegram Bot (in a separate terminal)
python -m bot.bot
```

### 3. Frontend Setup (Vue 3 Web Studio)
```bash
cd frontend
cp .env.example .env
npm install
npm run dev
```
Open `http://localhost:5173` in your browser and sign in with your configured admin account (then create individual accounts for teammates in the **Team** tab).

---

## 🧪 Running Tests & Build Checks

```bash
# Backend unit & API integration tests
cd backend
python -m pytest

# Frontend TypeScript type-check & production build
cd frontend
npm run build
```

---

## ☁️ Deployment Notes

When deploying the backend service on **Northflank**, **Render**, or **Railway**:
- Set **Build Context / Root Directory** to `/backend`.
- Mount a **Persistent Volume** at `/app/backend/shared/data` so `ua_music.db` and uploaded media persist across restarts.
- Configure environment variables (`TOKEN`, `CHANNEL_USERNAME`, `GEMINI_API_KEY`, `GEMINI_MODEL`, `manager_id`, `ADMIN_LOGIN`, `ADMIN_PASSWORD`, `ADMIN_USERNAME`, `API_CORS_ORIGINS`) in the hosting provider's dashboard.
- See [`backend/README.md`](backend/README.md) for additional backend documentation (in Ukrainian).

---

## 👥 Authors

- **[@Kasen69](https://github.com/Kasen69)** — Backend Architecture, FastAPI, SQLite, Auth, Telegram Bot, Gemini AI & Media Pipelines
- **[@vovakiriliuk](https://github.com/vovakiriliuk)** — Frontend Web Studio (Vue 3, TypeScript, Naive UI)
