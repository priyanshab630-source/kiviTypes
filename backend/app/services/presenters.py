from __future__ import annotations

from datetime import date, datetime, timezone
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.time_utils import age_on_next_birthday, days_until_birthday, next_birthday
from app.integrations.storage import get_storage
from app.models.models import (
    Birthday,
    BirthdayWish,
    DailyUpdate,
    DubbingJob,
    FamilyAnswer,
    FamilyCircle,
    FamilyMember,
    FamilyQuestion,
    MediaAsset,
    MemoryCaption,
    MemoryScene,
    MemoryVideo,
    MonthlyMemory,
    MoodCategory,
    MoodCheckin,
    MoodReaction,
    Notification,
    Reaction,
    SavedUpdate,
    UpdateMedia,
    User,
    UserProfile,
    VoiceTranscript,
)

storage = get_storage()


def signed_asset_url(asset: MediaAsset | None) -> str | None:
    if asset is None or asset.deleted_at is not None:
        return None
    try:
        return storage.signed_url(asset.storage_key)
    except Exception:
        return None


def user_card(db: Session, user_id: str) -> dict[str, Any]:
    user = db.get(User, user_id)
    profile = db.get(UserProfile, user_id)
    avatar = db.get(MediaAsset, profile.avatar_asset_id) if profile and profile.avatar_asset_id else None
    return {
        "id": user_id,
        "display_name": profile.display_name if profile else (user.email.split("@")[0] if user else "Family member"),
        "avatar_url": signed_asset_url(avatar),
        "preferred_language": profile.preferred_language if profile else "en-IN",
    }


def user_me(db: Session, user: User) -> dict[str, Any]:
    profile = db.get(UserProfile, user.id)
    card = user_card(db, user.id)
    families = db.scalars(
        select(FamilyMember.family_circle_id).where(
            FamilyMember.user_id == user.id, FamilyMember.status == "active"
        )
    ).all()
    return {
        **card,
        "email": user.email,
        "timezone": profile.timezone if profile else "Asia/Kolkata",
        "birthday": profile.birthday.isoformat() if profile and profile.birthday else None,
        "bio": profile.bio if profile else None,
        "mood_reminders_enabled": profile.mood_reminders_enabled if profile else True,
        "reminder_periods": profile.reminder_periods if profile else ["morning", "afternoon", "evening"],
        "onboarded": bool(profile and profile.onboarded_at),
        "has_family": bool(families),
        "created_at": user.created_at.isoformat() if user.created_at else None,
    }


def family_out(db: Session, family: FamilyCircle, user_id: str) -> dict[str, Any]:
    member = db.scalar(
        select(FamilyMember).where(
            FamilyMember.family_circle_id == family.id,
            FamilyMember.user_id == user_id,
            FamilyMember.status == "active",
        )
    )
    count = db.scalar(
        select(func.count()).select_from(FamilyMember).where(
            FamilyMember.family_circle_id == family.id, FamilyMember.status == "active"
        )
    )
    return {
        "id": family.id,
        "name": family.name,
        "description": family.description,
        "role": member.role if member else "member",
        "member_count": count or 0,
        "created_at": family.created_at.isoformat() if family.created_at else None,
    }


def member_out(db: Session, member: FamilyMember) -> dict[str, Any]:
    card = user_card(db, member.user_id)
    profile = db.get(UserProfile, member.user_id)
    return {
        **card,
        "role": member.role,
        "status": member.status,
        "joined_at": member.joined_at.isoformat() if member.joined_at else None,
        "birthday": profile.birthday.isoformat() if profile and profile.birthday else None,
        "bio": profile.bio if profile else None,
    }


def invitation_out(invitation, family: FamilyCircle) -> dict[str, Any]:
    return {
        "id": invitation.id,
        "family_id": family.id,
        "family_name": family.name,
        "code": invitation.code,
        "join_code": invitation.join_code,
        "link": f"/join/{invitation.code}",
        "invited_email": invitation.invited_email,
        "role": invitation.role,
        "expires_at": invitation.expires_at.isoformat() if invitation.expires_at else None,
        "accepted_at": invitation.accepted_at.isoformat() if invitation.accepted_at else None,
        "revoked_at": invitation.revoked_at.isoformat() if invitation.revoked_at else None,
    }


def mood_category_out(category: MoodCategory) -> dict[str, Any]:
    return {
        "id": category.id,
        "code": category.code,
        "label": category.label,
        "label_hi": category.label_hi,
        "emoji": category.emoji,
        "color": category.color,
    }


def mood_reactions_for(db: Session, checkin_id: str, viewer_id: str, owner_id: str) -> list[dict[str, Any]]:
    rows = db.scalars(select(MoodReaction).where(MoodReaction.mood_checkin_id == checkin_id)).all()
    grouped: dict[str, dict[str, Any]] = {}
    for row in rows:
        entry = grouped.setdefault(row.emoji, {"emoji": row.emoji, "count": 0, "reacted_by_me": False, "messages": []})
        entry["count"] += 1
        if row.user_id == viewer_id:
            entry["reacted_by_me"] = True
        if viewer_id == owner_id and row.message:
            entry["messages"].append({"from": user_card(db, row.user_id)["display_name"], "message": row.message})
    return list(grouped.values())


def mood_out(db: Session, checkin: MoodCheckin, viewer_id: str) -> dict[str, Any]:
    category = db.get(MoodCategory, checkin.mood_category_id)
    now = datetime.now(timezone.utc)
    return {
        "id": checkin.id,
        "user": user_card(db, checkin.user_id),
        "family_id": checkin.family_circle_id,
        "mood": mood_category_out(category) if category else None,
        "original_response": checkin.original_response if checkin.user_id == viewer_id else None,
        "caption": checkin.caption,
        "period": checkin.period,
        "checkin_date": checkin.checkin_date.isoformat() if checkin.checkin_date else None,
        "is_current": bool(checkin.is_current and checkin.expires_at > now and checkin.deleted_at is None),
        "confirmed": checkin.confirmed,
        "expires_at": checkin.expires_at.isoformat() if checkin.expires_at else None,
        "created_at": checkin.created_at.isoformat() if checkin.created_at else None,
        "updated_at": checkin.updated_at.isoformat() if checkin.updated_at else None,
        "is_mine": checkin.user_id == viewer_id,
        "reactions": mood_reactions_for(db, checkin.id, viewer_id, checkin.user_id),
    }


def transcript_out(transcript: VoiceTranscript, owner: bool) -> dict[str, Any]:
    return {
        "id": transcript.id,
        "media_asset_id": transcript.media_asset_id,
        "transcript": transcript.transcript if owner else (transcript.edited_transcript or transcript.transcript),
        "edited_transcript": transcript.edited_transcript,
        "language_code": transcript.language_code,
        "status": transcript.status,
        "created_at": transcript.created_at.isoformat() if transcript.created_at else None,
    }


def update_media_out(db: Session, link: UpdateMedia, viewer_id: str, owner: bool) -> dict[str, Any]:
    asset = db.get(MediaAsset, link.media_asset_id)
    transcript = db.scalar(select(VoiceTranscript).where(VoiceTranscript.media_asset_id == link.media_asset_id))
    return {
        "id": link.id,
        "asset_id": link.media_asset_id,
        "kind": asset.kind if asset else "file",
        "content_type": asset.content_type if asset else None,
        "url": signed_asset_url(asset),
        "filename": asset.original_filename if asset else None,
        "width": asset.width if asset else None,
        "height": asset.height if asset else None,
        "duration_seconds": asset.duration_seconds if asset else None,
        "caption": link.caption,
        "position": link.position,
        "transcript": transcript_out(transcript, owner) if transcript else None,
    }


def reactions_for(db: Session, target_type: str, target_id: str, viewer_id: str) -> list[dict[str, Any]]:
    rows = db.scalars(
        select(Reaction).where(Reaction.target_type == target_type, Reaction.target_id == target_id)
    ).all()
    grouped: dict[str, dict[str, Any]] = {}
    for row in rows:
        entry = grouped.setdefault(row.emoji, {"emoji": row.emoji, "count": 0, "reacted_by_me": False})
        entry["count"] += 1
        if row.user_id == viewer_id:
            entry["reacted_by_me"] = True
    return list(grouped.values())


def video_out(db: Session, video: MemoryVideo, viewer_id: str | None = None, include_unapproved: bool = False) -> dict[str, Any]:
    url = None
    if video.storage_key:
        try:
            url = storage.signed_url(video.storage_key)
        except Exception:
            url = None
    narration_url = None
    if getattr(video, "narration_storage_key", None):
        try:
            narration_url = storage.signed_url(video.narration_storage_key)
        except Exception:
            narration_url = None
    captions = db.scalars(
        select(MemoryCaption).where(MemoryCaption.update_id == video.update_id).order_by(MemoryCaption.position)
    ).all()
    scenes = db.scalars(
        select(MemoryScene).where(MemoryScene.memory_video_id == video.id).order_by(MemoryScene.position)
    ).all()
    return {
        "id": video.id,
        "update_id": video.update_id,
        "family_id": video.family_circle_id,
        "status": video.status,
        "reel_style": getattr(video, "reel_style", "photo") or "photo",
        "voiceover_enabled": bool(getattr(video, "voiceover_enabled", False)),
        "narration_url": narration_url,
        "narration_language": getattr(video, "narration_language", None),
        "video_url": url,
        "duration_seconds": video.duration_seconds,
        "title": video.title,
        "narrative": video.narrative,
        "opening_text": video.opening_text,
        "closing_text": video.closing_text,
        "error_message": video.error_message,
        "approved_at": video.approved_at.isoformat() if video.approved_at else None,
        "is_approved": video.approved_at is not None,
        "created_at": video.created_at.isoformat() if video.created_at else None,
        "updated_at": video.updated_at.isoformat() if video.updated_at else None,
        "captions": [{"position": c.position, "text": c.text} for c in captions],
        "scenes": [
            {
                "position": sc.position,
                "visual": sc.visual_description,
                "caption": sc.caption,
                "duration": sc.duration_seconds,
            }
            for sc in scenes
        ],
        "can_edit": viewer_id == video.user_id,
    }


def update_out(db: Session, update: DailyUpdate, viewer_id: str) -> dict[str, Any]:
    owner = update.user_id == viewer_id
    links = db.scalars(select(UpdateMedia).where(UpdateMedia.update_id == update.id).order_by(UpdateMedia.position)).all()
    video = db.scalar(
        select(MemoryVideo).where(MemoryVideo.update_id == update.id).order_by(MemoryVideo.created_at.desc())
    )
    include_unapproved = owner
    is_saved = db.scalar(
        select(SavedUpdate.id).where(SavedUpdate.user_id == viewer_id, SavedUpdate.update_id == update.id)
    ) is not None
    video_data = None
    if video and (video.approved_at is not None or include_unapproved or update.status == "published"):
        video_data = video_out(db, video, viewer_id, include_unapproved)
    return {
        "id": update.id,
        "family_id": update.family_circle_id,
        "author": user_card(db, update.user_id),
        "title": update.title,
        "text": update.text_content,
        "update_date": update.update_date.isoformat() if update.update_date else None,
        "category": update.category,
        "status": update.status,
        "ai_question": update.ai_question,
        "memory_narrative": update.memory_narrative,
        "media": [update_media_out(db, link, viewer_id, owner) for link in links],
        "video": video_data,
        "reactions": reactions_for(db, "update", update.id, viewer_id),
        "is_mine": owner,
        "is_saved": is_saved,
        "created_at": update.created_at.isoformat() if update.created_at else None,
        "updated_at": update.updated_at.isoformat() if update.updated_at else None,
        "published_at": update.published_at.isoformat() if update.published_at else None,
    }


def question_out(db: Session, question: FamilyQuestion, viewer_id: str) -> dict[str, Any]:
    answers = db.scalars(select(FamilyAnswer).where(FamilyAnswer.question_id == question.id).order_by(FamilyAnswer.created_at)).all()
    return {
        "id": question.id,
        "family_id": question.family_circle_id,
        "question": question.question_text,
        "week_start": question.week_start.isoformat(),
        "generated_by": question.generated_by,
        "answers": [
            {
                "id": a.id,
                "user": user_card(db, a.user_id),
                "text": a.answer_text,
                "language_code": a.language_code,
                "is_mine": a.user_id == viewer_id,
                "created_at": a.created_at.isoformat() if a.created_at else None,
            }
            for a in answers
        ],
    }


def monthly_out(month: MonthlyMemory) -> dict[str, Any]:
    return {
        "id": month.id,
        "family_id": month.family_circle_id,
        "year": month.year,
        "month": month.month,
        "title": month.title,
        "summary": month.summary_text,
        "stats": month.stats or {},
        "generated_by": month.generated_by,
        "created_at": month.created_at.isoformat() if month.created_at else None,
    }


def birthday_out(db: Session, birthday: Birthday, viewer_id: str) -> dict[str, Any]:
    profile = db.get(UserProfile, birthday.user_id)
    today = datetime.now(timezone.utc).date()
    wishes = db.scalars(select(BirthdayWish).where(BirthdayWish.birthday_id == birthday.id).order_by(BirthdayWish.created_at)).all()
    nxt = next_birthday(birthday.birthday, today)
    return {
        "id": birthday.id,
        "family_id": birthday.family_circle_id,
        "user": user_card(db, birthday.user_id),
        "birthday": birthday.birthday.isoformat(),
        "next_birthday": nxt.isoformat(),
        "days_until": days_until_birthday(birthday.birthday, today),
        "turning_age": age_on_next_birthday(birthday.birthday, today),
        "is_today": nxt == today,
        "note": birthday.note,
        "wishes": [
            {
                "id": w.id,
                "user": user_card(db, w.user_id),
                "message": w.message,
                "is_mine": w.user_id == viewer_id,
                "created_at": w.created_at.isoformat() if w.created_at else None,
            }
            for w in wishes
        ],
        "can_edit": birthday.user_id == viewer_id,
    }


def notification_out(n: Notification) -> dict[str, Any]:
    return {
        "id": n.id,
        "family_id": n.family_circle_id,
        "kind": n.kind,
        "title": n.title,
        "body": n.body,
        "action_url": n.action_url,
        "is_read": n.is_read,
        "created_at": n.created_at.isoformat() if n.created_at else None,
        "read_at": n.read_at.isoformat() if n.read_at else None,
    }


def media_out(asset: MediaAsset) -> dict[str, Any]:
    return {
        "id": asset.id,
        "kind": asset.kind,
        "filename": asset.original_filename,
        "content_type": asset.content_type,
        "size_bytes": asset.size_bytes,
        "width": asset.width,
        "height": asset.height,
        "duration_seconds": asset.duration_seconds,
        "url": signed_asset_url(asset),
        "created_at": asset.created_at.isoformat() if asset.created_at else None,
    }


def dubbing_out(job: DubbingJob) -> dict[str, Any]:
    return {
        "id": job.id,
        "memory_video_id": job.memory_video_id,
        "provider_job_id": job.provider_job_id,
        "status": job.status,
        "progress": job.progress,
        "target_languages": job.target_languages or [],
        "exports": job.exports or [],
        "error_message": job.error_message,
        "created_at": job.created_at.isoformat() if job.created_at else None,
        "updated_at": job.updated_at.isoformat() if job.updated_at else None,
    }
