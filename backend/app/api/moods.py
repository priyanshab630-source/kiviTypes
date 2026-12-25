from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_profile
from app.core.time_utils import local_now
from app.db.seed import mood_map
from app.db.session import get_db
from app.models.models import (
    FamilyCircle,
    FamilyMember,
    MoodCategory,
    MoodCheckin,
    User,
    UserProfile,
)
from app.schemas.schemas import MoodCheckinIn, MoodInterpretIn, MoodReactIn, MoodUpdateIn
from app.services import mood_service
from app.services.ai_content import interpret_mood_explicit
from app.services.presenters import mood_category_out, mood_out, user_card

router = APIRouter(prefix="/api/moods", tags=["moods"])


@router.get("/categories")
def categories(db: Session = Depends(get_db)):
    rows = db.scalars(select(MoodCategory).order_by(MoodCategory.sort_order)).all()
    return {"items": [mood_category_out(row) for row in rows]}


@router.get("/current")
def current_moods(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    now = datetime.now(timezone.utc)
    rows = db.scalars(
        select(MoodCheckin)
        .where(
            MoodCheckin.user_id == user.id,
            MoodCheckin.is_current.is_(True),
            MoodCheckin.confirmed.is_(True),
            MoodCheckin.deleted_at.is_(None),
            MoodCheckin.expires_at > now,
        )
        .order_by(MoodCheckin.updated_at.desc())
    ).all()
    return {"items": [mood_out(db, row, user.id) for row in rows]}


@router.get("/family/{family_id}")
def family_moods(family_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    member = db.scalar(
        select(FamilyMember).where(
            FamilyMember.family_circle_id == family_id,
            FamilyMember.user_id == user.id,
            FamilyMember.status == "active",
        )
    )
    if member is None:
        raise HTTPException(status_code=403, detail="You are not a member of this family circle.")
    family = db.get(FamilyCircle, family_id)
    if family is None:
        raise HTTPException(status_code=404, detail="Family circle not found.")
    members = db.scalars(
        select(FamilyMember)
        .where(FamilyMember.family_circle_id == family_id, FamilyMember.status == "active")
        .order_by(FamilyMember.joined_at)
    ).all()
    current = mood_service.family_mood_rows(db, family_id)
    by_user = {row.user_id: row for row in current}
    items = [mood_out(db, row, user.id) for row in current]
    recent_cutoff = datetime.now(timezone.utc) - timedelta(hours=36)
    today_rows = db.scalars(
        select(MoodCheckin)
        .where(
            MoodCheckin.family_circle_id == family_id,
            MoodCheckin.confirmed.is_(True),
            MoodCheckin.deleted_at.is_(None),
            MoodCheckin.created_at >= recent_cutoff,
        )
        .order_by(MoodCheckin.created_at)
    ).all()
    today_by_user: dict[str, list[MoodCheckin]] = {}
    for row in today_rows:
        member_profile = db.get(UserProfile, row.user_id)
        local_day = local_now(member_profile.timezone if member_profile else None).date()
        if row.checkin_date == local_day:
            today_by_user.setdefault(row.user_id, []).append(row)
    cards = []
    for m in members:
        row = by_user.get(m.user_id)
        cards.append(
            {
                "user": user_card(db, m.user_id),
                "role": m.role,
                "mood": mood_out(db, row, user.id) if row else None,
                "today": [mood_out(db, item, user.id) for item in today_by_user.get(m.user_id, [])],
            }
        )
    return {"family_id": family_id, "family_name": family.name, "items": items, "members": cards}


@router.get("/questions")
def mood_questions(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    profile = get_profile(db, user.id)
    return {"items": mood_service.questions_payload(db, user, profile)}


@router.post("/interpret")
def interpret(payload: MoodInterpretIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    member = db.scalar(
        select(FamilyMember).where(
            FamilyMember.family_circle_id == payload.family_id,
            FamilyMember.user_id == user.id,
            FamilyMember.status == "active",
        )
    )
    if member is None:
        raise HTTPException(status_code=403, detail="You are not a member of this family circle.")
    cats = db.scalars(select(MoodCategory).order_by(MoodCategory.sort_order)).all()
    result = interpret_mood_explicit(payload.text, [mood_category_out(c) for c in cats])
    return {**result, "text": payload.text, "period": payload.period, "family_id": payload.family_id, "requires_confirmation": True}


@router.post("/check-in", status_code=status.HTTP_201_CREATED)
def check_in(payload: MoodCheckinIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    profile = get_profile(db, user.id)
    rows = mood_service.create_mood_checkins(
        db,
        user,
        profile,
        family_ids=payload.family_ids,
        mood_code=payload.mood_code,
        original_response=payload.original_response,
        caption=payload.caption,
        period=payload.period,
        checkin_date=payload.checkin_date,
    )
    return {"items": [mood_out(db, row, user.id) for row in rows]}


@router.put("/{checkin_id}")
def update_mood(checkin_id: str, payload: MoodUpdateIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    row = mood_service.update_checkin(
        db, user, checkin_id, mood_code=payload.mood_code, original_response=payload.original_response, caption=payload.caption
    )
    return mood_out(db, row, user.id)


@router.delete("/{checkin_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_mood(checkin_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    mood_service.delete_checkin(db, user, checkin_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/history")
def mood_history(
    limit: int = Query(default=60, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = mood_service.history_rows(db, user.id, limit=limit, offset=offset)
    items = []
    for row in rows:
        data = mood_out(db, row, user.id)
        family = db.get(FamilyCircle, row.family_circle_id)
        data["family_name"] = family.name if family else None
        items.append(data)
    return {"items": items}


@router.post("/{checkin_id}/react")
def react(checkin_id: str, payload: MoodReactIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    row = db.get(MoodCheckin, checkin_id)
    if row is None or row.deleted_at is not None:
        raise HTTPException(status_code=404, detail="Mood check-in not found.")
    mood_service.react_to_mood(db, checkin=row, viewer_id=user.id, emoji=payload.emoji, message=payload.message)
    db.refresh(row)
    return mood_out(db, row, user.id)
