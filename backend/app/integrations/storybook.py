from __future__ import annotations

import hashlib
import random
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageOps


def _seed(text: str, index: int) -> int:
    return int(hashlib.sha256(f"{index}:{text}".encode("utf-8")).hexdigest()[:8], 16)


def _gradient(size: tuple[int, int], top: tuple[int, int, int], bottom: tuple[int, int, int]) -> Image.Image:
    base = Image.linear_gradient("L").resize(size)
    return ImageOps.colorize(base, top, bottom).convert("RGBA")


def _layer(size: tuple[int, int]) -> tuple[Image.Image, ImageDraw.ImageDraw]:
    layer = Image.new("RGBA", size, (0, 0, 0, 0))
    return layer, ImageDraw.Draw(layer)


def _blur(layer: Image.Image, radius: int) -> Image.Image:
    return layer.filter(ImageFilter.GaussianBlur(radius))


def _palette(visual: str) -> dict[str, tuple[int, int, int]]:
    text = visual.lower()
    if any(word in text for word in ("night", "star", "moon", "sleep")):
        return {"top": (30, 38, 70), "bottom": (118, 91, 112), "sun": (250, 226, 170), "hill": (62, 72, 88), "hill2": (86, 92, 100), "warm": (244, 185, 116)}
    if any(word in text for word in ("evening", "sunset", "dusk", "golden")):
        return {"top": (238, 160, 118), "bottom": (252, 218, 170), "sun": (255, 214, 132), "hill": (113, 103, 92), "hill2": (156, 132, 108), "warm": (224, 136, 86)}
    if any(word in text for word in ("rain", "cloud", "grey", "gray", "monsoon")):
        return {"top": (132, 152, 168), "bottom": (206, 205, 192), "sun": (238, 226, 194), "hill": (86, 106, 96), "hill2": (120, 139, 122), "warm": (220, 161, 108)}
    return {"top": (166, 205, 208), "bottom": (249, 226, 186), "sun": (255, 228, 156), "hill": (105, 134, 104), "hill2": (145, 166, 122), "warm": (214, 137, 86)}


def _house(draw: ImageDraw.ImageDraw, width: int, height: int, x: int, y: int, scale: float, palette: dict) -> None:
    w = int(250 * scale)
    h = int(190 * scale)
    body = (245, 224, 191, 255)
    roof = (150, 84, 59, 255)
    draw.rectangle((x, y, x + w, y + h), fill=body)
    draw.polygon([(x - 28 * scale, y), (x + w / 2, y - 105 * scale), (x + w + 28 * scale, y)], fill=roof)
    draw.rectangle((x + w * 0.44, y + h * 0.42, x + w * 0.63, y + h), fill=(103, 65, 48, 255))
    for wx in (0.15, 0.68):
        draw.rectangle((x + w * wx, y + h * 0.28, x + w * (wx + 0.17), y + h * 0.56), fill=(255, 211, 126, 255))
        draw.line((x + w * (wx + 0.085), y + h * 0.28, x + w * (wx + 0.085), y + h * 0.56), fill=(122, 81, 55, 255), width=max(2, int(3 * scale)))
        draw.line((x + w * wx, y + h * 0.42, x + w * (wx + 0.17), y + h * 0.42), fill=(122, 81, 55, 255), width=max(2, int(3 * scale)))
    # chimney and a little smoke
    draw.rectangle((x + w * 0.72, y - 80 * scale, x + w * 0.82, y - 20 * scale), fill=(129, 76, 55, 255))
    for i in range(3):
        draw.ellipse((x + w * 0.72, y - (130 + i * 36) * scale, x + w * 0.86, y - (105 + i * 36) * scale), fill=(248, 232, 210, 80))


def _tree(draw: ImageDraw.ImageDraw, x: int, y: int, scale: float, color: tuple[int, int, int]) -> None:
    draw.rectangle((x - 12 * scale, y - 150 * scale, x + 12 * scale, y), fill=(101, 69, 48, 255))
    for dx, dy, rx, ry in ((0, -170, 82, 72), (-58, -138, 62, 56), (58, -140, 64, 58), (0, -215, 62, 52)):
        draw.ellipse((x + (dx - rx) * scale, y + (dy - ry) * scale, x + (dx + rx) * scale, y + (dy + ry) * scale), fill=color + (235,))


def _cup(draw: ImageDraw.ImageDraw, x: int, y: int, scale: float) -> None:
    draw.ellipse((x - 58 * scale, y - 16 * scale, x + 58 * scale, y + 18 * scale), fill=(247, 231, 207, 255))
    draw.rounded_rectangle((x - 34 * scale, y - 74 * scale, x + 34 * scale, y - 4 * scale), radius=int(16 * scale), fill=(193, 113, 75, 255))
    draw.ellipse((x - 31 * scale, y - 86 * scale, x + 31 * scale, y - 63 * scale), fill=(108, 69, 44, 255))
    draw.arc((x + 20 * scale, y - 64 * scale, x + 62 * scale, y - 24 * scale), 280, 110, fill=(193, 113, 75, 255), width=max(2, int(9 * scale)))
    for i in range(3):
        draw.arc((x - 24 * scale + i * 15 * scale, y - 125 * scale, x - 4 * scale + i * 15 * scale, y - 82 * scale), 200, 320, fill=(255, 247, 233, 135), width=max(2, int(5 * scale)))


def _open_book(draw: ImageDraw.ImageDraw, x: int, y: int, scale: float) -> None:
    draw.polygon([(x - 92 * scale, y - 46 * scale), (x, y - 20 * scale), (x, y + 56 * scale), (x - 92 * scale, y + 34 * scale)], fill=(250, 238, 219, 255))
    draw.polygon([(x + 92 * scale, y - 46 * scale), (x, y - 20 * scale), (x, y + 56 * scale), (x + 92 * scale, y + 34 * scale)], fill=(245, 227, 203, 255))
    draw.line((x, y - 20 * scale, x, y + 56 * scale), fill=(156, 112, 82, 255), width=max(2, int(4 * scale)))
    for i in range(4):
        yy = y - 16 * scale + i * 13 * scale
        draw.line((x - 76 * scale, yy, x - 14 * scale, yy + 16 * scale), fill=(194, 165, 137, 190), width=max(2, int(3 * scale)))
        draw.line((x + 14 * scale, yy + 16 * scale, x + 76 * scale, yy), fill=(194, 165, 137, 190), width=max(2, int(3 * scale)))


def _clouds(layer: Image.Image, rng: random.Random, width: int, height: int, color=(255, 247, 233)) -> None:
    draw = ImageDraw.Draw(layer)
    for _ in range(4):
        x = rng.randint(-80, width)
        y = rng.randint(120, int(height * 0.32))
        s = rng.uniform(0.7, 1.3)
        for dx, dy, rx, ry in ((0, 0, 120, 42), (-78, 20, 86, 32), (72, 18, 92, 34), (-20, -28, 64, 34)):
            draw.ellipse((x + (dx - rx) * s, y + (dy - ry) * s, x + (dx + rx) * s, y + (dy + ry) * s), fill=color + (90,))


def render_storybook_scene(
    visual: str,
    out_path: Path,
    *,
    width: int = 1080,
    height: int = 1920,
    index: int = 0,
) -> Path:
    """Draw an original, grounded, hand-painted-style scene from a visual description.

    This is the built-in illustration engine. It deliberately uses simple shapes and
    warm paper-like gradients so no external image model or real-person likeness is needed.
    """
    text = (visual or "a quiet ordinary moment").lower()
    rng = random.Random(_seed(text, index))
    palette = _palette(text)
    size = (width, height)
    image = _gradient(size, palette["top"], palette["bottom"])

    # Sun or moon.
    sun_x = width * rng.choice([0.22, 0.72, 0.8])
    sun_y = height * rng.uniform(0.18, 0.3)
    sun_r = width * 0.095
    sun_layer, sun_draw = _layer(size)
    sun_draw.ellipse((sun_x - sun_r * 1.8, sun_y - sun_r * 1.8, sun_x + sun_r * 1.8, sun_y + sun_r * 1.8), fill=palette["sun"] + (48,))
    sun_draw.ellipse((sun_x - sun_r, sun_y - sun_r, sun_x + sun_r, sun_y + sun_r), fill=palette["sun"] + (245,))
    image = Image.alpha_composite(image, _blur(sun_layer, 18))

    if any(word in text for word in ("night", "star", "moon")):
        stars, star_draw = _layer(size)
        for _ in range(70):
            sx, sy = rng.randint(20, width - 20), rng.randint(40, int(height * 0.45))
            sr = rng.uniform(1.5, 4.5)
            star_draw.ellipse((sx - sr, sy - sr, sx + sr, sy + sr), fill=(255, 244, 211, rng.randint(110, 230)))
        image = Image.alpha_composite(image, stars)

    if any(word in text for word in ("cloud", "sky", "rain", "monsoon", "morning")):
        cloud_layer, _ = _layer(size)
        _clouds(cloud_layer, rng, width, height)
        image = Image.alpha_composite(image, _blur(cloud_layer, 20))

    # Layered hills.
    hills, hd = _layer(size)
    base_y = int(height * 0.64)
    hd.ellipse((-width * 0.45, base_y, width * 0.65, base_y + height * 0.55), fill=palette["hill2"] + (235,))
    hd.ellipse((width * 0.28, base_y + 30, width * 1.45, base_y + height * 0.68), fill=palette["hill"] + (245,))
    hd.rectangle((0, int(height * 0.78), width, height), fill=palette["hill"] + (255,))
    image = Image.alpha_composite(image, _blur(hills, 3))

    # House / window / room scene.
    if any(word in text for word in ("house", "home", "room", "window", "kitchen", "door", "balcony", "veranda")):
        house_layer, hdraw = _layer(size)
        _house(hdraw, width, height, int(width * rng.choice([0.12, 0.5])), int(height * 0.47), rng.uniform(0.85, 1.08), palette)
        image = Image.alpha_composite(image, _blur(house_layer, 1))

    # Trees, garden and plants.
    if any(word in text for word in ("tree", "garden", "plant", "flower", "park", "forest", "balcony")):
        garden, gd = _layer(size)
        for i in range(4):
            _tree(gd, int(width * (0.12 + i * 0.25) + rng.randint(-30, 30)), int(height * 0.82 + rng.randint(-30, 30)), rng.uniform(0.7, 1.05), palette["hill"])
        for _ in range(22):
            fx, fy = rng.randint(20, width - 20), rng.randint(int(height * 0.78), height - 30)
            fr = rng.uniform(3, 8)
            gd.ellipse((fx - fr, fy - fr, fx + fr, fy + fr), fill=rng.choice([(245, 190, 120, 230), (244, 225, 190, 230), (205, 112, 96, 220)]))
        image = Image.alpha_composite(image, _blur(garden, 1))

    # Water / river / sea.
    if any(word in text for word in ("river", "lake", "sea", "water", "pond")):
        water, wd = _layer(size)
        wd.ellipse((-width * 0.2, int(height * 0.68), width * 1.2, int(height * 1.05)), fill=(112, 157, 159, 190))
        for i in range(9):
            yy = int(height * 0.76 + i * 22)
            wd.arc((rng.randint(-100, 100), yy, width + rng.randint(-100, 100), yy + 70), 195, 345, fill=(224, 235, 224, 100), width=4)
        image = Image.alpha_composite(image, _blur(water, 2))

    # Path / road.
    if any(word in text for word in ("road", "path", "walk", "street", "station")):
        path_layer, pd = _layer(size)
        pd.polygon([(width * 0.42, height), (width * 0.58, height), (width * 0.53, int(height * 0.68)), (width * 0.47, int(height * 0.68))], fill=(214, 185, 151, 180))
        image = Image.alpha_composite(image, _blur(path_layer, 5))

    # Foreground table, chai, book, lamp.
    foreground, fd = _layer(size)
    if any(word in text for word in ("table", "chai", "tea", "cup", "breakfast", "food", "kitchen", "dinner")):
        fd.rounded_rectangle((-40, int(height * 0.78), width + 40, height + 60), radius=40, fill=(133, 86, 60, 235))
        _cup(fd, int(width * 0.68), int(height * 0.76), 1.25)
        if "food" in text or "breakfast" in text or "dinner" in text:
            fd.ellipse((width * 0.18, height * 0.75, width * 0.45, height * 0.79), fill=(238, 214, 183, 255))
    if any(word in text for word in ("book", "read", "study", "letter", "write", "diary")):
        _open_book(fd, int(width * 0.3), int(height * 0.82), 1.35)
    if any(word in text for word in ("lamp", "light", "lantern", "candle")):
        lx, ly = int(width * 0.82), int(height * 0.68)
        fd.ellipse((lx - 90, ly - 150, lx + 90, ly + 30), fill=(255, 214, 132, 45))
        fd.polygon([(lx - 38, ly - 80), (lx + 38, ly - 80), (lx + 58, ly + 10), (lx - 58, ly + 10)], fill=(248, 208, 132, 240))
        fd.line((lx, ly - 100, lx, ly - 160), fill=(104, 70, 50, 255), width=6)
    if any(word in text for word in ("rain", "monsoon", "umbrella")):
        for _ in range(70):
            rx, ry = rng.randint(-40, width), rng.randint(0, int(height * 0.8))
            fd.line((rx, ry, rx - 16, ry + rng.randint(36, 80)), fill=(230, 240, 245, 95), width=2)
    if any(word in text for word in ("bird", "sky", "morning")):
        for _ in range(4):
            bx, by = rng.randint(120, width - 120), rng.randint(160, int(height * 0.34))
            s = rng.uniform(0.6, 1.0)
            fd.arc((bx - 28 * s, by - 12 * s, bx, by + 14 * s), 200, 340, fill=(73, 73, 82, 190), width=4)
            fd.arc((bx, by - 12 * s, bx + 28 * s, by + 14 * s), 200, 340, fill=(73, 73, 82, 190), width=4)
    image = Image.alpha_composite(image, foreground)

    # Soft paper grain and a warm vignette.
    noise = Image.effect_noise(size, 16).convert("L")
    grain = Image.merge("RGBA", (noise, noise, noise, Image.new("L", size, 18)))
    image = Image.alpha_composite(image, grain)
    vignette, vd = _layer(size)
    step = max(12, min(width, height) // 30)
    for i in range(6):
        inset = i * step
        if width - 2 * inset <= 0 or height - 2 * inset <= 0:
            break
        vd.rectangle((inset, inset, width - inset, height - inset), outline=(50, 30, 20, 14), width=max(10, step // 2))
    image = Image.alpha_composite(image, _blur(vignette, 60))
    out_path.parent.mkdir(parents=True, exist_ok=True)
    image.convert("RGB").save(out_path, "JPEG", quality=92)
    return out_path
