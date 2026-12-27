from __future__ import annotations

import io
import json
import mimetypes
import re
import subprocess
import tempfile
from pathlib import Path

from PIL import Image

from app.utils.ffmpeg import ffmpeg_binary

IMAGE_TYPES = {"image/jpeg", "image/png", "image/webp"}
VIDEO_TYPES = {"video/mp4", "video/webm", "video/quicktime"}
AUDIO_TYPES = {
    "audio/mpeg",
    "audio/mp4",
    "audio/x-m4a",
    "audio/m4a",
    "audio/wav",
    "audio/x-wav",
    "audio/webm",
    "audio/ogg",
    "audio/aac",
    "audio/flac",
}

EXTENSIONS = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
    "video/mp4": ".mp4",
    "video/webm": ".webm",
    "video/quicktime": ".mov",
    "audio/mpeg": ".mp3",
    "audio/mp4": ".m4a",
    "audio/x-m4a": ".m4a",
    "audio/m4a": ".m4a",
    "audio/wav": ".wav",
    "audio/x-wav": ".wav",
    "audio/webm": ".webm",
    "audio/ogg": ".ogg",
    "audio/aac": ".aac",
    "audio/flac": ".flac",
}


def normalize_content_type(content_type: str | None, filename: str) -> str:
    if content_type and content_type != "application/octet-stream":
        return content_type.split(";")[0].strip().lower()
    guessed, _ = mimetypes.guess_type(filename)
    return (guessed or "application/octet-stream").lower()


def kind_for_type(content_type: str) -> str | None:
    if content_type in IMAGE_TYPES:
        return "image"
    if content_type in VIDEO_TYPES:
        return "video"
    if content_type in AUDIO_TYPES:
        return "audio"
    return None


def extension_for(content_type: str, filename: str) -> str:
    if content_type in EXTENSIONS:
        return EXTENSIONS[content_type]
    suffix = Path(filename).suffix.lower()
    return suffix if suffix and len(suffix) <= 6 else ".bin"


class FFmpegUnavailable(RuntimeError):
    """Raised when the ffmpeg binary cannot be started on this server."""


def _ffmpeg_info(data: bytes, suffix: str) -> str:
    # Write to a directory and close the file first: an open NamedTemporaryFile
    # cannot be read by ffmpeg on Windows.
    with tempfile.TemporaryDirectory(prefix="dor_probe_") as tmp:
        path = Path(tmp) / f"upload{suffix}"
        path.write_bytes(data)
        try:
            result = subprocess.run(
                [ffmpeg_binary(), "-hide_banner", "-i", str(path)],
                capture_output=True,
                text=True,
                timeout=30,
                check=False,
            )
        except FileNotFoundError as exc:
            raise FFmpegUnavailable("ffmpeg is not installed on the server.") from exc
        except (subprocess.SubprocessError, OSError):
            return ""
        return result.stderr or ""


def _duration_from_info(info: str) -> float | None:
    match = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", info)
    if not match:
        return None
    hours, minutes, seconds = match.groups()
    total = int(hours) * 3600 + int(minutes) * 60 + float(seconds)
    return round(total, 2) if total > 0 else None


def _size_from_info(info: str) -> tuple[int | None, int | None]:
    match = re.search(r"Video:.*?(\d{2,5})x(\d{2,5})", info)
    if not match:
        return None, None
    return int(match.group(1)), int(match.group(2))


def probe_duration(data: bytes, suffix: str) -> float | None:
    try:
        return _duration_from_info(_ffmpeg_info(data, suffix))
    except FFmpegUnavailable:
        return None


def probe_video_size(data: bytes, suffix: str) -> tuple[int | None, int | None]:
    try:
        return _size_from_info(_ffmpeg_info(data, suffix))
    except FFmpegUnavailable:
        return None, None


def inspect_upload(data: bytes, filename: str, content_type: str) -> dict:
    kind = kind_for_type(content_type)
    if kind is None:
        raise ValueError("Unsupported file type. Use JPG/PNG/WebP, MP4/WebM/MOV, or MP3/M4A/WAV/OGG/WebM audio.")
    result = {"kind": kind, "width": None, "height": None, "duration_seconds": None}
    suffix = extension_for(content_type, filename)
    if kind == "image":
        try:
            with Image.open(io.BytesIO(data)) as image:
                image.verify()
            with Image.open(io.BytesIO(data)) as image:
                result["width"], result["height"] = image.size
        except Exception as exc:
            raise ValueError("That image could not be read. Try a JPG, PNG, or WebP file.") from exc
    else:
        info = _ffmpeg_info(data, suffix)
        duration = _duration_from_info(info)
        if duration is None:
            raise ValueError("That media file could not be read. Try a different file.")
        result["duration_seconds"] = duration
        if kind == "video":
            width, height = _size_from_info(info)
            result["width"], result["height"] = width, height
    return result
