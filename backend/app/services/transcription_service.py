from __future__ import annotations

import logging
import subprocess
import tempfile
from pathlib import Path

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.integrations.sarvam import SarvamError, get_sarvam
from app.utils.ffmpeg import ffmpeg_binary
from app.integrations.storage import get_storage
from app.models.models import MediaAsset, User, VoiceTranscript
from app.utils.media import extension_for, probe_duration

logger = logging.getLogger("dor.transcription")
storage = get_storage()


def _split_audio(data: bytes, suffix: str, seconds: int = 25) -> list[bytes]:
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / f"input{suffix}"
        src.write_bytes(data)
        pattern = str(Path(tmp) / "chunk_%03d.mp3")
        try:
            result = subprocess.run(
                [
                    ffmpeg_binary(),
                    "-y",
                    "-i",
                    str(src),
                    "-f",
                    "segment",
                    "-segment_time",
                    str(seconds),
                    "-c:a",
                    "libmp3lame",
                    "-b:a",
                    "64k",
                    pattern,
                ],
                capture_output=True,
                timeout=180,
                check=False,
            )
        except FileNotFoundError as exc:
            raise HTTPException(
                status_code=503,
                detail="The server cannot prepare long voice notes because ffmpeg is not installed. Install ffmpeg and restart the API.",
            ) from exc
        if result.returncode != 0:
            raise HTTPException(status_code=422, detail="That audio file could not be prepared for transcription.")
        return [path.read_bytes() for path in sorted(Path(tmp).glob("chunk_*.mp3"))]


def transcribe_bytes(data: bytes, filename: str, content_type: str, language_code: str = "unknown") -> dict:
    suffix = extension_for(content_type, filename)
    duration = probe_duration(data, suffix)
    sarvam = get_sarvam()
    try:
        if duration and duration > 28:
            try:
                dictated = sarvam.dictate_job(
                    data,
                    filename,
                    content_type,
                    language_code="auto" if language_code in ("unknown", "", None) else language_code,
                )
                if dictated.get("transcript"):
                    return {
                        "transcript": dictated["transcript"],
                        "language_code": dictated.get("language_code") or language_code,
                        "duration_seconds": duration,
                        "chunks": 1,
                        "provider": "dictate",
                    }
            except SarvamError as exc:
                logger.warning("Dictate failed for long voice note; falling back to Saaras chunks: %s", exc)
            parts = _split_audio(data, suffix)
            if not parts:
                raise HTTPException(status_code=422, detail="That audio file has no readable audio.")
            transcripts: list[str] = []
            detected = language_code
            for part in parts:
                result = sarvam.transcribe(part, "chunk.mp3", "audio/mpeg", language_code=language_code, mode="transcribe")
                transcripts.append((result.get("transcript") or "").strip())
                detected = result.get("language_code") or detected
            return {
                "transcript": " ".join(t for t in transcripts if t).strip(),
                "language_code": detected,
                "duration_seconds": duration,
                "chunks": len(parts),
            }
        result = sarvam.transcribe(data, filename, content_type, language_code=language_code, mode="transcribe")
        return {
            "transcript": (result.get("transcript") or "").strip(),
            "language_code": result.get("language_code"),
            "duration_seconds": duration,
            "chunks": 1,
        }
    except SarvamError:
        raise


def transcribe_asset(db: Session, user: User, asset: MediaAsset, language_code: str = "unknown") -> VoiceTranscript:
    if asset.kind != "audio":
        raise HTTPException(status_code=422, detail="Only voice notes can be transcribed.")
    data = storage.read(asset.storage_key)
    result = transcribe_bytes(data, asset.original_filename, asset.content_type, language_code)
    if not result["transcript"]:
        raise HTTPException(status_code=422, detail="No speech was detected in that voice note.")
    transcript = VoiceTranscript(
        media_asset_id=asset.id,
        user_id=user.id,
        transcript=result["transcript"],
        language_code=result["language_code"],
        status="draft",
    )
    db.add(transcript)
    db.commit()
    db.refresh(transcript)
    return transcript


def update_transcript(
    db: Session,
    user: User,
    transcript_id: str,
    *,
    transcript_text: str | None,
    approve: bool,
) -> VoiceTranscript:
    row = db.get(VoiceTranscript, transcript_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Transcript not found.")
    if row.user_id != user.id:
        raise HTTPException(status_code=403, detail="You can only edit your own transcript.")
    if transcript_text is not None:
        row.edited_transcript = transcript_text.strip()[:5000] or None
    if approve:
        if not (row.edited_transcript or row.transcript).strip():
            raise HTTPException(status_code=422, detail="The transcript is empty.")
        row.status = "approved"
    db.commit()
    db.refresh(row)
    return row
