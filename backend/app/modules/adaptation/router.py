from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models import Adaptation, AdaptationLog

router = APIRouter(prefix="/api/adaptation", tags=["adaptation"])
DEFAULTS = {"brevity": 0.55, "initiative": 0.35, "curiosity": 0.55}


class AdaptationUpdate(BaseModel):
    value: float = Field(ge=0, le=1)
    reason: str = Field(min_length=3, max_length=180)


@router.get("")
def get_adaptation(db: Session = Depends(get_db)):
    rows = db.scalars(select(Adaptation)).all()
    values = {row.key: {"value": row.value, "reason": row.reason} for row in rows}
    return {key: values.get(key, {"value": value, "reason": "Исходное значение"})
            for key, value in DEFAULTS.items()}


@router.patch("/{key}")
def update_adaptation(key: str, payload: AdaptationUpdate, db: Session = Depends(get_db)):
    if key not in DEFAULTS:
        raise HTTPException(404, "Неизвестный параметр адаптации")
    row = db.get(Adaptation, key)
    if row is None:
        row = Adaptation(key=key, value=payload.value, reason=payload.reason)
        db.add(row)
    else:
        row.value, row.reason = payload.value, payload.reason
        row.updated_at = datetime.now(timezone.utc)
    db.add(AdaptationLog(key=key, value=payload.value, reason=payload.reason))
    db.commit()
    return {"key": key, "value": payload.value, "reason": payload.reason}


@router.post("/reset")
def reset_adaptation(db: Session = Depends(get_db)):
    for key, value in DEFAULTS.items():
        row = db.get(Adaptation, key)
        if row is None:
            db.add(Adaptation(key=key, value=value, reason="Сброс к исходным настройкам"))
        else:
            row.value, row.reason = value, "Сброс к исходным настройкам"
        db.add(AdaptationLog(key=key, value=value, reason="Сброс к исходным настройкам"))
    db.commit()
    return {"reset": True}


@router.get("/history")
def get_adaptation_history(db: Session = Depends(get_db)):
    items = db.scalars(select(AdaptationLog).order_by(AdaptationLog.id.desc()).limit(50)).all()
    return [{"key": item.key, "value": item.value, "reason": item.reason,
             "created_at": item.created_at.isoformat() if item.created_at else None} for item in items]
