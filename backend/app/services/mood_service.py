from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

from fastapi import HTTPException
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.time_utils import current_period, local_now, window_for
from app.db.seed import mood_map
from app.models.models import (
    FamilyMember,
    MoodCategory,
    MoodCheckin,
    MoodReaction,
    MoodReminder,
    User,
    UserProfile,
)
from app.services.ai_content import generate_daily_mood_questions, interpret_mood_explicit
from app.services.notification_service import notify_family_about_mood, notify_mood_reaction
from app.services.presenters import mood_category_out, mood_out, user_card


def ensure_daily_questions(db: Session, user: User, profile: UserProfile, local_date: date | None = None) -> list[MoodReminder]:
    day = local_date or local_now(profile.timezone).date()
    existing = db.scalars(
        select(MoodReminder).where(MoodReminder.user_id == user.id, MoodReminder.reminder_date == day)
    ).all()
    by_period = {row.period: row for row in existing}
    if all(p in by_period for p in ("morning", "afternoon", "evening")):
        return sorted(existing, key=lambda r: ["morning", "afternoon", "evening"].index(r.period))

    recent_rows = db.execute(
        select(MoodCategory.label)
        .join(MoodCheckin, MoodCheckin.mood_category_id == MoodCategory.id)
        .where(MoodCheckin.user_id == user.id, MoodCheckin.confirmed.is_(True), MoodCheckin.deleted_at.is_(None))
        .order_by(MoodCheckin.created_at.desc())
        .limit(6)
    ).all()
    recent = [row[0] for row in recent_rows]
    generated = generate_daily_mood_questions(profile.display_name, profile.preferred_language, day.isoformat(), recent)
    now = datetime.now(timezone.utc)
    for item in generated:
        period = item["period"]
        if period in by_period:
            continue
        bounds = window_for(period, day, profile.timezone)
        scheduled = bounds[0] if bounds else now
        row = MoodReminder(
            user_id=user.id,
            reminder_date=day,
            period=period,
            question_text=item["question"],
            generated_by=item["generated_by"],
            scheduled_for=scheduled,
        )
        db.add(row)
        by_period[period] = row
    db.commit()
    return sorted(by_period.values(), key=lambda r: ["morning", "afternoon", "evening"].index(r.period))


def questions_payload(db: Session, user: User, profile: UserProfile) -> list[dict]:
    rows = ensure_daily_questions(db, user, profile)
    now = datetime.now(timezone.utc)
    active = current_period(profile.timezone)
    payload = []
    for row in rows:
        bounds = window_for(row.period, row.reminder_date, profile.timezone)
        payload.append(
            {
                "period": row.period,
                "question": row.question_text,
                "date": row.reminder_date.isoformat(),
                "window_start": bounds[0].isoformat() if bounds else None,
                "window_end": bounds[1].isoformat() if bounds else None,
                "is_window_open": bool(bounds and bounds[0] <= now < bounds[1]),
                "is_active": row.period == active,
                "answered": row.answered_at is not None,
                "generated_by": row.generated_by,
            }
        )
    return payload


def interpret_mood(text: str) -> dict:
    categories = [mood_category_out(c) for c in sorted(mood_map_by_code(), key=lambda c: c.sort_order)]
    return interpret_mood_explicit(text, categories)


def mood_map_by_code() -> list[MoodCategory]:
    # The seed module keeps categories in a stable order; the caller's DB session
    # is used in routes for validation. This helper is only for the public list.
    from app.db.session import SessionLocal

    db = SessionLocal()
    try:
        return db.scalars(select(MoodCategory).order_by(MoodCategory.sort_order)).all()
    finally:
        db.close()


def validate_family_memberships(db: Session, user_id: str, family_ids: list[str]) -> list[FamilyMember]:
    memberships = db.scalars(
        select(FamilyMember).where(
            FamilyMember.user_id == user_id,
            FamilyMember.family_circle_id.in_(family_ids),
            FamilyMember.status == "active",
        )
    ).all()
    found = {m.family_circle_id for m in memberships}
    missing = [fid for fid in family_ids if fid not in found]
    if missing:
        raise HTTPException(status_code=403, detail="You can only share a mood with family circles you belong to.")
    return memberships


def create_mood_checkins(
    db: Session,
    user: User,
    profile: UserProfile,
    *,
    family_ids: list[str],
    mood_code: str,
    original_response: str | None,
    caption: str | None,
    period: str,
    checkin_date: date | None = None,
) -> list[MoodCheckin]:
    validate_family_memberships(db, user.id, family_ids)
    category = db.scalar(select(MoodCategory).where(MoodCategory.code == mood_code))
    if category is None:
        raise HTTPException(status_code=422, detail="That mood option does not exist.")
    local_day = checkin_date or local_now(profile.timezone).date()
    now = datetime.now(timezone.utc)
    expires = now + timedelta(hours=profile_ttl_hours())
    created: list[MoodCheckin] = []
    for family_id in dict.fromkeys(family_ids):
        db.execute(
            update(MoodCheckin)
            .where(
                MoodCheckin.user_id == user.id,
                MoodCheckin.family_circle_id == family_id,
                MoodCheckin.is_current.is_(True),
            )
            .values(is_current=False)
        )
        checkin = MoodCheckin(
            user_id=user.id,
            family_circle_id=family_id,
            mood_category_id=category.id,
            original_response=original_response,
            caption=(caption or "").strip()[:280] or None,
            period=period,
            checkin_date=local_day,
            is_current=True,
            visibility="family",
            confirmed=True,
            expires_at=expires,
        )
        db.add(checkin)
        db.flush()
        created.append(checkin)
        notify_family_about_mood(db, checkin)
    if period in ("morning", "afternoon", "evening"):
        reminder = db.scalar(
            select(MoodReminder).where(
                MoodReminder.user_id == user.id,
                MoodReminder.reminder_date == local_day,
                MoodReminder.period == period,
            )
        )
        if reminder:
            reminder.answered_at = now
    db.commit()
    for checkin in created:
        db.refresh(checkin)
    return created


def profile_ttl_hours() -> int:
    from app.core.config import get_settings

    return get_settings().mood_current_ttl_hours


def get_owned_checkin(db: Session, user_id: str, checkin_id: str) -> MoodCheckin:
    checkin = db.get(MoodCheckin, checkin_id)
    if checkin is None or checkin.deleted_at is not None:
        raise HTTPException(status_code=404, detail="Mood check-in not found.")
    if checkin.user_id != user_id:
        raise HTTPException(status_code=403, detail="You can only edit your own mood.")
    return checkin


def update_checkin(
    db: Session,
    user: User,
    checkin_id: str,
    *,
    mood_code: str | None,
    original_response: str | None,
    caption: str | None,
) -> MoodCheckin:
    checkin = get_owned_checkin(db, user.id, checkin_id)
    if mood_code:
        category = db.scalar(select(MoodCategory).where(MoodCategory.code == mood_code))
        if category is None:
            raise HTTPException(status_code=422, detail="That mood option does not exist.")
        checkin.mood_category_id = category.id
    if original_response is not None:
        checkin.original_response = original_response
    if caption is not None:
        checkin.caption = caption.strip()[:280] or None
    db.commit()
    db.refresh(checkin)
    return checkin


def delete_checkin(db: Session, user: User, checkin_id: str) -> None:
    checkin = get_owned_checkin(db, user.id, checkin_id)
    checkin.deleted_at = datetime.now(timezone.utc)
    checkin.is_current = False
    db.commit()


def family_mood_rows(db: Session, family_id: str) -> list[MoodCheckin]:
    now = datetime.now(timezone.utc)
    rows = db.scalars(
        select(MoodCheckin)
        .where(
            MoodCheckin.family_circle_id == family_id,
            MoodCheckin.is_current.is_(True),
            MoodCheckin.confirmed.is_(True),
            MoodCheckin.deleted_at.is_(None),
            MoodCheckin.expires_at > now,
        )
        .order_by(MoodCheckin.updated_at.desc())
    ).all()
    latest: dict[str, MoodCheckin] = {}
    for row in rows:
        latest.setdefault(row.user_id, row)
    return list(latest.values())


def react_to_mood(
    db: Session,
    *,
    checkin: MoodCheckin,
    viewer_id: str,
    emoji: str,
    message: str | None,
) -> None:
    member = db.scalar(
        select(FamilyMember).where(
            FamilyMember.family_circle_id == checkin.family_circle_id,
            FamilyMember.user_id == viewer_id,
            FamilyMember.status == "active",
        )
    )
    if member is None:
        raise HTTPException(status_code=403, detail="You are not a member of this family circle.")
    if checkin.deleted_at is not None:
        raise HTTPException(status_code=404, detail="Mood check-in not found.")
    existing = db.scalar(
        select(MoodReaction).where(
            MoodReaction.mood_checkin_id == checkin.id,
            MoodReaction.user_id == viewer_id,
            MoodReaction.emoji == emoji,
        )
    )
    if existing:
        if message:
            existing.message = message.strip()[:280]
        else:
            db.delete(existing)
    else:
        db.add(
            MoodReaction(
                mood_checkin_id=checkin.id,
                user_id=viewer_id,
                emoji=emoji,
                message=(message or "").strip()[:280] or None,
            )
        )
        notify_mood_reaction(db, checkin, viewer_id, emoji, message)
    db.commit()


def history_rows(db: Session, user_id: str, limit: int = 100, offset: int = 0) -> list[MoodCheckin]:
    return db.scalars(
        select(MoodCheckin)
        .where(MoodCheckin.user_id == user_id, MoodCheckin.deleted_at.is_(None))
        .order_by(MoodCheckin.created_at.desc())
        .limit(min(limit, 200))
        .offset(offset)
    ).all()
