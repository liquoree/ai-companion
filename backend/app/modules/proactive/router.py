from datetime import datetime
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.models import AppState, Message
from app.modules.proactive.service import create_proactive_message

router = APIRouter(prefix="/api/proactive", tags=["proactive"])


class TimezonePayload(BaseModel):
    timezone: str = Field(min_length=1, max_length=80)


@router.get("/messages")
def get_proactive_messages(after_id: int = Query(default=0, ge=0), db: Session = Depends(get_db)):
    items = db.scalars(select(Message).where(Message.kind == "proactive", Message.id > after_id)
                       .order_by(Message.id).limit(30)).all()
    return [{"id": item.id, "role": item.role, "content": item.content,
             "kind": item.kind, "created_at": item.created_at.isoformat() if item.created_at else None}
            for item in items]


@router.put("/timezone")
def set_timezone(payload: TimezonePayload, db: Session = Depends(get_db)):
    try:
        ZoneInfo(payload.timezone)
    except ZoneInfoNotFoundError as exc:
        raise HTTPException(422, "Неизвестный часовой пояс") from exc
    row = db.get(AppState, "timezone")
    if row is None:
        db.add(AppState(key="timezone", value=payload.timezone))
    else:
        row.value = payload.timezone
    db.commit()
    return {"timezone": payload.timezone, "quiet_hours": "23:00-08:00"}


@router.post("/demo-run")
async def demo_run(db: Session = Depends(get_db)):
    if not get_settings().effective_demo_mode:
        raise HTTPException(404, "Доступно только в явно обозначенном demo-режиме")
    message = await create_proactive_message(db, force=True)
    return {"created": message is not None,
            "message_id": message.id if message else None}
