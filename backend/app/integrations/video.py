from __future__ import annotations

import logging
import os
import re
import shutil
import subprocess
import tempfile
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

from app.core.config import get_settings
from app.utils.ffmpeg import ffmpeg_binary

logger = logging.getLogger("dor.video")
settings = get_settings()

SCRIPT_FONTS = [
    ("\u0900", "\u097F", "Noto Sans Devanagari"),
    ("\u0980", "\u09FF", "Noto Sans Bengali"),
    ("\u0A00", "\u0A7F", "Noto Sans Gurmukhi"),
    ("\u0A80", "\u0AFF", "Noto Sans Gujarati"),
    ("\u0B00", "\u0B7F", "Noto Sans Oriya"),
    ("\u0B80", "\u0BFF", "Noto Sans Tamil"),
    ("\u0C00", "\u0C7F", "Noto Sans Telugu"),
    ("\u0C80", "\u0CFF", "Noto Sans Kannada"),
    ("\u0D00", "\u0D7F", "Noto Sans Malayalam"),
    ("\u0600", "\u06FF", "Noto Sans Arabic"),
]


class VideoGenerationError(Exception):
    pass


def _family_for_text(text: str) -> str:
    for start, end, family in SCRIPT_FONTS:
        if any(start <= ch <= end for ch in text):
            return family
    return "DejaVu Sans"


def _candidate_font_paths(family: str, bold: bool) -> list[Path]:
    win_fonts = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts"
    if family == "DejaVu Sans":
        win_names = ["arialbd.ttf", "arial.ttf", "segoeuib.ttf", "segoeui.ttf"] if bold else ["arial.ttf", "segoeui.ttf", "arialbd.ttf"]
        mac_names = ["Supplemental/Arial Bold.ttf", "Supplemental/Arial.ttf", "Arial Unicode.ttf"] if bold else ["Supplemental/Arial.ttf", "Arial Unicode.ttf"]
        linux_names = ["dejavu/DejaVuSans-Bold.ttf", "dejavu/DejaVuSans.ttf", "noto/NotoSans-Bold.ttf", "noto/NotoSans-Regular.ttf"] if bold else ["dejavu/DejaVuSans.ttf", "noto/NotoSans-Regular.ttf"]
    else:
        win_names = ["Nirmalab.ttf", "Nirmala.ttf", "arialbd.ttf", "arial.ttf"] if bold else ["Nirmala.ttf", "arial.ttf", "segoeui.ttf"]
        mac_names = ["Supplemental/Arial Unicode.ttf", "Supplemental/Arial Bold.ttf", "Supplemental/Arial.ttf"] if bold else ["Supplemental/Arial Unicode.ttf", "Supplemental/Arial.ttf"]
        linux_names = ["noto/NotoSansDevanagari-Bold.ttf", "noto/NotoSansDevanagari-Regular.ttf", "noto/NotoSansBengali-Regular.ttf", "noto/NotoSans-Regular.ttf", "dejavu/DejaVuSans.ttf"] if bold else ["noto/NotoSansDevanagari-Regular.ttf", "noto/NotoSansBengali-Regular.ttf", "noto/NotoSans-Regular.ttf", "dejavu/DejaVuSans.ttf"]
    candidates: list[Path] = []
    candidates.extend(win_fonts / name for name in win_names)
    candidates.extend(Path("/System/Library/Fonts") / name for name in mac_names)
    candidates.extend(Path("/Library/Fonts") / name for name in mac_names)
    candidates.extend(Path("/usr/share/fonts/truetype") / name for name in linux_names)
    return candidates


@lru_cache(maxsize=128)
def _font_file(family: str, bold: bool) -> str:
    if shutil.which("fc-match"):
        spec = f"{family}:bold" if bold else family
        try:
            path = subprocess.check_output(["fc-match", "-f", "%{file}", spec], text=True, timeout=10).strip()
            if path and Path(path).is_file():
                return path
        except (subprocess.SubprocessError, OSError):
            pass
    for candidate in _candidate_font_paths(family, bold):
        if candidate.is_file():
            return str(candidate)
    return ""


def _font(text: str, size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    path = _font_file(_family_for_text(text), bold)
    if path:
        return ImageFont.truetype(path, size=size)
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


def _wrap(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.FreeTypeFont, max_width: int) -> list[str]:
    lines: list[str] = []
    for paragraph in (text or "").splitlines() or [""]:
        words = paragraph.split()
        if not words:
            lines.append("")
            continue
        current = ""
        for word in words:
            candidate = f"{current} {word}".strip()
            if draw.textlength(candidate, font=font) <= max_width:
                current = candidate
                continue
            if current:
                lines.append(current)
            while draw.textlength(word, font=font) > max_width and len(word) > 1:
                cut = len(word)
                while cut > 1 and draw.textlength(word[:cut], font=font) > max_width:
                    cut -= 1
                lines.append(word[:cut])
                word = word[cut:]
            current = word
        if current:
            lines.append(current)
    return lines


def _gradient(top: tuple[int, int, int], bottom: tuple[int, int, int], size: tuple[int, int]) -> Image.Image:
    base = Image.linear_gradient("L").resize(size)
    return ImageOps.colorize(base, top, bottom).convert("RGB")


def _draw_centered_block(
    draw: ImageDraw.ImageDraw,
    lines: list[str],
    font: ImageFont.FreeTypeFont,
    fill,
    center_y: int,
    line_height: int,
) -> None:
    total = len(lines) * line_height
    y = center_y - total // 2 + line_height // 2
    for line in lines:
        draw.text((settings.video_width // 2, y), line, font=font, fill=fill, anchor="mm")
        y += line_height


def _make_card(
    path: Path,
    *,
    title: str,
    body: str | None = None,
    subtitle: str | None = None,
    dark: bool = True,
    small_top: str = "DOR",
    footer: str | None = None,
) -> None:
    width, height = settings.video_width, settings.video_height
    if dark:
        image = _gradient((38, 24, 17), (104, 60, 39), (width, height))
        primary = (250, 238, 224)
        secondary = (226, 170, 132)
        muted = (196, 160, 136)
    else:
        image = _gradient((251, 242, 231), (235, 204, 181), (width, height))
        primary = (61, 38, 27)
        secondary = (156, 87, 57)
        muted = (126, 93, 76)
    draw = ImageDraw.Draw(image)
    # Soft warm glow so cards do not feel flat.
    glow = Image.new("RGB", (width, height), (0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.ellipse((width * 0.55, -height * 0.12, width * 1.25, height * 0.35), fill=(40, 20, 8) if dark else (255, 245, 235))
    glow = glow.filter(ImageFilter.GaussianBlur(120))
    image = Image.blend(image, glow, 0.10 if dark else 0.16)
    draw = ImageDraw.Draw(image)

    small_font = _font(small_top, 40, bold=True)
    draw.text((width // 2, 150), small_top, font=small_font, fill=secondary, anchor="mm")
    draw.line((width // 2 - 38, 188, width // 2 + 38, 188), fill=secondary, width=3)

    title_font = _font(title, 92 if dark else 78, bold=True)
    title_lines = _wrap(draw, title, title_font, width - 220)[:5]
    _draw_centered_block(draw, title_lines, title_font, primary, height // 2 - (120 if body else 0), 112)

    if body:
        body_font = _font(body, 58)
        body_lines = _wrap(draw, body, body_font, width - 230)[:10]
        _draw_centered_block(draw, body_lines, body_font, primary if dark else (74, 46, 32), height // 2 + 230, 78)

    if subtitle:
        sub_font = _font(subtitle, 42)
        sub_lines = _wrap(draw, subtitle, sub_font, width - 260)[:3]
        _draw_centered_block(draw, sub_lines, sub_font, muted, height - 360, 56)

    if footer:
        footer_font = _font(footer, 38)
        draw.text((width // 2, height - 170), footer, font=footer_font, fill=muted, anchor="mm")

    image.save(path, "PNG")


def _make_caption_overlay(path: Path, caption: str, date_label: str) -> None:
    width, height = settings.video_width, settings.video_height
    overlay = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    # Bottom scrim for readable captions over bright photos.
    for y in range(height - 760, height):
        alpha = int(190 * ((y - (height - 760)) / 760) ** 1.5)
        draw.line((0, y, width, y), fill=(24, 14, 9, alpha))
    pill_font = _font("DOR", 34, bold=True)
    draw.rounded_rectangle((70, 86, 270, 148), radius=31, fill=(255, 246, 236, 42))
    draw.text((170, 116), "DOR", font=pill_font, fill=(255, 244, 232, 235), anchor="mm")
    date_font = _font(date_label or "DOR", 32)
    draw.text((width - 70, 116), date_label, font=date_font, fill=(255, 244, 232, 230), anchor="rm")
    if caption.strip():
        font = _font(caption, 64, bold=True)
        lines = _wrap(draw, caption.strip(), font, width - 180)[:4]
        total = len(lines) * 82
        y = height - 190 - total + 42
        for line in lines:
            draw.text((width // 2, y), line, font=font, fill=(255, 248, 239, 250), anchor="mm", stroke_width=2, stroke_fill=(20, 12, 8, 110))
            y += 82
    overlay.save(path, "PNG")


def _run(cmd: list[str], timeout: int = 240) -> None:
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, check=False)
    if result.returncode != 0:
        tail = (result.stderr or result.stdout or "")[-900:]
        raise VideoGenerationError(f"FFmpeg could not render the memory: {tail}")


def _segment_image(image: Path, overlay: Path, duration: float, out: Path, *, zoom: bool) -> None:
    width, height, fps = settings.video_width, settings.video_height, settings.video_fps
    frames = max(1, int(round(duration * fps)))
    if zoom:
        vf = (
            f"[0:v]scale={width * 2}:{height * 2}:force_original_aspect_ratio=increase,"
            f"crop={width * 2}:{height * 2},"
            f"zoompan=z='min(zoom+0.00045,1.12)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':"
            f"d={frames}:s={width}x{height}:fps={fps}[bg];"
            f"[bg][1:v]overlay=0:0:shortest=1,format=yuv420p[v]"
        )
        cmd = [
            ffmpeg_binary(), "-y", "-i", str(image), "-loop", "1", "-framerate", str(fps), "-i", str(overlay),
            "-filter_complex", vf, "-map", "[v]", "-frames:v", str(frames), "-an",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-pix_fmt", "yuv420p", "-r", str(fps),
            "-video_track_timescale", "90000", str(out),
        ]
    else:
        vf = (
            f"[0:v]scale={width}:{height}:force_original_aspect_ratio=increase,crop={width}:{height},fps={fps}[bg];"
            f"[bg][1:v]overlay=0:0:shortest=1,format=yuv420p[v]"
        )
        cmd = [
            ffmpeg_binary(), "-y", "-loop", "1", "-framerate", str(fps), "-i", str(image),
            "-loop", "1", "-framerate", str(fps), "-i", str(overlay), "-t", f"{duration:.3f}",
            "-filter_complex", vf, "-map", "[v]", "-frames:v", str(frames), "-an",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-pix_fmt", "yuv420p", "-r", str(fps),
            "-video_track_timescale", "90000", str(out),
        ]
    _run(cmd)


def _segment_video(clip: Path, overlay: Path, duration: float, out: Path) -> None:
    width, height, fps = settings.video_width, settings.video_height, settings.video_fps
    frames = max(1, int(round(duration * fps)))
    vf = (
        f"[0:v]scale={width}:{height}:force_original_aspect_ratio=increase,crop={width}:{height},fps={fps}[bg];"
        f"[bg][1:v]overlay=0:0:shortest=1,format=yuv420p[v]"
    )
    cmd = [
        ffmpeg_binary(), "-y", "-stream_loop", "-1", "-i", str(clip),
        "-loop", "1", "-framerate", str(fps), "-i", str(overlay), "-t", f"{duration:.3f}",
        "-filter_complex", vf, "-map", "[v]", "-frames:v", str(frames), "-an",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-pix_fmt", "yuv420p", "-r", str(fps),
        "-video_track_timescale", "90000", str(out),
    ]
    _run(cmd)


def _concat(segments: list[Path], out: Path, tmp: Path) -> None:
    list_file = tmp / "concat.txt"
    list_file.write_text("".join(f"file '{p.resolve()}'\n" for p in segments), encoding="utf-8")
    _run(
        [
            ffmpeg_binary(), "-y", "-f", "concat", "-safe", "0", "-i", str(list_file),
            "-c", "copy", "-movflags", "+faststart", str(out),
        ],
        timeout=120,
    )


def _mux_narration(video_path: Path, audio_bytes: bytes, out_path: Path, tmp: Path) -> None:
    audio = tmp / "narration.mp3"
    audio.write_bytes(audio_bytes)
    _run(
        [
            ffmpeg_binary(), "-y", "-i", str(video_path), "-i", str(audio),
            "-filter_complex", "[1:a]apad[a]", "-map", "0:v", "-map", "[a]",
            "-c:v", "copy", "-c:a", "aac", "-b:a", "128k", "-shortest", str(out_path),
        ],
        timeout=180,
    )


def add_narration_to_video(video_bytes: bytes, audio_bytes: bytes) -> bytes:
    """Mux narration audio into an existing MP4 without re-encoding the video."""
    with tempfile.TemporaryDirectory(prefix="dor_mux_") as tmp_name:
        tmp = Path(tmp_name)
        src = tmp / "input.mp4"
        src.write_bytes(video_bytes)
        out = tmp / "narrated.mp4"
        _mux_narration(src, audio_bytes, out, tmp)
        return out.read_bytes()


def _split_sentences(text: str) -> list[str]:
    parts = [p.strip() for p in re.split(r"(?<=[.!?।])\s+|\n+", text or "") if p.strip()]
    return parts or [text.strip()] if (text or "").strip() else []


def _text_cards(narrative: str) -> list[str]:
    sentences = _split_sentences(narrative)
    if not sentences:
        return ["A little moment from today."]
    if len(sentences) <= 3:
        return sentences
    groups: list[str] = []
    per_group = (len(sentences) + 2) // 3
    for index in range(0, len(sentences), per_group):
        groups.append(" ".join(sentences[index : index + per_group])[:360])
    return groups[:4]


def generate_memory_video(
    *,
    out_path: Path,
    media: list[dict],
    title: str,
    narrative: str,
    opening_text: str,
    closing_text: str,
    date_label: str,
    narration_audio: bytes | None = None,
) -> float:
    """Render a 15-30 second MP4, optionally with narration. Media items need path, kind, caption."""
    width, height = settings.video_width, settings.video_height
    visual_media = [m for m in media if m.get("kind") in ("image", "video") and Path(m["path"]).is_file()][:10]
    with tempfile.TemporaryDirectory(prefix="dor_video_") as tmp_name:
        tmp = Path(tmp_name)
        segments: list[Path] = []

        opening = tmp / "opening.png"
        _make_card(opening, title=opening_text or "A little moment", subtitle=date_label, dark=True, footer="Connected by the little things.")
        blank = tmp / "blank_overlay.png"
        Image.new("RGBA", (width, height), (0, 0, 0, 0)).save(blank)
        seg = tmp / "seg_000.mp4"
        _segment_image(opening, blank, 2.5, seg, zoom=False)
        segments.append(seg)

        if visual_media:
            total_target = 2.5 + 3.8 * len(visual_media) + 2.5
            total_target = max(settings.video_min_seconds, min(settings.video_max_seconds, total_target))
            per_media = (total_target - 5.0) / len(visual_media)
            for index, item in enumerate(visual_media):
                overlay = tmp / f"overlay_{index:03d}.png"
                _make_caption_overlay(overlay, item.get("caption") or "", date_label)
                seg = tmp / f"seg_{index + 1:03d}.mp4"
                if item["kind"] == "image":
                    _segment_image(Path(item["path"]), overlay, per_media, seg, zoom=True)
                else:
                    _segment_video(Path(item["path"]), overlay, per_media, seg)
                segments.append(seg)
        else:
            cards = _text_cards(narrative)
            total_target = max(settings.video_min_seconds, min(settings.video_max_seconds, 6.0 + 4.0 * len(cards)))
            per_card = (total_target - 5.0) / len(cards)
            for index, card_text in enumerate(cards):
                card = tmp / f"card_{index:03d}.png"
                _make_card(card, title=card_text, dark=False, small_top="A LITTLE MOMENT", footer="DOR")
                seg = tmp / f"seg_{index + 1:03d}.mp4"
                _segment_image(card, blank, per_card, seg, zoom=False)
                segments.append(seg)

        closing = tmp / "closing.png"
        _make_card(closing, title=closing_text or "Until the next little moment", dark=True, footer="DOR")
        seg = tmp / "seg_closing.mp4"
        _segment_image(closing, blank, 2.5, seg, zoom=False)
        segments.append(seg)

        out_path.parent.mkdir(parents=True, exist_ok=True)
        if narration_audio:
            silent = tmp / "silent.mp4"
            _concat(segments, silent, tmp)
            _mux_narration(silent, narration_audio, out_path, tmp)
        else:
            _concat(segments, out_path, tmp)
    return _duration(out_path)


def generate_storybook_video(
    *,
    out_path: Path,
    scenes: list[dict],
    title: str,
    narrative: str,
    opening_text: str,
    closing_text: str,
    date_label: str,
    narration_audio: bytes | None = None,
) -> float:
    """Assemble 3-5 illustrated scenes into a 9:16 animated storybook reel."""
    visual_scenes = [s for s in scenes if Path(str(s.get("path", ""))).is_file()][:5]
    if not visual_scenes:
        raise VideoGenerationError("No storybook illustrations were available for this reel.")
    width, height = settings.video_width, settings.video_height
    with tempfile.TemporaryDirectory(prefix="dor_storybook_") as tmp_name:
        tmp = Path(tmp_name)
        segments: list[Path] = []
        blank = tmp / "blank_overlay.png"
        Image.new("RGBA", (width, height), (0, 0, 0, 0)).save(blank)

        opening = tmp / "opening.png"
        _make_card(opening, title=opening_text or "A little story from today", subtitle=date_label, dark=True, footer="A hand-painted story from your day")
        seg = tmp / "seg_000.mp4"
        _segment_image(opening, blank, 2.5, seg, zoom=False)
        segments.append(seg)

        raw_durations = []
        for scene in visual_scenes:
            try:
                raw_durations.append(float(scene.get("duration") or 4.0))
            except (TypeError, ValueError):
                raw_durations.append(4.0)
        target_total = max(settings.video_min_seconds, min(settings.video_max_seconds, 5.0 + sum(raw_durations)))
        available = max(6.0, target_total - 5.0)
        raw_sum = sum(max(2.5, min(6.0, d)) for d in raw_durations) or 1.0
        scale = available / raw_sum
        for index, (scene, raw) in enumerate(zip(visual_scenes, raw_durations)):
            duration = max(2.5, min(6.0, raw)) * scale
            overlay = tmp / f"overlay_{index:03d}.png"
            _make_caption_overlay(overlay, str(scene.get("caption") or ""), date_label)
            seg = tmp / f"seg_{index + 1:03d}.mp4"
            clip = scene.get("clip")
            if clip and Path(str(clip)).is_file():
                _segment_video(Path(str(clip)), overlay, duration, seg)
            else:
                _segment_image(Path(str(scene["path"])), overlay, duration, seg, zoom=True)
            segments.append(seg)

        closing = tmp / "closing.png"
        _make_card(closing, title=closing_text or "Until the next little moment", dark=True, footer="DOR")
        seg = tmp / "seg_closing.mp4"
        _segment_image(closing, blank, 2.5, seg, zoom=False)
        segments.append(seg)

        out_path.parent.mkdir(parents=True, exist_ok=True)
        if narration_audio:
            silent = tmp / "silent.mp4"
            _concat(segments, silent, tmp)
            _mux_narration(silent, narration_audio, out_path, tmp)
        else:
            _concat(segments, out_path, tmp)
    return _duration(out_path)


def _duration(path: Path) -> float:
    try:
        result = subprocess.run(
            [ffmpeg_binary(), "-hide_banner", "-i", str(path)],
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
        match = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", result.stderr or "")
        if not match:
            return 0.0
        hours, minutes, seconds = match.groups()
        return round(int(hours) * 3600 + int(minutes) * 60 + float(seconds), 2)
    except (ValueError, subprocess.SubprocessError):
        return 0.0
