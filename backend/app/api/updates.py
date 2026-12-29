from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_profile
from app.db.session import get_db
from app.models.models import User
from app.schemas.schemas import ReactionIn, UpdateCreateIn, UpdateUpdateIn
from app.services import update_service
from app.services.presenters import update_out

router = APIRouter(prefix="/api/updates", tags=["updates"])


@router.post("", status_code=status.HTTP_201_CREATED)
def create_update(payload: UpdateCreateIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    profile = get_profile(db, user.id)
    update = update_service.create_update(
        db,
        user,
        profile,
        family_id=payload.family_id,
        title=payload.title,
        text=payload.text,
        update_date=payload.update_date,
        category=payload.category,
        media=payload.media,
        ai_question=payload.ai_question,
        publish=payload.publish,
    )
    return update_out(db, update, user.id)


@router.get("")
def list_updates(
    family_id: str = Query(...),
    limit: int = Query(default=30, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    member_id: str | None = Query(default=None),
    category: str | None = Query(default=None),
    year: int | None = Query(default=None, ge=2000, le=2100),
    month: int | None = Query(default=None, ge=1, le=12),
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    saved_only: bool = Query(default=False),
    saved_scope: str = Query(default="me"),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows, total = update_service.list_updates(
        db,
        user.id,
        family_id=family_id,
        limit=limit,
        offset=offset,
        member_id=member_id,
        category=category,
        year=year,
        month=month,
        date_from=date_from,
        date_to=date_to,
        saved_only=saved_only,
        saved_scope=saved_scope,
    )
    return {"items": [update_out(db, row, user.id) for row in rows], "total": total, "limit": limit, "offset": offset}


@router.get("/{update_id}")
def get_update(update_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    update = update_service.get_update_for_viewer(db, update_id, user.id)
    return update_out(db, update, user.id)


@router.put("/{update_id}")
def update_update(update_id: str, payload: UpdateUpdateIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    update = update_service.update_update(
        db,
        user,
        update_id,
        title=payload.title,
        text=payload.text,
        update_date=payload.update_date,
        category=payload.category,
        media=payload.media,
    )
    return update_out(db, update, user.id)


@router.delete("/{update_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_update(update_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    update_service.delete_update(db, user, update_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{update_id}/publish")
def publish_update(update_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    update = update_service.publish_update(db, user, update_id)
    return update_out(db, update, user.id)


@router.post("/{update_id}/save")
def save_update(update_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return update_service.toggle_save_update(db, user.id, update_id)


@router.post("/{update_id}/react")
def react_update(update_id: str, payload: ReactionIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return {"reactions": update_service.react_to_update(db, user.id, update_id, payload.emoji)}
