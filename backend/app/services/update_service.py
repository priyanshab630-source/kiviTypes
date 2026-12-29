from __future__ import annotations

from datetime import date, datetime, timezone

from fastapi import HTTPException
from sqlalchemy import delete, func, or_, select
from sqlalchemy.orm import Session

from app.core.time_utils import local_now
from app.models.models import (
    DailyUpdate,
    FamilyMember,
    MediaAsset,
    Reaction,
    SavedUpdate,
    UpdateMedia,
    User,
    UserProfile,
    VoiceTranscript,
)
from app.services.notification_service import notify_family_about_update
from app.services.presenters import reactions_for, update_out


def require_membership(db: Session, family_id: str, user_id: str) -> FamilyMember:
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


def _validate_assets(db: Session, user_id: str, family_id: str, asset_ids: list[str]) -> list[MediaAsset]:
    assets: list[MediaAsset] = []
    for asset_id in asset_ids:
        asset = db.get(MediaAsset, asset_id)
        if asset is None or asset.deleted_at is not None:
            raise HTTPException(status_code=404, detail="One of the selected media files was not found.")
        if asset.user_id != user_id:
            raise HTTPException(status_code=403, detail="You can only attach your own media.")
        if asset.family_circle_id and asset.family_circle_id != family_id:
            raise HTTPException(status_code=403, detail="That media belongs to a different family circle.")
        if asset.kind not in ("image", "video", "audio"):
            raise HTTPException(status_code=422, detail="Only photos, videos, and voice notes can be shared in My Day.")
        assets.append(asset)
    return assets


def create_update(
    db: Session,
    user: User,
    profile: UserProfile,
    *,
    family_id: str,
    title: str | None,
    text: str | None,
    update_date: date | None,
    category: str,
    media: list,
    ai_question: str | None,
    publish: bool,
) -> DailyUpdate:
    require_membership(db, family_id, user.id)
    text = (text or "").strip() or None
    title = (title or "").strip()[:140] or None
    if not text and not media:
        raise HTTPException(status_code=422, detail="Add a few words, a voice note, a photo, or a video before saving.")
    assets = _validate_assets(db, user.id, family_id, [m.asset_id for m in media])
    day = update_date or local_now(profile.timezone).date()
    now = datetime.now(timezone.utc)
    update = DailyUpdate(
        user_id=user.id,
        family_circle_id=family_id,
        title=title,
        text_content=text,
        update_date=day,
        category=category,
        ai_question=ai_question,
        status="published" if publish else "draft",
        published_at=now if publish else None,
    )
    db.add(update)
    db.flush()
    for position, (link, asset) in enumerate(zip(media, assets)):
        if asset.family_circle_id is None:
            asset.family_circle_id = family_id
        db.add(
            UpdateMedia(
                update_id=update.id,
                media_asset_id=asset.id,
                position=position,
                caption=(link.caption or "").strip()[:280] or None,
            )
        )
        transcript = db.scalar(
            select(VoiceTranscript).where(
                VoiceTranscript.media_asset_id == asset.id,
                VoiceTranscript.user_id == user.id,
                VoiceTranscript.update_id.is_(None),
            )
        )
        if transcript:
            transcript.update_id = update.id
    db.commit()
    db.refresh(update)
    if publish:
        notify_family_about_update(db, update)
        db.commit()
    return update


def get_update_for_viewer(db: Session, update_id: str, viewer_id: str) -> DailyUpdate:
    update = db.get(DailyUpdate, update_id)
    if update is None:
        raise HTTPException(status_code=404, detail="Memory not found.")
    require_membership(db, update.family_circle_id, viewer_id)
    if update.status != "published" and update.user_id != viewer_id:
        raise HTTPException(status_code=404, detail="Memory not found.")
    return update


def update_update(
    db: Session,
    user: User,
    update_id: str,
    *,
    title: str | None,
    text: str | None,
    update_date: date | None,
    category: str | None,
    media: list | None,
) -> DailyUpdate:
    update = db.get(DailyUpdate, update_id)
    if update is None:
        raise HTTPException(status_code=404, detail="Memory not found.")
    if update.user_id != user.id:
        raise HTTPException(status_code=403, detail="You can only edit your own daily update.")
    if title is not None:
        update.title = title.strip()[:140] or None
    if text is not None:
        update.text_content = text.strip() or None
    if update_date is not None:
        update.update_date = update_date
    if category is not None:
        update.category = category
    if media is not None:
        assets = _validate_assets(db, user.id, update.family_circle_id, [m.asset_id for m in media])
        db.execute(delete(UpdateMedia).where(UpdateMedia.update_id == update.id))
        db.flush()
        for position, (link, asset) in enumerate(zip(media, assets)):
            if asset.family_circle_id is None:
                asset.family_circle_id = update.family_circle_id
            db.add(
                UpdateMedia(
                    update_id=update.id,
                    media_asset_id=asset.id,
                    position=position,
                    caption=(link.caption or "").strip()[:280] or None,
                )
            )
    if not (update.text_content or "").strip() and not db.scalar(
        select(func.count()).select_from(UpdateMedia).where(UpdateMedia.update_id == update.id)
    ):
        raise HTTPException(status_code=422, detail="A daily update needs a few words or some media.")
    db.commit()
    db.refresh(update)
    return update


def publish_update(db: Session, user: User, update_id: str) -> DailyUpdate:
    update = get_update_for_viewer(db, update_id, user.id)
    if update.user_id != user.id:
        raise HTTPException(status_code=403, detail="Only the author can publish this update.")
    if update.status == "published":
        return update
    has_media = db.scalar(
        select(func.count()).select_from(UpdateMedia).where(UpdateMedia.update_id == update.id)
    )
    if not (update.text_content or "").strip() and not has_media:
        raise HTTPException(status_code=422, detail="Add a few words or some media before publishing.")
    update.status = "published"
    update.published_at = datetime.now(timezone.utc)
    notify_family_about_update(db, update)
    db.commit()
    db.refresh(update)
    return update


def delete_update(db: Session, user: User, update_id: str) -> None:
    update = db.get(DailyUpdate, update_id)
    if update is None:
        raise HTTPException(status_code=404, detail="Memory not found.")
    if update.user_id != user.id:
        raise HTTPException(status_code=403, detail="You can only delete your own daily update.")
    db.delete(update)
    db.commit()


def list_updates(
    db: Session,
    viewer_id: str,
    *,
    family_id: str,
    limit: int = 30,
    offset: int = 0,
    member_id: str | None = None,
    category: str | None = None,
    year: int | None = None,
    month: int | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    saved_only: bool = False,
    saved_scope: str = "me",
) -> tuple[list[DailyUpdate], int]:
    require_membership(db, family_id, viewer_id)
    conditions = [DailyUpdate.family_circle_id == family_id, DailyUpdate.status == "published"]
    if member_id:
        conditions.append(DailyUpdate.user_id == member_id)
    if category:
        conditions.append(DailyUpdate.category == category)
    if year:
        conditions.append(func.extract("year", DailyUpdate.update_date) == year)
    if month:
        conditions.append(func.extract("month", DailyUpdate.update_date) == month)
    if date_from:
        conditions.append(DailyUpdate.update_date >= date_from)
    if date_to:
        conditions.append(DailyUpdate.update_date <= date_to)
    if saved_only:
        if saved_scope == "me_or_author":
            saved_ids = select(SavedUpdate.update_id).where(
                or_(SavedUpdate.user_id == viewer_id, SavedUpdate.user_id == DailyUpdate.user_id)
            )
        else:
            saved_ids = select(SavedUpdate.update_id).where(SavedUpdate.user_id == viewer_id)
        conditions.append(DailyUpdate.id.in_(saved_ids))
    total = db.scalar(select(func.count()).select_from(DailyUpdate).where(*conditions)) or 0
    rows = db.scalars(
        select(DailyUpdate)
        .where(*conditions)
        .order_by(DailyUpdate.update_date.desc(), DailyUpdate.published_at.desc(), DailyUpdate.created_at.desc())
        .limit(min(max(limit, 1), 100))
        .offset(max(offset, 0))
    ).all()
    return rows, total


def toggle_save_update(db: Session, viewer_id: str, update_id: str) -> dict:
    update = get_update_for_viewer(db, update_id, viewer_id)
    if update.status != "published":
        raise HTTPException(status_code=409, detail="Publish this memory before saving it.")
    existing = db.scalar(
        select(SavedUpdate).where(SavedUpdate.user_id == viewer_id, SavedUpdate.update_id == update_id)
    )
    if existing is not None:
        db.delete(existing)
        saved = False
    else:
        db.add(SavedUpdate(user_id=viewer_id, update_id=update_id))
        saved = True
    db.commit()
    return {"saved": saved}


def toggle_reaction(db: Session, viewer_id: str, target_type: str, target_id: str, emoji: str) -> list[dict]:
    existing = db.scalar(
        select(Reaction).where(
            Reaction.user_id == viewer_id,
            Reaction.target_type == target_type,
            Reaction.target_id == target_id,
            Reaction.emoji == emoji,
        )
    )
    if existing:
        db.delete(existing)
    else:
        db.add(Reaction(user_id=viewer_id, target_type=target_type, target_id=target_id, emoji=emoji))
    db.commit()
    return reactions_for(db, target_type, target_id, viewer_id)


def react_to_update(db: Session, viewer_id: str, update_id: str, emoji: str) -> list[dict]:
    update = get_update_for_viewer(db, update_id, viewer_id)
    if update.status != "published":
        raise HTTPException(status_code=409, detail="Publish this memory before adding reactions.")
    return toggle_reaction(db, viewer_id, "update", update_id, emoji)


def serialized_update(db: Session, update: DailyUpdate, viewer_id: str) -> dict:
    return update_out(db, update, viewer_id)
