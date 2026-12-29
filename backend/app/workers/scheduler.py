from __future__ import annotations

import logging
import time
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.time_utils import current_period, local_now, week_start_for
from app.db.session import SessionLocal
from app.models.models import (
    FamilyCircle,
    FamilyMember,
    FamilyQuestion,
    MoodReminder,
    User,
    UserProfile,
)
from app.services.ai_content import generate_weekly_question
from app.services.mood_service import ensure_daily_questions
from app.services.notification_service import create_gentle_nudges, create_notification, notify_birthdays

logger = logging.getLogger("dor.scheduler")
settings = get_settings()


def run_mood_reminder_cycle(db: Session) -> int:
    sent = 0
    now = datetime.now(timezone.utc)
    profiles = db.scalars(select(UserProfile).where(UserProfile.mood_reminders_enabled.is_(True))).all()
    for profile in profiles:
        user = db.get(User, profile.user_id)
        if user is None or not user.is_active or user.deleted_at is not None:
            continue
        local = local_now(profile.timezone)
        period = current_period(profile.timezone, now)
        if not period or period not in (profile.reminder_periods or []):
            continue
        rows = ensure_daily_questions(db, user, profile, local.date())
        row = next((r for r in rows if r.period == period), None)
        if row is None or row.sent_at is not None:
            continue
        row.sent_at = now
        create_notification(
            db,
            user_id=user.id,
            family_circle_id=None,
            kind="mood_reminder",
            title=f"Aaj ka mood · {period.title()}",
            body=row.question_text,
            action_url=f"/mood?period={period}",
        )
        db.commit()
        sent += 1
    return sent


def ensure_weekly_questions(db: Session) -> int:
    created = 0
    week_start = week_start_for(datetime.now(timezone.utc).date())
    families = db.scalars(select(FamilyCircle)).all()
    for family in families:
        existing = db.scalar(
            select(FamilyQuestion).where(
                FamilyQuestion.family_circle_id == family.id,
                FamilyQuestion.week_start == week_start,
            )
        )
        if existing:
            continue
        admin = db.scalar(
            select(FamilyMember).where(
                FamilyMember.family_circle_id == family.id,
                FamilyMember.status == "active",
                FamilyMember.role == "admin",
            )
        )
        if admin is None:
            continue
        profile = db.get(UserProfile, admin.user_id)
        recent = db.scalars(
            select(FamilyQuestion.question_text)
            .where(FamilyQuestion.family_circle_id == family.id)
            .order_by(FamilyQuestion.week_start.desc())
            .limit(4)
        ).all()
        question, generated_by = generate_weekly_question(
            family.name, list(recent), profile.preferred_language if profile else "en-IN"
        )
        db.add(
            FamilyQuestion(
                family_circle_id=family.id,
                question_text=question,
                week_start=week_start,
                generated_by=generated_by,
            )
        )
        db.commit()
        created += 1
    return created


def run_cycle(db: Session | None = None) -> dict:
    own = db is None
    db = db or SessionLocal()
    result = {"mood_reminders": 0, "gentle_nudges": 0, "weekly_questions": 0, "birthday_notifications": 0}
    try:
        result["mood_reminders"] = run_mood_reminder_cycle(db)
        result["gentle_nudges"] = create_gentle_nudges(db)
        result["birthday_notifications"] = notify_birthdays(db)
        db.commit()
        result["weekly_questions"] = ensure_weekly_questions(db)
        return result
    finally:
        if own:
            db.close()


def main() -> None:
    logging.basicConfig(level=logging.INFO)
    logger.info("DOR scheduler started")
    while True:
        try:
            logger.info("Scheduler cycle: %s", run_cycle())
        except Exception:
            logger.exception("Scheduler cycle failed")
        time.sleep(settings.scheduler_interval_seconds)


if __name__ == "__main__":
    main()
