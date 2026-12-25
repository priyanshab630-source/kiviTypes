from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.models import MoodCategory

MOODS = [
    ("happy", "Happy", "खुशी", "😊", "#F2C66D"),
    ("excited", "Excited", "उत्साह", "🤩", "#FFB45E"),
    ("relaxed", "Relaxed", "सुकून", "😌", "#A9C5A0"),
    ("loved", "Loved", "प्यार", "🥰", "#F3A6A6"),
    ("grateful", "Grateful", "आभार", "🥹", "#E7B56F"),
    ("okay", "Okay", "ठीक", "🙂", "#C9C3B8"),
    ("tired", "Tired", "थकान", "🥱", "#B7A9CB"),
    ("stressed", "Stressed", "तनाव", "😣", "#D98D7C"),
    ("sad", "Sad", "उदास", "😔", "#8FA8C7"),
    ("anxious", "Anxious", "बेचैनी", "😟", "#C5A585"),
    ("angry", "Angry", "गुस्सा", "😠", "#D97C6E"),
    ("lonely", "Lonely", "अकेलापन", "🥺", "#AA9CC2"),
]


def seed_mood_categories(db: Session) -> None:
    existing = {c.code for c in db.scalars(select(MoodCategory)).all()}
    for index, (code, label, label_hi, emoji, color) in enumerate(MOODS):
        if code not in existing:
            db.add(
                MoodCategory(
                    code=code,
                    label=label,
                    label_hi=label_hi,
                    emoji=emoji,
                    color=color,
                    sort_order=index,
                )
            )
    db.commit()


def mood_map(db: Session) -> dict[str, MoodCategory]:
    return {c.code: c for c in db.scalars(select(MoodCategory).order_by(MoodCategory.sort_order)).all()}
