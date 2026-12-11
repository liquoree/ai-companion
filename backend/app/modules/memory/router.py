from fastapi import APIRouter, Depends
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models import Memory

router = APIRouter(prefix="/api/memories", tags=["memory"])


@router.get("")
def list_memories(db: Session = Depends(get_db)):
    items = db.scalars(select(Memory).order_by(Memory.created_at.desc()).limit(50)).all()
    return [{"id": item.id, "fact": item.fact, "category": item.category,
             "created_at": item.created_at.isoformat() if item.created_at else None} for item in items]


@router.delete("/{memory_id}")
def delete_memory(memory_id: int, db: Session = Depends(get_db)):
    item = db.get(Memory, memory_id)
    if item:
        db.delete(item)
        db.commit()
    return {"deleted": True}


@router.delete("")
def clear_memories(db: Session = Depends(get_db)):
    result = db.execute(delete(Memory))
    db.commit()
    return {"deleted": result.rowcount or 0}
