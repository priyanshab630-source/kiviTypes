from __future__ import annotations

import os
import shutil
from functools import lru_cache
from pathlib import Path

from app.core.config import get_settings


@lru_cache(maxsize=1)
def ffmpeg_binary() -> str:
    """Return a usable FFmpeg executable, even when PATH was not inherited."""
    configured = (get_settings().ffmpeg_binary or os.environ.get("FFMPEG_BINARY") or "").strip()
    candidates: list[Path] = []
    if configured:
        candidates.append(Path(configured))
    which = shutil.which("ffmpeg")
    if which:
        candidates.append(Path(which))

    if os.name == "nt":
        drive = Path(os.environ.get("SystemDrive", "C:") + "\\")
        candidates.extend(
            [
                drive / "ffmpeg" / "bin" / "ffmpeg.exe",
                drive / "ffmpeg" / "ffmpeg.exe",
                drive / "Program Files" / "ffmpeg" / "bin" / "ffmpeg.exe",
            ]
        )
        local = os.environ.get("LOCALAPPDATA")
        if local:
            base = Path(local)
            candidates.append(base / "Microsoft" / "WinGet" / "Links" / "ffmpeg.exe")
            candidates.extend(sorted(base.glob("Microsoft/WinGet/Packages/Gyan.FFmpeg*/**/bin/ffmpeg.exe")))
        ffmpeg_root = drive / "ffmpeg"
        if ffmpeg_root.is_dir():
            candidates.extend(sorted(ffmpeg_root.rglob("ffmpeg.exe")))
    else:
        candidates.extend([Path("/usr/local/bin/ffmpeg"), Path("/usr/bin/ffmpeg"), Path("/opt/homebrew/bin/ffmpeg")])

    for candidate in candidates:
        try:
            if candidate.is_file():
                return str(candidate)
        except OSError:
            continue
    return "ffmpeg"
