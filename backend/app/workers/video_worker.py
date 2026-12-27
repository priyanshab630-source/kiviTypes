from __future__ import annotations

import logging
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.session import SessionLocal
from app.integrations.storage import get_storage
from app.integrations.media_provider import MediaProviderError, generate_image, generate_video, image_generation_configured, video_generation_configured
from app.integrations.sarvam import SarvamError, get_sarvam
from app.integrations.storybook import render_storybook_scene
from app.integrations.video import VideoGenerationError, generate_memory_video, generate_storybook_video
from app.models.models import (
    DailyUpdate,
    MediaAsset,
    MemoryCaption,
    MemoryScene,
    MemoryVideo,
    UpdateMedia,
    UserProfile,
)
from app.utils.media import extension_for

logger = logging.getLogger("dor.video_worker")
settings = get_settings()
storage = get_storage()
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def _date_label(update: DailyUpdate) -> str:
    day = update.update_date
    return f"{day.day} {MONTHS[day.month - 1]} {day.year}"


def _render_video(video: MemoryVideo, update: DailyUpdate, db: Session, tmp: Path) -> tuple[bytes, float, bytes | None, str | None]:
    narration_audio: bytes | None = None
    narration_language: str | None = None
    if video.voiceover_enabled:
        profile = db.get(UserProfile, update.user_id)
        narration_language = (profile.preferred_language if profile else "en-IN") or "en-IN"
        narration_text = (video.narrative or update.memory_narrative or update.text_content or "").strip()
        if narration_text:
            try:
                narration_audio = get_sarvam().tts(narration_text, narration_language)
            except SarvamError as exc:
                logger.warning("Voiceover failed for reel %s; continuing silent: %s", video.id, exc)
    if video.reel_style == "storybook":
        scenes = db.scalars(
            select(MemoryScene).where(MemoryScene.memory_video_id == video.id).order_by(MemoryScene.position)
        ).all()
        if not scenes:
            raise VideoGenerationError("The storybook scene plan is missing. Please generate the story again.")
        story_scenes: list[dict] = []
        for scene in scenes[:5]:
            image_path = tmp / f"scene_{scene.position:03d}.jpg"
            image_bytes: bytes | None = None
            if image_generation_configured():
                try:
                    image_bytes = generate_image(scene.visual_description)
                except MediaProviderError as exc:
                    logger.warning("Image provider failed for scene %s; using built-in illustration: %s", scene.position, exc.message)
            if image_bytes:
                image_path.write_bytes(image_bytes)
            else:
                render_storybook_scene(
                    scene.visual_description,
                    image_path,
                    width=settings.video_width,
                    height=settings.video_height,
                    index=scene.position,
                )
            clip_path: Path | None = None
            if video_generation_configured() and image_bytes:
                try:
                    clip_bytes = generate_video(image_bytes, scene.visual_description, scene.duration_seconds or 4.0)
                    if clip_bytes:
                        clip_path = tmp / f"scene_{scene.position:03d}.mp4"
                        clip_path.write_bytes(clip_bytes)
                except MediaProviderError as exc:
                    logger.warning("Video provider failed for scene %s; using image motion: %s", scene.position, exc.message)
            item: dict = {
                "path": str(image_path),
                "caption": scene.caption or "",
                "duration": scene.duration_seconds or 4.0,
            }
            if clip_path is not None:
                item["clip"] = str(clip_path)
            story_scenes.append(item)
        out_path = tmp / "storybook.mp4"
        duration = generate_storybook_video(
            out_path=out_path,
            scenes=story_scenes,
            title=video.title or update.title or "A little story",
            narrative=video.narrative or update.memory_narrative or update.text_content or "",
            opening_text=video.opening_text or "A little story from today",
            closing_text=video.closing_text or "Until the next little moment",
            date_label=_date_label(update),
            narration_audio=narration_audio,
        )
        return out_path.read_bytes(), duration, narration_audio, narration_language

    rows = db.execute(
        select(UpdateMedia, MediaAsset)
        .join(MediaAsset, MediaAsset.id == UpdateMedia.media_asset_id)
        .where(UpdateMedia.update_id == update.id)
        .order_by(UpdateMedia.position)
    ).all()
    captions = {
        c.position: c.text
        for c in db.scalars(select(MemoryCaption).where(MemoryCaption.update_id == update.id)).all()
    }
    media: list[dict] = []
    for link, asset in rows:
        if asset.kind not in ("image", "video"):
            continue
        data = storage.read(asset.storage_key)
        suffix = extension_for(asset.content_type, asset.original_filename)
        path = tmp / f"media_{link.position:03d}{suffix}"
        path.write_bytes(data)
        media.append({"path": str(path), "kind": asset.kind, "caption": captions.get(link.position, "")})
    out_path = tmp / "memory.mp4"
    duration = generate_memory_video(
        out_path=out_path,
        media=media,
        title=video.title or update.title or "A little moment",
        narrative=video.narrative or update.memory_narrative or update.text_content or "",
        opening_text=video.opening_text or "A little moment from today",
        closing_text=video.closing_text or "Until the next little moment",
        date_label=_date_label(update),
        narration_audio=narration_audio,
    )
    return out_path.read_bytes(), duration, narration_audio, narration_language


def process_video_job(video_id: str, db: Session | None = None) -> None:
    own_session = db is None
    db = db or SessionLocal()
    try:
        for attempt in range(2):
            try:
                video = db.get(MemoryVideo, video_id)
                if video is None or video.status not in ("queued", "generating"):
                    return
                video.status = "generating"
                video.render_attempts = int(video.render_attempts or 0) + 1
                video.error_message = None
                db.commit()
                update = db.get(DailyUpdate, video.update_id)
                if update is None:
                    raise VideoGenerationError("The daily update for this memory no longer exists.")
                with tempfile.TemporaryDirectory(prefix="dor_render_") as tmp_name:
                    data, duration, narration_audio, narration_language = _render_video(video, update, db, Path(tmp_name))
                key = f"families/{video.family_circle_id}/memories/{video.id}/memory.mp4"
                storage.save(key, data, "video/mp4")
                video.storage_key = key
                video.duration_seconds = duration
                if narration_audio:
                    narration_key = f"families/{video.family_circle_id}/memories/{video.id}/narration.mp3"
                    storage.save(narration_key, narration_audio, "audio/mpeg")
                    video.narration_storage_key = narration_key
                    video.narration_language = narration_language
                else:
                    video.narration_storage_key = None
                    video.narration_language = None
                video.status = "ready"
                video.error_message = None
                db.commit()
                logger.info("Memory reel %s ready (%ss, style=%s)", video.id, duration, video.reel_style)
                return
            except Exception as exc:
                db.rollback()
                video = db.get(MemoryVideo, video_id)
                if video is None:
                    return
                if attempt == 0:
                    video.status = "queued"
                    video.error_message = f"Retrying after a temporary render problem: {str(exc)[:300]}"
                    db.commit()
                    logger.warning("Retrying memory reel %s after: %s", video_id, str(exc)[:300])
                    continue
                video.status = "failed"
                video.error_message = str(exc)[:1000] if isinstance(exc, VideoGenerationError) else "Video generation failed after an automatic retry. Please try again."
                db.commit()
                logger.exception("Memory reel %s failed", video_id)
                return
    finally:
        if own_session:
            db.close()


def process_queued_videos(limit: int = 5) -> int:
    db = SessionLocal()
    processed = 0
    try:
        rows = db.scalars(
            select(MemoryVideo)
            .where(MemoryVideo.status == "queued")
            .order_by(MemoryVideo.created_at)
            .limit(limit)
        ).all()
        ids = [row.id for row in rows]
    finally:
        db.close()
    for video_id in ids:
        process_video_job(video_id)
        processed += 1
    return processed


def main() -> None:
    logging.basicConfig(level=logging.INFO)
    logger.info("DOR video worker started")
    while True:
        try:
            processed = process_queued_videos()
            if processed == 0:
                time.sleep(settings.video_worker_interval_seconds)
        except Exception:
            logger.exception("Video worker cycle failed")
            time.sleep(settings.video_worker_interval_seconds)


if __name__ == "__main__":
    main()
