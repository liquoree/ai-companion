from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models import LifeEvent

router = APIRouter(prefix="/api/life-events", tags=["life-events"])


@router.get("")
def list_life_events(db: Session = Depends(get_db)):
    items = db.scalars(select(LifeEvent).order_by(LifeEvent.id.desc()).limit(50)).all()
    return [{"id": item.id, "title": item.title, "detail": item.detail,
             "event_date": item.event_date, "status": item.status} for item in items]
