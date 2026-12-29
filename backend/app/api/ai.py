from __future__ import annotations

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, Query, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from app.api.deps import get_current_user, get_profile
from app.core.config import get_settings
from app.db.session import get_db
from app.integrations.sarvam import get_sarvam
from app.models.models import FamilyMember, Translation, User
from app.schemas.schemas import (
    DubIn,
    MemoryGenerateIn,
    SpeakIn,
    TranscriptUpdateIn,
    TranslateIn,
    VideoCaptionsIn,
    VideoGenerateIn,
    VoiceoverIn,
)
from app.services import content_studio_service, media_service, memory_service, transcription_service, update_service
from app.services.ai_content import generate_daily_prompt
from app.services.presenters import dubbing_out, media_out, signed_asset_url, transcript_out, video_out
from app.utils.media import probe_duration
from app.workers.video_worker import process_video_job

router = APIRouter(prefix="/api/ai", tags=["ai"])
settings = get_settings()


@router.post("/transcribe")
async def transcribe(
    file: UploadFile | None = File(default=None),
    media_id: str | None = Form(default=None),
    language_code: str = Form(default="unknown"),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if media_id:
        asset = media_service.get_owned_asset(db, user.id, media_id)
    elif file is not None:
        limit = settings.max_upload_mb * 1024 * 1024
        data = await file.read(limit + 1)
        if len(data) > limit:
            raise HTTPException(status_code=413, detail=f"Files can be up to {settings.max_upload_mb} MB.")
        asset = media_service.save_media(
            db, user, data=data, filename=file.filename or "voice-note", content_type=file.content_type, kind=None
        )
    else:
        raise HTTPException(status_code=422, detail="Send a voice note file or a media_id to transcribe.")
    transcript = await run_in_threadpool(transcription_service.transcribe_asset, db, user, asset, language_code or "unknown")
    return {"transcript": transcript_out(transcript, True), "media": media_out(asset)}


@router.put("/transcripts/{transcript_id}")
def edit_transcript(transcript_id: str, payload: TranscriptUpdateIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    row = transcription_service.update_transcript(db, user, transcript_id, transcript_text=payload.transcript, approve=payload.approve)
    return transcript_out(row, True)


@router.post("/import-document")
async def import_document(
    file: UploadFile = File(...),
    language: str = Form("en-IN"),
    user: User = Depends(get_current_user),
):
    """Parse a diary page, letter or PDF into story text with Sarvam Document AI."""
    data = await file.read(settings.max_upload_mb * 1024 * 1024 + 1)
    if not data:
        raise HTTPException(status_code=422, detail="The document is empty.")
    if len(data) > settings.max_upload_mb * 1024 * 1024:
        raise HTTPException(status_code=413, detail=f"Documents can be up to {settings.max_upload_mb} MB.")
    content_type = file.content_type or "application/octet-stream"
    allowed = {
        "application/pdf",
        "image/jpeg",
        "image/png",
        "image/tiff",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    }
    if content_type not in allowed:
        raise HTTPException(status_code=422, detail="Use a PDF, JPG, PNG, TIFF or DOCX file.")
    try:
        parsed = get_sarvam().parse_document(data, file.filename or "document.pdf", content_type, language=language)
    except SarvamError as exc:
        raise HTTPException(status_code=502, detail=f"Document AI could not read this file: {exc}") from exc
    if not parsed.get("text"):
        raise HTTPException(status_code=422, detail="No readable text was found in that document.")
    return {"filename": file.filename, "language": language, "text": parsed["text"], "job_id": parsed.get("job_id")}


@router.post("/translate-ui")
def translate_ui(payload: TranslateIn):
    """Translate short UI text for the language switcher without storing user content."""
    result = get_sarvam().translate(payload.text, payload.target_language, payload.source_language or "en-IN")
    return {
        "translated_text": result["translated_text"],
        "source_language_code": result["source_language_code"],
        "target_language_code": result["target_language_code"],
        "model": result["model"],
    }


@router.post("/translate")
def translate(payload: TranslateIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    result = get_sarvam().translate(payload.text, payload.target_language, payload.source_language or "auto")
    row = Translation(
        user_id=user.id,
        source_type=payload.source_type or "text",
        source_id=payload.source_id,
        source_language_code=result["source_language_code"],
        target_language_code=result["target_language_code"],
        original_text=payload.text,
        translated_text=result["translated_text"],
        model=result["model"],
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return {
        "id": row.id,
        "original_text": row.original_text,
        "translated_text": row.translated_text,
        "source_language_code": row.source_language_code,
        "target_language_code": row.target_language_code,
        "model": row.model,
    }


@router.post("/generate-memory")
def generate_memory(payload: MemoryGenerateIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    video = memory_service.generate_memory(db, user, payload.update_id, payload.reel_style, payload.voiceover)
    return video_out(db, video, user.id)


@router.post("/generate-video")
def generate_video(
    payload: VideoGenerateIn,
    background_tasks: BackgroundTasks,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    video = memory_service.queue_video(db, user, payload.update_id, payload.reel_style, payload.voiceover)
    if video.status == "queued" and settings.enable_inline_jobs:
        background_tasks.add_task(process_video_job, video.id)
    return video_out(db, video, user.id)


@router.get("/video-status/{video_id}")
def video_status(video_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    video = memory_service.get_video_for_viewer(db, video_id, user.id)
    return video_out(db, video, user.id)


@router.post("/videos/{video_id}/voiceover")
def add_voiceover(
    video_id: str,
    payload: VoiceoverIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    video = content_studio_service.add_voiceover(db, user, video_id, payload.language_code)
    return video_out(db, video, user.id)


@router.post("/videos/{video_id}/dub")
def dub_video(
    video_id: str,
    payload: DubIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    job = content_studio_service.start_dubbing(db, user, video_id, payload.target_languages)
    return dubbing_out(job)


@router.get("/dubbing/{job_id}")
def dubbing_status(
    job_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    job = content_studio_service.refresh_dubbing(db, user, job_id)
    return dubbing_out(job)


@router.post("/videos/{video_id}/approve")
def approve_video(video_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    video = memory_service.approve_video(db, user, video_id)
    return video_out(db, video, user.id)


@router.put("/videos/{video_id}")
def edit_video(video_id: str, payload: VideoCaptionsIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    video = memory_service.update_video_details(db, user, video_id, payload)
    return video_out(db, video, user.id)


@router.post("/speak")
def speak(payload: SpeakIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    audio = get_sarvam().tts(payload.text, payload.language_code)
    asset = media_service.save_generated_audio(
        db, user, data=audio, filename="dor-voice.mp3", family_id=None
    )
    duration = probe_duration(audio, ".mp3")
    if duration:
        asset.duration_seconds = duration
        db.commit()
    return {"audio_url": signed_asset_url(asset), "asset_id": asset.id, "duration_seconds": asset.duration_seconds}


@router.get("/daily-question")
def daily_question(family_id: str = Query(...), user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    member = db.scalar(
        select(FamilyMember).where(
            FamilyMember.family_circle_id == family_id,
            FamilyMember.user_id == user.id,
            FamilyMember.status == "active",
        )
    )
    if member is None:
        raise HTTPException(status_code=403, detail="You are not a member of this family circle.")
    profile = get_profile(db, user.id)
    titles = update_service.list_updates(db, user.id, family_id=family_id, limit=5)[0]
    question, generated_by = generate_daily_prompt(
        profile.display_name, profile.preferred_language, [t.title or "" for t in titles if t.title]
    )
    return {"question": question, "generated_by": generated_by}
