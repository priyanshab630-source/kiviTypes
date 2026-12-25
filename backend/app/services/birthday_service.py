from __future__ import annotations

from datetime import date, datetime, timezone

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.models import Birthday, BirthdayWish, FamilyCircle, FamilyMember, User, UserProfile
from app.services.ai_content import generate_birthday_draft
from app.services.presenters import birthday_out, user_card


def require_member(db: Session, family_id: str, user_id: str) -> FamilyMember:
    member = db.scalar(
        select(FamilyMember).where(
            FamilyMember.family_circle_id == family_id,
            FamilyMember.user_id == user_id,
            FamilyMember.status == "active",
        )
    )
    if member is None:
        raise HTTPException(status_code=403, detail="You are not a member of this family circle.")
    return member


def ensure_birthday(db: Session, family_id: str, user_id: str) -> Birthday | None:
    profile = db.get(UserProfile, user_id)
    if profile is None or profile.birthday is None:
        return None
    existing = db.scalar(
        select(Birthday).where(Birthday.family_circle_id == family_id, Birthday.user_id == user_id)
    )
    if existing:
        if existing.birthday != profile.birthday:
            existing.birthday = profile.birthday
        return existing
    row = Birthday(family_circle_id=family_id, user_id=user_id, birthday=profile.birthday)
    db.add(row)
    db.flush()
    return row


def upsert_birthday(db: Session, viewer: User, family_id: str, *, target_user_id: str | None, birthday: date, note: str | None) -> Birthday:
    member = require_member(db, family_id, viewer.id)
    target = target_user_id or viewer.id
    if target != viewer.id:
        if member.role != "admin":
            raise HTTPException(status_code=403, detail="Only a family admin can set another member's birthday.")
        require_member(db, family_id, target)
    profile = db.get(UserProfile, target)
    if profile is None:
        raise HTTPException(status_code=404, detail="Member profile not found.")
    profile.birthday = birthday
    row = ensure_birthday(db, family_id, target)
    assert row is not None
    if note is not None:
        row.note = note.strip()[:280] or None
    db.commit()
    db.refresh(row)
    return row


def list_birthdays(db: Session, viewer: User, family_id: str, within_days: int = 366) -> list[dict]:
    require_member(db, family_id, viewer.id)
    members = db.scalars(
        select(FamilyMember).where(FamilyMember.family_circle_id == family_id, FamilyMember.status == "active")
    ).all()
    for member in members:
        ensure_birthday(db, family_id, member.user_id)
    db.commit()
    rows = db.scalars(select(Birthday).where(Birthday.family_circle_id == family_id)).all()
    items = [birthday_out(db, row, viewer.id) for row in rows]
    items = [item for item in items if item["days_until"] <= within_days]
    items.sort(key=lambda item: (item["days_until"], item["user"]["display_name"]))
    return items


def add_wish(db: Session, viewer: User, birthday_id: str, message: str) -> dict:
    row = db.get(Birthday, birthday_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Birthday not found.")
    require_member(db, row.family_circle_id, viewer.id)
    existing = db.scalar(
        select(BirthdayWish).where(BirthdayWish.birthday_id == row.id, BirthdayWish.user_id == viewer.id)
    )
    if existing:
        existing.message = message.strip()[:1000]
    else:
        db.add(BirthdayWish(birthday_id=row.id, user_id=viewer.id, message=message.strip()[:1000]))
    db.commit()
    return birthday_out(db, row, viewer.id)


def draft_wish(db: Session, viewer: User, profile: UserProfile, birthday_id: str, tone: str) -> dict:
    row = db.get(Birthday, birthday_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Birthday not found.")
    require_member(db, row.family_circle_id, viewer.id)
    target = user_card(db, row.user_id)["display_name"]
    message = generate_birthday_draft(
        birthday_person=target,
        from_name=profile.display_name,
        tone=tone,
        language=profile.preferred_language,
    )
    return {"message": message, "for": target, "tone": tone}
