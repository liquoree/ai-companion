# Backend

## Локальный запуск (Windows PowerShell)

```powershell
cd backend
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
uvicorn app.main:app --reload
```

При старте Alembic применяет миграции автоматически. Без `AI_API_KEY` backend остаётся в демонстрационном режиме. Swagger UI доступен по адресу `http://localhost:8000/docs`.

## Проверки

Из каталога `backend` после активации окружения:

```powershell
pytest
```

База SQLite по умолчанию создаётся в `backend/ai_companion.db`; она игнорируется Git.
