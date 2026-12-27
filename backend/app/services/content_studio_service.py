from __future__ import annotations

from datetime import datetime, timezone

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.integrations.content_studio import ContentStudioError, create_dubbing_job, get_dubbing_status
from app.integrations.sarvam import SarvamError, get_sarvam
from app.integrations.storage import get_storage
from app.integrations.video import add_narration_to_video
from app.models.models import DubbingJob, MemoryVideo, User, UserProfile

storage = get_storage()


def _owned_video(db: Session, user: User, video_id: str) -> MemoryVideo:
    video = db.get(MemoryVideo, video_id)
    if video is None:
        raise HTTPException(status_code=404, detail="Memory reel not found.")
    if video.user_id != user.id:
        raise HTTPException(status_code=403, detail="Only the author can add voiceover or dubbing.")
    if video.status != "ready" or not video.storage_key:
        raise HTTPException(status_code=409, detail="Generate the reel first.")
    return video


def add_voiceover(db: Session, user: User, video_id: str, language_code: str | None = None) -> MemoryVideo:
    video = _owned_video(db, user, video_id)
    profile = db.get(UserProfile, user.id)
    language = language_code or (profile.preferred_language if profile else "en-IN") or "en-IN"
    text = (video.narrative or "").strip()
    if not text:
        raise HTTPException(status_code=422, detail="This reel has no narrative to narrate.")
    try:
        audio = get_sarvam().tts(text, language)
        video_bytes = storage.read(video.storage_key)
        narrated = add_narration_to_video(video_bytes, audio)
    except SarvamError as exc:
        raise HTTPException(status_code=502, detail=f"Bulbul could not create the voiceover: {exc}") from exc
    key = f"families/{video.family_circle_id}/memories/{video.id}/memory.mp4"
    narration_key = f"families/{video.family_circle_id}/memories/{video.id}/narration.mp3"
    storage.save(key, narrated, "video/mp4")
    storage.save(narration_key, audio, "audio/mpeg")
    video.storage_key = key
    video.narration_storage_key = narration_key
    video.narration_language = language
    video.voiceover_enabled = True
    video.approved_at = None
    db.commit()
    db.refresh(video)
    return video


def start_dubbing(db: Session, user: User, video_id: str, target_languages: list[str]) -> DubbingJob:
    video = _owned_video(db, user, video_id)
    if not video.narration_storage_key:
        raise HTTPException(status_code=409, detail="Add an AI voiceover first. Content Studio dubbing needs speech in the reel.")
    profile = db.get(UserProfile, user.id)
    source_language = video.narration_language or (profile.preferred_language if profile else "en-IN") or "en-IN"
    targets = [lang for lang in dict.fromkeys(target_languages) if lang]
    if not targets:
        raise HTTPException(status_code=422, detail="Choose at least one target language.")
    try:
        provider_job_id = create_dubbing_job(
            storage.read(video.storage_key),
            source_language=source_language,
            target_languages=targets,
            job_name=video.title or "DOR reel",
        )
    except ContentStudioError as exc:
        raise HTTPException(status_code=502, detail=f"Content Studio could not start dubbing: {exc}") from exc
    job = DubbingJob(
        memory_video_id=video.id,
        user_id=user.id,
        provider_job_id=provider_job_id,
        status="queued",
        progress=0,
        target_languages=targets,
        exports=[],
    )
    db.add(job)
    db.commit()
    db.refresh(job)
    return job


def refresh_dubbing(db: Session, user: User, job_id: str) -> DubbingJob:
    job = db.get(DubbingJob, job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Dubbing job not found.")
    if job.user_id != user.id:
        raise HTTPException(status_code=403, detail="Only the author can view this dubbing job.")
    try:
        data = get_dubbing_status(job.provider_job_id)
    except ContentStudioError as exc:
        raise HTTPException(status_code=502, detail=f"Content Studio status failed: {exc}") from exc
    job.status = str(data.get("status") or job.status)[:30]
    job.progress = int(data.get("progress") or 0)
    job.exports = data.get("exports") or []
    job.error_message = data.get("error_message")
    job.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(job)
    return job
