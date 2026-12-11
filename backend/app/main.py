import asyncio
from contextlib import asynccontextmanager, suppress

from alembic import command
from alembic.config import Config
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import get_settings
from app.core.database import SessionLocal
from app.models import Adaptation, Character, MoodEvent
from app.modules.adaptation.router import DEFAULTS, router as adaptation_router
from app.modules.character.router import router as character_router
from app.modules.chat.router import archive_router, router as chat_router
from app.modules.life_events.router import router as life_events_router
from app.modules.memory.router import router as memory_router
from app.modules.news.router import router as news_router
from app.modules.proactive.router import router as proactive_router
from app.modules.proactive.service import scheduler_loop
from app.modules.system.router import router as system_router


def initialize_database() -> None:
    settings = get_settings()
    if not settings.ai_api_key.strip():
        raise RuntimeError("AI_API_KEY не задан. Укажите ключ в backend/.env для запуска приложения.")
    command.upgrade(Config("alembic.ini"), "head")
    with SessionLocal() as db:
        character = db.query(Character).first()
        if character is None:
            character = Character()
            db.add(character)
            db.flush()
            db.add(MoodEvent(value=character.mood, reason="Начальное настроение"))
        for key, value in DEFAULTS.items():
            if db.get(Adaptation, key) is None:
                db.add(Adaptation(key=key, value=value, reason="Исходное значение"))
        db.commit()


@asynccontextmanager
async def lifespan(_: FastAPI):
    initialize_database()
    task = asyncio.create_task(scheduler_loop())
    yield
    task.cancel()
    with suppress(asyncio.CancelledError):
        await task


app = FastAPI(title="AI Companion API", version="0.1.0", lifespan=lifespan)
settings = get_settings()
app.add_middleware(CORSMiddleware, allow_origins=[settings.frontend_origin],
                   allow_credentials=True, allow_methods=["*"], allow_headers=["*"])
for router in (system_router, character_router, chat_router, memory_router, adaptation_router,
               life_events_router, news_router, proactive_router):
    app.include_router(router)
app.include_router(archive_router)
