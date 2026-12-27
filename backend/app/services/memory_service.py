from __future__ import annotations

import calendar
from datetime import date, datetime, timezone

from fastapi import HTTPException
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.core.time_utils import local_now
from app.models.models import (
    Birthday,
    DailyUpdate,
    FamilyCircle,
    FamilyMember,
    MediaAsset,
    MemoryCaption,
    MemoryScene,
    MemoryVideo,
    MonthlyMemory,
    UpdateMedia,
    User,
    UserProfile,
    VoiceTranscript,
)
from app.services.ai_content import generate_memory_content, generate_monthly_summary, generate_story_plan
from app.services.notification_service import notify_video_ready
from app.services.presenters import update_out, video_out


def require_owner(db: Session, update_id: str, user_id: str) -> DailyUpdate:
    update = db.get(DailyUpdate, update_id)
    if update is None:
        raise HTTPException(status_code=404, detail="Memory not found.")
    if update.user_id != user_id:
        raise HTTPException(status_code=403, detail="Only the author can create a memory video for this update.")
    return update


def latest_video(db: Session, update_id: str) -> MemoryVideo | None:
    return db.scalar(
        select(MemoryVideo).where(MemoryVideo.update_id == update_id).order_by(MemoryVideo.created_at.desc())
    )


def _media_rows(db: Session, update_id: str) -> list[tuple[UpdateMedia, MediaAsset]]:
    rows = db.execute(
        select(UpdateMedia, MediaAsset)
        .join(MediaAsset, MediaAsset.id == UpdateMedia.media_asset_id)
        .where(UpdateMedia.update_id == update_id)
        .order_by(UpdateMedia.position)
    ).all()
    return [(link, asset) for link, asset in rows]


def _transcript_texts(db: Session, update_id: str, asset_ids: list[str]) -> list[str]:
    conditions = [VoiceTranscript.update_id == update_id]
    if asset_ids:
        conditions.append(VoiceTranscript.media_asset_id.in_(asset_ids))
    rows = db.scalars(select(VoiceTranscript).where(VoiceTranscript.update_id == update_id)).all()
    texts: list[str] = []
    for row in rows:
        text = (row.edited_transcript or row.transcript or "").strip()
        if text:
            texts.append(text)
    return texts


def generate_memory(db: Session, user: User, update_id: str, reel_style: str = "photo", voiceover: bool = False) -> MemoryVideo:
    update = require_owner(db, update_id, user.id)
    profile = db.get(UserProfile, user.id)
    media_rows = _media_rows(db, update.id)
    assets = [asset for _, asset in media_rows]
    transcripts = _transcript_texts(db, update.id, [a.id for a in assets])
    common = dict(
        author_name=profile.display_name if profile else "Family member",
        update_title=update.title,
        update_text=update.text_content,
        transcripts=transcripts,
        media=[{"kind": a.kind, "filename": a.original_filename} for a in assets],
        language=profile.preferred_language if profile else "en-IN",
    )
    if reel_style == "storybook":
        content = generate_story_plan(**common)
    else:
        content = generate_memory_content(**common)
        content["scenes"] = []
    latest = latest_video(db, update.id)
    if latest is None or latest.approved_at is not None:
        video = MemoryVideo(
            update_id=update.id,
            family_circle_id=update.family_circle_id,
            user_id=user.id,
            status="draft",
            reel_style=reel_style,
        )
        db.add(video)
        db.flush()
    else:
        video = latest
        video.status = "draft"
        video.storage_key = None
        video.duration_seconds = None
        video.error_message = None
        video.approved_at = None
        video.reel_style = reel_style
    video.render_attempts = 0
    video.voiceover_enabled = bool(voiceover)
    video.title = content["title"]
    video.narrative = content["narrative"]
    video.opening_text = content["opening_text"]
    video.closing_text = content["closing_text"]

    db.execute(delete(MemoryCaption).where(MemoryCaption.update_id == update.id))
    db.execute(delete(MemoryScene).where(MemoryScene.memory_video_id == video.id))
    if reel_style == "storybook":
        for position, scene in enumerate(content.get("scenes", [])[:5]):
            db.add(
                MemoryScene(
                    memory_video_id=video.id,
                    position=position,
                    visual_description=str(scene["visual"])[:1000],
                    caption=str(scene.get("caption") or "")[:280] or None,
                    duration_seconds=float(scene.get("duration") or 4.0),
                )
            )
            if str(scene.get("caption") or "").strip():
                db.add(
                    MemoryCaption(
                        update_id=update.id,
                        memory_video_id=video.id,
                        position=position,
                        text=str(scene["caption"]).strip()[:180],
                    )
                )
    else:
        captions = content["captions"]
        if assets:
            captions = (captions + [""] * len(assets))[: len(assets)]
            for position, caption in enumerate(captions):
                if caption.strip():
                    db.add(
                        MemoryCaption(
                            update_id=update.id,
                            memory_video_id=video.id,
                            position=position,
                            text=caption.strip()[:180],
                        )
                    )
        else:
            lines = [line.strip() for line in captions if line.strip()][:4]
            if not lines:
                lines = [content["narrative"][:180]]
            for position, line in enumerate(lines):
                db.add(
                    MemoryCaption(
                        update_id=update.id,
                        memory_video_id=video.id,
                        position=position,
                        text=line[:180],
                    )
                )
    update.memory_narrative = content["narrative"]
    if not update.title:
        update.title = content["title"]
    db.commit()
    db.refresh(video)
    return video


def queue_video(db: Session, user: User, update_id: str, reel_style: str = "photo", voiceover: bool = False) -> MemoryVideo:
    update = require_owner(db, update_id, user.id)
    latest = latest_video(db, update.id)
    if latest is None or latest.approved_at is not None:
        latest = generate_memory(db, user, update.id, reel_style, voiceover)
    elif latest.reel_style != reel_style:
        latest = generate_memory(db, user, update.id, reel_style, voiceover)
    if bool(latest.voiceover_enabled) != bool(voiceover):
        latest.voiceover_enabled = bool(voiceover)
        latest.status = "draft"
        latest.storage_key = None
        latest.duration_seconds = None
        latest.approved_at = None
        db.commit()
    if latest.status in ("queued", "generating"):
        return latest
    if latest.status == "ready" and latest.approved_at is None:
        return latest
    scenes_count = db.scalar(select(func.count()).select_from(MemoryScene).where(MemoryScene.memory_video_id == latest.id)) or 0
    if not latest.title or not latest.narrative or (reel_style == "storybook" and scenes_count == 0):
        latest = generate_memory(db, user, update.id, reel_style, voiceover)
    latest.status = "queued"
    latest.error_message = None
    latest.render_attempts = 0
    db.commit()
    db.refresh(latest)
    return latest


def approve_video(db: Session, user: User, video_id: str) -> MemoryVideo:
    video = db.get(MemoryVideo, video_id)
    if video is None:
        raise HTTPException(status_code=404, detail="Memory video not found.")
    if video.user_id != user.id:
        raise HTTPException(status_code=403, detail="Only the author can approve this memory video.")
    if video.status != "ready" or not video.storage_key:
        raise HTTPException(status_code=409, detail="The video is not ready yet.")
    if video.approved_at is None:
        video.approved_at = datetime.now(timezone.utc)
        notify_video_ready(db, video)
    db.commit()
    db.refresh(video)
    return video


def get_video_for_viewer(db: Session, video_id: str, viewer_id: str) -> MemoryVideo:
    video = db.get(MemoryVideo, video_id)
    if video is None:
        raise HTTPException(status_code=404, detail="Memory video not found.")
    member = db.scalar(
        select(FamilyMember).where(
            FamilyMember.family_circle_id == video.family_circle_id,
            FamilyMember.user_id == viewer_id,
            FamilyMember.status == "active",
        )
    )
    if member is None:
        raise HTTPException(status_code=403, detail="You are not a member of this family circle.")
    if video.user_id != viewer_id and video.approved_at is None:
        raise HTTPException(status_code=404, detail="Memory video not found.")
    return video


def update_video_details(db: Session, user: User, video_id: str, payload) -> MemoryVideo:
    video = db.get(MemoryVideo, video_id)
    if video is None:
        raise HTTPException(status_code=404, detail="Memory video not found.")
    if video.user_id != user.id:
        raise HTTPException(status_code=403, detail="Only the author can edit this memory video.")
    if video.approved_at is not None:
        raise HTTPException(status_code=409, detail="An approved memory video cannot be edited. Generate a new version instead.")
    if payload.title is not None:
        video.title = payload.title.strip()[:140] or video.title
    if payload.opening_text is not None:
        video.opening_text = payload.opening_text.strip()[:280]
    if payload.closing_text is not None:
        video.closing_text = payload.closing_text.strip()[:280]
    if payload.narrative is not None:
        video.narrative = payload.narrative.strip()
    if getattr(payload, "reel_style", None) is not None:
        video.reel_style = payload.reel_style
    if payload.captions:
        db.execute(delete(MemoryCaption).where(MemoryCaption.update_id == video.update_id))
        for position, text in enumerate(payload.captions[:12]):
            if text.strip():
                db.add(
                    MemoryCaption(
                        update_id=video.update_id,
                        memory_video_id=video.id,
                        position=position,
                        text=text.strip()[:180],
                    )
                )
    if video.status == "ready":
        video.status = "draft"
        video.storage_key = None
        video.duration_seconds = None
    db.commit()
    db.refresh(video)
    return video


def list_memories(db: Session, viewer_id: str, **filters) -> tuple[list[DailyUpdate], int]:
    from app.services.update_service import list_updates

    return list_updates(db, viewer_id, **filters)


def monthly_summary(db: Session, viewer: User, profile: UserProfile, family: FamilyCircle, year: int, month: int) -> MonthlyMemory:
    member = db.scalar(
        select(FamilyMember).where(
            FamilyMember.family_circle_id == family.id,
            FamilyMember.user_id == viewer.id,
            FamilyMember.status == "active",
        )
    )
    if member is None:
        raise HTTPException(status_code=403, detail="You are not a member of this family circle.")
    if month < 1 or month > 12 or year < 2000 or year > 2100:
        raise HTTPException(status_code=422, detail="Enter a valid month and year.")
    existing = db.scalar(
        select(MonthlyMemory).where(
            MonthlyMemory.family_circle_id == family.id,
            MonthlyMemory.year == year,
            MonthlyMemory.month == month,
        )
    )
    if existing:
        return existing
    start = date(year, month, 1)
    last_day = calendar.monthrange(year, month)[1]
    end = date(year, month, last_day)
    updates = db.scalars(
        select(DailyUpdate).where(
            DailyUpdate.family_circle_id == family.id,
            DailyUpdate.status == "published",
            DailyUpdate.update_date >= start,
            DailyUpdate.update_date <= end,
        )
    ).all()
    update_ids = [u.id for u in updates]
    photos = videos = voice_notes = 0
    if update_ids:
        media_rows = db.execute(
            select(MediaAsset.kind, func.count())
            .join(UpdateMedia, UpdateMedia.media_asset_id == MediaAsset.id)
            .where(UpdateMedia.update_id.in_(update_ids))
            .group_by(MediaAsset.kind)
        ).all()
        counts = {kind: count for kind, count in media_rows}
        photos = counts.get("image", 0)
        videos = counts.get("video", 0)
        voice_notes = counts.get("audio", 0)
    approved_videos = 0
    if update_ids:
        approved_videos = db.scalar(
            select(func.count()).select_from(MemoryVideo).where(
                MemoryVideo.update_id.in_(update_ids), MemoryVideo.approved_at.is_not(None)
            )
        ) or 0
    celebrations = sum(1 for u in updates if u.category in ("celebration", "birthday", "festival"))
    birthdays = db.scalars(
        select(Birthday).where(Birthday.family_circle_id == family.id)
    ).all()
    birthdays_in_month = sum(1 for b in birthdays if b.birthday.month == month)
    stats = {
        "moments": len(updates),
        "participating_members": len({u.user_id for u in updates}),
        "photographs": photos,
        "videos": videos,
        "voice_stories": voice_notes,
        "memory_videos": approved_videos,
        "celebrations": celebrations,
        "birthdays": birthdays_in_month,
    }
    month_name = calendar.month_name[month]
    snippets = []
    for u in sorted(updates, key=lambda x: x.update_date):
        snippet = (u.title or "").strip()
        if u.text_content:
            snippet = f"{snippet}: {u.text_content[:160]}" if snippet else u.text_content[:160]
        if snippet:
            snippets.append(snippet)
    if stats["moments"] == 0:
        title = f"Our {month_name} together"
        summary = (
            f"{month_name} {year} is still waiting for its first little moment. "
            "When your family shares a note, photo, voice note, or video, it will appear here."
        )
        generated_by = "system"
    else:
        result = generate_monthly_summary(
            family_name=family.name,
            year=year,
            month=month,
            month_name=month_name,
            stats=stats,
            snippets=snippets,
            language=profile.preferred_language,
        )
        title = result["title"]
        summary = result["summary"]
        generated_by = "sarvam"
    record = MonthlyMemory(
        family_circle_id=family.id,
        year=year,
        month=month,
        title=title,
        summary_text=summary,
        stats=stats,
        generated_by=generated_by,
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


def serialize_update(db: Session, update: DailyUpdate, viewer_id: str) -> dict:
    return update_out(db, update, viewer_id)


def serialize_video(db: Session, video: MemoryVideo, viewer_id: str) -> dict:
    return video_out(db, video, viewer_id)
