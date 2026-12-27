from __future__ import annotations

from app.integrations.storybook import render_storybook_scene
from app.integrations.video import generate_storybook_video
from app.services.ai_content import _story_scene_safe


def test_storybook_scene_moderation():
    assert _story_scene_safe("A warm cup of chai on a wooden table")
    assert not _story_scene_safe("A violent scene with a weapon and blood")


def test_storybook_illustrations_and_reel(tmp_path):
    scenes = [
        ("Morning sun through a window, chai on a wooden table and plants nearby", "Chai in the morning light", 4.0),
        ("A small house with a warm window, trees in the garden and birds in the sky", "The house woke up slowly", 4.0),
        ("An evening lamp, an open book and rain outside the window", "A quiet evening with a book", 4.0),
    ]
    rendered = []
    for index, (visual, caption, duration) in enumerate(scenes):
        path = tmp_path / f"scene_{index}.jpg"
        render_storybook_scene(visual, path, width=540, height=960, index=index)
        assert path.stat().st_size > 10_000
        rendered.append({"path": str(path), "caption": caption, "duration": duration})
    out = tmp_path / "storybook.mp4"
    duration = generate_storybook_video(
        out_path=out,
        scenes=rendered,
        title="A quiet day",
        narrative="A small morning. A quiet evening.",
        opening_text="A little story from today",
        closing_text="Until the next little moment",
        date_label="27 Dec 2026",
    )
    assert out.stat().st_size > 50_000
    assert 15 <= duration <= 30
