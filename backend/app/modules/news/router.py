from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models import NewsItem
from app.modules.ai.service import AIBudgetExceeded, AIUnavailable
from app.modules.news.service import NewsRefreshRateLimited, is_configured_news_url, refresh_news

router = APIRouter(prefix="/api/news", tags=["news"])


def _serialize(item: NewsItem) -> dict:
    return {"id": item.id, "title": item.title, "summary": item.summary,
            "url": item.url, "source": item.source,
            "published_at": item.published_at.isoformat() if item.published_at else None,
            "fetched_at": item.fetched_at.isoformat() if item.fetched_at else None}


@router.get("")
def list_news(db: Session = Depends(get_db)):
    cached = db.scalars(select(NewsItem).order_by(NewsItem.published_at.desc().nullslast()).limit(200)).all()
    items = [item for item in cached if is_configured_news_url(item.url)][:40]
    return {"items": [_serialize(item) for item in items], "source_available": bool(items)}


@router.post("/refresh")
async def update_news(db: Session = Depends(get_db)):
    try:
        count = await refresh_news(db)
    except NewsRefreshRateLimited as exc:
        minutes = max(1, (exc.retry_after_seconds + 59) // 60)
        raise HTTPException(429, f"Новости уже проверены. Попробуйте снова примерно через {minutes} мин.") from exc
    except AIBudgetExceeded as exc:
        raise HTTPException(503, "Лимит расходов ИИ исчерпан; новости пока не проверены.") from exc
    except AIUnavailable as exc:
        raise HTTPException(503, "Не удалось проверить новости на безопасность. Попробуйте позже.") from exc
    except Exception as exc:
        raise HTTPException(503, "Не удалось получить ленту новостей; сохранённые новости не изменены.") from exc
    cached = db.scalars(select(NewsItem).order_by(NewsItem.published_at.desc().nullslast()).limit(200)).all()
    items = [item for item in cached if is_configured_news_url(item.url)][:40]
    message = "Новости обновлены." if count else "Новых новостей для детской ленты пока не нашлось."
    return {"updated": count, "items": [_serialize(item) for item in items], "message": message}
