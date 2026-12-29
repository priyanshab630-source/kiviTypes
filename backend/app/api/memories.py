from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_profile
from app.db.session import get_db
from app.models.models import User
from app.services import family_service, memory_service
from app.services.presenters import monthly_out, update_out

router = APIRouter(prefix="/api/memories", tags=["memories"])


@router.get("")
def list_memories(
    family_id: str = Query(...),
    limit: int = Query(default=30, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    member_id: str | None = Query(default=None),
    category: str | None = Query(default=None),
    year: int | None = Query(default=None, ge=2000, le=2100),
    month: int | None = Query(default=None, ge=1, le=12),
    saved_only: bool = Query(default=False),
    saved_scope: str = Query(default="me"),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows, total = memory_service.list_memories(
        db,
        user.id,
        family_id=family_id,
        limit=limit,
        offset=offset,
        member_id=member_id,
        category=category,
        year=year,
        month=month,
        saved_only=saved_only,
        saved_scope=saved_scope,
    )
    return {"items": [update_out(db, row, user.id) for row in rows], "total": total, "limit": limit, "offset": offset}


@router.get("/monthly")
def monthly_memory(
    family_id: str = Query(...),
    year: int = Query(..., ge=2000, le=2100),
    month: int = Query(..., ge=1, le=12),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = get_profile(db, user.id)
    family = family_service.get_family_for_member(db, family_id, user.id)
    row = memory_service.monthly_summary(db, user, profile, family, year, month)
    return monthly_out(row)


@router.get("/{memory_id}")
def get_memory(memory_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    from app.services import update_service

    update = update_service.get_update_for_viewer(db, memory_id, user.id)
    return update_out(db, update, user.id)
