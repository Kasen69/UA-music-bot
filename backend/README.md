# ⚙️ UA Music Backend

Самодостатній Python-бекенд для спільноти **UA Music**:
- **`api/`** — FastAPI REST API для керування постами та запуску AI-генерації.
- **`bot/`** — Telegram-бот на Aiogram 3 (обкладинки MP3, AI-пости через Gemini, автокоментарі каналу, командні оголошення) та CLI-консоль.
- **`shared/`** — перевикористовувані модулі (конфігурація, Pydantic-моделі, JSON-сховище, сервіси Gemini/YouTube/MP3, утиліти пам'яті).
- **`test/`** — автоматизовані тести (`pytest`).

---

## 📁 Структура `backend/`

```text
backend/
├── api/                        # FastAPI додаток
│   ├── main.py                 # Точка входу FastAPI + CORS
│   ├── dependencies.py         # Dependency Injection
│   ├── schemas.py              # Pydantic-схеми запитів/відповідей
│   └── routes/
│       ├── health.py           # GET /, GET /health
│       ├── posts.py            # CRUD /api/v1/posts, AI-генерація, фото/аудіо, публікація та sync із Telegram
│       ├── telegram.py         # GET /api/v1/telegram/status
│       └── logs.py             # GET / DELETE /api/v1/logs
├── bot/                        # Telegram-бот та CLI
│   ├── bot.py                  # Головна точка входу бота
│   ├── states.py               # FSM-стани Aiogram
│   ├── console.py              # Інтерактивна CLI-консоль
│   ├── autobot_standalone.py   # Автономний бот
│   ├── gemini_demo.py          # Демо-скрипт Gemini API
│   ├── handlers/               # Роутери: autobot, channel, music, profile, rules, team
│   └── services/               # Bot-специфічні сервіси (files, team_service)
├── shared/                     # Спільні модулі для всього backend
│   ├── config.py               # Єдина конфігурація (backend/.env)
│   ├── models.py               # Pydantic-моделі (PostItem, LogEntry, PostStatus, PostSource)
│   ├── storage.py              # JSON-сховище постів (PostStorage)
│   ├── logs.py                 # JSON-сховище логів (LogStorage)
│   ├── memory.py               # Очищення пам'яті (gc + malloc_trim)
│   ├── data/
│   │   ├── posts.json          # Спільна база постів
│   │   ├── logs.json           # Історія дій (ігнорується Git)
│   │   └── media/              # Завантажені фото та аудіофайли (ігнорується Git)
│   └── services/               # Спільні сервіси (gemini, youtube, post_generator, music, telegram_service)
├── test/                       # Набір тестів (pytest)
│   ├── conftest.py
│   ├── test_api.py
│   ├── test_bot.py
│   └── test_shared.py
├── .env.example                # Шаблон змінних середовища
├── .python-version             # Версія Python (3.13)
├── Procfile                    # Конфігурація запуску (Render / Heroku)
├── pytest.ini                  # Налаштування pytest
└── requirements.txt            # Залежності Python
```

---

## ⚙️ Налаштування

Скопіюйте `.env.example` у `.env` всередині папки `backend/` та заповніть ключі:

```bash
cp .env.example .env
```

---

## 🚀 Запуск (із папки `backend/`)

```bash
# 1. Встановлення залежностей
pip install -r requirements.txt

# 2. Запуск FastAPI (Swagger UI: http://localhost:8000/docs)
uvicorn api.main:app --reload

# 3. Запуск Telegram-бота
python -m bot.bot

# 4. Запуск консолі
python -m bot.console

# 5. Запуск тестів
pytest
```

> [!NOTE]
> Для деплою на Render / Railway вкажіть **Root Directory: `backend`**.
