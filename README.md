# 🎵 UA Music Monorepo

Монорепозиторій екосистеми **UA Music**, розділений на незалежні частини `backend/` та `frontend/`.

```text
UA Music/
├── backend/       # Python бекенд: Telegram-бот (Aiogram 3), REST API (FastAPI), спільні сервіси та тести
├── frontend/      # (У розробці) Веб-інтерфейс проєкту
├── .gitignore     # Спільні правила ігнорування для Python та Node.js
└── README.md
```

## 🚀 Швидкий старт

### Backend
Усі залежності, конфігурації (`requirements.txt`, `Procfile`, `pytest.ini`, `.python-version`, `.env`) та код бекенду знаходяться всередині [`backend/`](backend/README.md):

```bash
cd backend
cp .env.example .env
pip install -r requirements.txt

# Запуск FastAPI (http://localhost:8000/docs)
uvicorn api.main:app --reload

# Запуск Telegram-бота
python -m bot.bot

# Запуск тестів
pytest
```

Детальніше про структуру та ендпоінти читайте у [`backend/README.md`](backend/README.md).
