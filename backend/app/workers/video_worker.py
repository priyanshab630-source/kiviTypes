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
from app.integrations.video import VideoGenerationError, generate_memory_video
from app.models.models import (
    DailyUpdate,
    MediaAsset,
    MemoryCaption,
    MemoryVideo,
    UpdateMedia,
)
from app.utils.media import extension_for

logger = logging.getLogger("dor.video_worker")
settings = get_settings()
storage = get_storage()
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def _date_label(update: DailyUpdate) -> str:
    day = update.update_date
    return f"{day.day} {MONTHS[day.month - 1]} {day.year}"


def process_video_job(video_id: str, db: Session | None = None) -> None:
    own_session = db is None
    db = db or SessionLocal()
    try:
        video = db.get(MemoryVideo, video_id)
        if video is None or video.status not in ("queued", "generating"):
            return
        video.status = "generating"
        video.error_message = None
        db.commit()
        update = db.get(DailyUpdate, video.update_id)
        if update is None:
            raise VideoGenerationError("The daily update for this memory no longer exists.")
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
        with tempfile.TemporaryDirectory(prefix="dor_render_") as tmp_name:
            tmp = Path(tmp_name)
            media: list[dict] = []
            for link, asset in rows:
                if asset.kind not in ("image", "video"):
                    continue
                data = storage.read(asset.storage_key)
                suffix = extension_for(asset.content_type, asset.original_filename)
                path = tmp / f"media_{link.position:03d}{suffix}"
                path.write_bytes(data)
                media.append(
                    {
                        "path": str(path),
                        "kind": asset.kind,
                        "caption": captions.get(link.position, ""),
                    }
                )
            out_path = tmp / "memory.mp4"
            duration = generate_memory_video(
                out_path=out_path,
                media=media,
                title=video.title or update.title or "A little moment",
                narrative=video.narrative or update.memory_narrative or update.text_content or "",
                opening_text=video.opening_text or "A little moment from today",
                closing_text=video.closing_text or "Until the next little moment",
                date_label=_date_label(update),
            )
            data = out_path.read_bytes()
            key = f"families/{video.family_circle_id}/memories/{video.id}/memory.mp4"
            storage.save(key, data, "video/mp4")
            video.storage_key = key
            video.duration_seconds = duration
            video.status = "ready"
            video.error_message = None
            db.commit()
            logger.info("Memory video %s ready (%ss)", video.id, duration)
    except Exception as exc:
        db.rollback()
        video = db.get(MemoryVideo, video_id)
        if video is not None:
            video.status = "failed"
            video.error_message = str(exc)[:1000] if isinstance(exc, VideoGenerationError) else "Video generation failed. Please try again."
            db.commit()
        logger.exception("Memory video %s failed", video_id)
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
