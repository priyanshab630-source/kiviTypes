from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.models import (
    Birthday,
    DailyUpdate,
    FamilyMember,
    MoodCheckin,
    Notification,
    UserProfile,
)
from app.services.presenters import user_card
from app.core.time_utils import local_now


def create_notification(
    db: Session,
    *,
    user_id: str,
    family_circle_id: str | None,
    kind: str,
    title: str,
    body: str,
    action_url: str | None = None,
    dedupe_hours: int | None = None,
) -> Notification | None:
    if dedupe_hours:
        since = datetime.now(timezone.utc) - timedelta(hours=dedupe_hours)
        existing = db.scalar(
            select(Notification).where(
                Notification.user_id == user_id,
                Notification.kind == kind,
                Notification.action_url == action_url,
                Notification.created_at >= since,
            )
        )
        if existing:
            return None
    notification = Notification(
        user_id=user_id,
        family_circle_id=family_circle_id,
        kind=kind,
        title=title,
        body=body,
        action_url=action_url,
    )
    db.add(notification)
    return notification


def active_family_members(db: Session, family_id: str, exclude: str | None = None) -> list[FamilyMember]:
    rows = db.scalars(
        select(FamilyMember).where(
            FamilyMember.family_circle_id == family_id,
            FamilyMember.status == "active",
        )
    ).all()
    return [row for row in rows if row.user_id != exclude]


def notify_family_about_update(db: Session, update: DailyUpdate) -> int:
    author = user_card(db, update.user_id)["display_name"]
    created = 0
    for member in active_family_members(db, update.family_circle_id, exclude=update.user_id):
        n = create_notification(
            db,
            user_id=member.user_id,
            family_circle_id=update.family_circle_id,
            kind="connection",
            title="Ek chhota moment",
            body=f"{author} shared a little moment today. Go see it.",
            action_url=f"/feed?update={update.id}",
        )
        created += 1 if n else 0
    return created


def notify_family_about_mood(db: Session, checkin: MoodCheckin) -> int:
    author = user_card(db, checkin.user_id)["display_name"]
    created = 0
    for member in active_family_members(db, checkin.family_circle_id, exclude=checkin.user_id):
        n = create_notification(
            db,
            user_id=member.user_id,
            family_circle_id=checkin.family_circle_id,
            kind="connection",
            title="Aaj ka mood",
            body=f"{author} updated their mood. Maybe send them a little hello.",
            action_url=f"/mood?family={checkin.family_circle_id}&member={checkin.user_id}",
        )
        created += 1 if n else 0
    return created


def notify_mood_reaction(db: Session, checkin: MoodCheckin, reactor_id: str, emoji: str, message: str | None) -> None:
    if reactor_id == checkin.user_id:
        return
    reactor = user_card(db, reactor_id)["display_name"]
    body = f"{reactor} sent {emoji}" + (f": {message}" if message else " to your mood.")
    create_notification(
        db,
        user_id=checkin.user_id,
        family_circle_id=checkin.family_circle_id,
        kind="reaction",
        title="A little support",
        body=body,
        action_url=f"/mood?family={checkin.family_circle_id}&member={checkin.user_id}",
    )


def notify_video_ready(db: Session, video) -> int:
    author = user_card(db, video.user_id)["display_name"]
    created = 0
    for member in active_family_members(db, video.family_circle_id, exclude=video.user_id):
        n = create_notification(
            db,
            user_id=member.user_id,
            family_circle_id=video.family_circle_id,
            kind="memory",
            title="A new memory is ready",
            body=f"{author} shared a new family memory video. Take a quiet moment to watch it.",
            action_url=f"/feed?update={video.update_id}",
        )
        created += 1 if n else 0
    return created


def notify_birthdays(db: Session) -> int:
    """Create a birthday notification for every active family member once per day."""
    created = 0
    memberships = db.scalars(select(FamilyMember).where(FamilyMember.status == "active")).all()
    for member in memberships:
        profile = db.get(UserProfile, member.user_id)
        row = db.scalar(
            select(Birthday).where(
                Birthday.family_circle_id == member.family_circle_id,
                Birthday.user_id == member.user_id,
            )
        )
        birthday = row.birthday if row else (profile.birthday if profile else None)
        if birthday is None:
            continue
        today = local_now(profile.timezone if profile else None).date()
        if birthday.month != today.month or birthday.day != today.day:
            continue
        name = user_card(db, member.user_id)["display_name"]
        for recipient in active_family_members(db, member.family_circle_id):
            is_birthday_person = recipient.user_id == member.user_id
            n = create_notification(
                db,
                user_id=recipient.user_id,
                family_circle_id=member.family_circle_id,
                kind="birthday",
                title=f"Happy birthday, {name}!" if is_birthday_person else "Birthday today",
                body="Your family is thinking of you today." if is_birthday_person else f"Today is {name}'s birthday. Send them a little wish.",
                action_url=f"/birthdays?family={member.family_circle_id}&member={member.user_id}",
                dedupe_hours=20,
            )
            created += 1 if n else 0
    return created


def create_gentle_nudges(db: Session, *, days_silent: int = 3) -> int:
    """Non-guilting nudge for someone who has not shared a daily memory in a while."""
    since = datetime.now(timezone.utc) - timedelta(days=days_silent)
    created = 0
    memberships = db.scalars(select(FamilyMember).where(FamilyMember.status == "active")).all()
    for member in memberships:
        latest = db.scalar(
            select(func.max(DailyUpdate.published_at)).where(
                DailyUpdate.user_id == member.user_id,
                DailyUpdate.family_circle_id == member.family_circle_id,
                DailyUpdate.status == "published",
            )
        )
        joined = member.joined_at
        baseline = max(dt for dt in [latest, joined] if dt is not None)
        if baseline and baseline > since:
            continue
        n = create_notification(
            db,
            user_id=member.user_id,
            family_circle_id=member.family_circle_id,
            kind="gentle_nudge",
            title="A little hello?",
            body="You haven't shared a daily memory in a while. Want to tell your family about your day? No pressure.",
            action_url="/share",
            dedupe_hours=72,
        )
        created += 1 if n else 0
    return created


def unread_count(db: Session, user_id: str) -> int:
    return db.scalar(
        select(func.count()).select_from(Notification).where(
            Notification.user_id == user_id, Notification.is_read.is_(False)
        )
    ) or 0
