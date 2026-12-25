from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_profile
from app.db.session import get_db
from app.models.models import User
from app.schemas.schemas import BirthdayDraftIn, BirthdayUpsertIn, BirthdayWishIn
from app.services import birthday_service
from app.services.presenters import birthday_out

router = APIRouter(prefix="/api/birthdays", tags=["birthdays"])


@router.get("")
def list_birthdays(
    family_id: str = Query(...),
    within_days: int = Query(default=366, ge=1, le=366),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return {"items": birthday_service.list_birthdays(db, user, family_id, within_days=within_days)}


@router.put("/{family_id}")
def upsert_birthday(family_id: str, payload: BirthdayUpsertIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    row = birthday_service.upsert_birthday(
        db, user, family_id, target_user_id=payload.user_id, birthday=payload.birthday, note=payload.note
    )
    return birthday_out(db, row, user.id)


@router.post("/{birthday_id}/wish")
def add_wish(birthday_id: str, payload: BirthdayWishIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return birthday_service.add_wish(db, user, birthday_id, payload.message)


@router.post("/{birthday_id}/draft")
def draft_wish(birthday_id: str, payload: BirthdayDraftIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    profile = get_profile(db, user.id)
    return birthday_service.draft_wish(db, user, profile, birthday_id, payload.tone)
