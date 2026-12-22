# 🎵 UA Music — AI Content Studio & Telegram Ecosystem

![Python](https://img.shields.io/badge/Python-3.13-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-REST%20API-009688?logo=fastapi&logoColor=white)
![Aiogram](https://img.shields.io/badge/Aiogram-3.x-26A5E4?logo=telegram&logoColor=white)
![Vue 3](https://img.shields.io/badge/Vue-3.5-4FC08D?logo=vuedotjs&logoColor=white)
![TypeScript](https://img.shields.io/badge/TypeScript-6.0-3178C6?logo=typescript&logoColor=white)
![Gemini AI](https://img.shields.io/badge/Google-Gemini%20AI-8E75B2?logo=googlegemini&logoColor=white)
![Pytest](https://img.shields.io/badge/Tests-Pytest-0A9EDC?logo=pytest&logoColor=white)

Full-stack monorepo built for the **UA Music** community: an AI-powered web editorial studio, REST API, and Telegram bot that automates music content creation, media enrichment, editorial review, publishing, and activity auditing.

---

## ✨ Key Features

### 🖥️ Web Post Studio (`frontend/`)
- **Editorial Dashboard:** Create, search, filter (`draft`, `reviewed`, `approved`, `published`), edit, and manage posts with dark/light theme support.
- **AI Generation Studio:** Generate Ukrainian-language music posts directly from **YouTube URLs / song titles** or **uploaded album covers** using Google Gemini AI.
- **Photo + Music Publishing Workflow:** Drag-and-drop cover photo upload (`.jpg`, `.png`, `.webp`) and audio file attachment (`.mp3`, `.wav`, `.flac`, `.ogg`, `.m4a`, `.aac`) with built-in image and `<audio>` previews, plus one-click **Save & Publish**.
- **Activity Logs Table:** Searchable, filterable audit table tracking **Time**, **User**, **Action**, and **Level** across both Web UI users and Telegram Bot commands.

### ✈️ Smart Telegram Publishing & Sync (`backend/`)
- **Two-Stage Media Publishing:** Publishes **Photo + Formatted HTML Post** together as the first message (automatically handling Telegram's 1024-character caption limit) and sends the **attached music track** in the next message with extracted ID3 metadata (`title`, `performer`).
- **Manager Preview Mode:** Send draft previews directly to a manager before publishing to the live channel.
- **Deleted-Post Auto-Sync:** Silently verifies published posts against Telegram Bot API (`POST /api/v1/posts/sync-telegram` + automatic background sync). If a post is deleted in Telegram, it automatically moves from `published` back to `draft` and logs the event.

### 🤖 Telegram Bot & Audio Tools (`backend/bot/`)
- **MP3 Cover Editor:** Embeds high-res JPEG album art into MP3 ID3v2.3 tags (`Mutagen` + `Pillow`) and generates Telegram-compliant player thumbnails.
- **Bot AI & Review Commands:** `/song`, photo-to-post analysis, `/posts`, `/review`, `/edit`, `/approve`, `/delete`, `/rules`, and `/all` team announcements.
- **Channel Auto-Comments:** Automatically replies with community links under audio posts in linked discussion groups.
- **Interactive CLI:** Manage and generate posts directly from the terminal (`python -m bot.console`).

---

## 🏗️ Architecture

```mermaid
flowchart LR
    UI["Vue 3 + Naive UI\nWeb Post Studio"] -->|REST API + X-User| API["FastAPI Backend\n/api/v1/*"]
    BOT["Aiogram 3\nTelegram Bot"] --> SVC["Shared Services\nGemini AI · yt-dlp · Mutagen/Pillow\nTelegramService · Storage · Logs"]
    API --> SVC
    SVC --> DATA[("JSON Storage\nposts.json · logs.json\nmedia/")]
    SVC --> GEMINI["Google Gemini API"]
    SVC --> TG["Telegram Bot API\nChannel & Manager"]
```

---

## 🛠️ Tech Stack

| Layer | Technologies |
| :--- | :--- |
| **Backend API** | Python 3.13, FastAPI, Pydantic v2, Uvicorn |
| **Telegram Bot** | Aiogram 3, FSM States |
| **AI & Media Processing** | Google GenAI SDK (Gemini), `yt-dlp`, Pillow, Mutagen (ID3v2.3) |
| **Frontend** | Vue 3, TypeScript, Vite, Naive UI, Tailwind CSS v4 |
| **Testing & Quality** | Pytest, FastAPI TestClient (`httpx`), `vue-tsc` |
| **Deployment** | Northflank / Render / Railway (`Procfile`, Buildpacks) |

---

## 📁 Monorepo Structure

```text
UA-music-bot/
├── backend/
│   ├── api/                        # FastAPI app, DI, schemas & routes
│   │   ├── main.py                 # App factory & CORS configuration
│   │   ├── dependencies.py         # Service providers & X-User actor extraction
│   │   ├── schemas.py              # Request/response Pydantic models
│   │   └── routes/
│   │       ├── health.py           # Healthcheck endpoints
│   │       ├── posts.py            # CRUD, AI gen, photo/audio upload, publish & TG sync
│   │       ├── telegram.py         # Live Telegram bot & channel status
│   │       └── logs.py             # Activity log query & clear endpoints
│   ├── bot/                        # Aiogram 3 Telegram bot & CLI console
│   │   ├── bot.py                  # Bot entry point & router wiring
│   │   ├── console.py              # Interactive CLI studio
│   │   └── handlers/               # autobot, channel, music, rules, team
│   ├── shared/                     # Reusable core modules
│   │   ├── config.py               # Centralized env & path configuration
│   │   ├── models.py               # PostItem, LogEntry & enums
│   │   ├── storage.py              # JSON post persistence
│   │   ├── logs.py                 # JSON activity log store
│   │   └── services/               # gemini_service, youtube_service, music, telegram_service
│   ├── test/                       # Unit & integration tests (pytest)
│   ├── Procfile                    # Deployment process definitions
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── api/client.ts           # Typed REST client with X-User header
│   │   ├── types/post.ts           # Shared TypeScript interfaces
│   │   ├── components/             # PostsList, CreatePost, AiStudio, MusicPost, TelegramBot, Logs, EditPostModal
│   │   └── App.vue                 # Dashboard layout, auto-sync & state management
│   └── package.json
├── .gitignore
└── README.md
```

---

## 🔌 REST API Overview

| Method & Endpoint | Description |
| :--- | :--- |
| `GET /health` | Service health check |
| `GET /api/v1/posts` | List posts (optional `?status=` filter) |
| `POST /api/v1/posts` | Create a manual post |
| `POST /api/v1/posts/generate/song` | Generate a post from a YouTube URL or track name via Gemini AI |
| `POST /api/v1/posts/generate/image` | Analyze an uploaded cover/photo via Gemini AI and attach it to the draft |
| `PATCH /api/v1/posts/{id}` | Update post title, content, hashtags, status, or review notes |
| `POST /api/v1/posts/{id}/approve` | Mark post as `approved` |
| `POST / GET / DELETE /api/v1/posts/{id}/image` | Attach, preview, or remove a post cover photo (up to 10 MB) |
| `POST / GET / DELETE /api/v1/posts/{id}/audio` | Attach, stream, or remove a music file (up to 50 MB) |
| `POST /api/v1/posts/{id}/publish` | Publish photo + text (and audio in the next message) to channel or manager |
| `POST /api/v1/posts/sync-telegram` | Verify published posts in Telegram and revert deleted ones to `draft` |
| `GET /api/v1/telegram/status` | Check live bot connection, username, and target channel |
| `GET / DELETE /api/v1/logs` | Query filtered activity logs or clear log history |

Interactive Swagger documentation is available at `http://localhost:8000/docs` when the backend is running.

---

## 🚀 Quick Start

### 1. Clone the repository
```bash
git clone https://github.com/Kasen69/UA-music-bot.git
cd UA-music-bot
```

### 2. Backend Setup (FastAPI + Telegram Bot)
```bash
python -m venv venv

# Windows PowerShell
.\venv\Scripts\Activate.ps1
# macOS / Linux
# source venv/bin/activate

cd backend
cp .env.example .env
# Fill in TOKEN, CHANNEL_USERNAME, manager_id, and GEMINI_API_KEY inside backend/.env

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
Open `http://localhost:5173` in your browser.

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
- Configure environment variables (`TOKEN`, `CHANNEL_USERNAME`, `GEMINI_API_KEY`, `GEMINI_MODEL`, `manager_id`, `API_CORS_ORIGINS`) in the hosting provider's dashboard.
- See [`backend/README.md`](backend/README.md) for additional backend documentation (in Ukrainian).

---

## 👥 Authors

- **[@Kasen69](https://github.com/Kasen69)** — Backend Architecture, FastAPI, Telegram Bot, Gemini AI & Media Pipelines
- **[@vovakiriliuk](https://github.com/vovakiriliuk)** — Frontend Web Studio (Vue 3, TypeScript, Naive UI)
