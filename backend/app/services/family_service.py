from __future__ import annotations

import re
import secrets
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.models import (
    FamilyCircle,
    FamilyInvitation,
    FamilyMember,
    MoodCheckin,
    Notification,
    User,
    UserProfile,
)
from app.services.birthday_service import ensure_birthday
from app.services.presenters import family_out, invitation_out, member_out, user_card


def active_member(db: Session, family_id: str, user_id: str) -> FamilyMember | None:
    return db.scalar(
        select(FamilyMember).where(
            FamilyMember.family_circle_id == family_id,
            FamilyMember.user_id == user_id,
            FamilyMember.status == "active",
        )
    )


def require_admin(db: Session, family_id: str, user_id: str) -> FamilyMember:
    member = active_member(db, family_id, user_id)
    if member is None:
        raise HTTPException(status_code=403, detail="You are not a member of this family circle.")
    if member.role != "admin":
        raise HTTPException(status_code=403, detail="Only a family circle admin can do this.")
    return member


def create_family(db: Session, user: User, name: str, description: str | None) -> FamilyCircle:
    family = FamilyCircle(name=name.strip(), description=(description or "").strip()[:240] or None, created_by_id=user.id)
    db.add(family)
    db.flush()
    db.add(FamilyMember(family_circle_id=family.id, user_id=user.id, role="admin", status="active"))
    ensure_birthday(db, family.id, user.id)
    db.commit()
    db.refresh(family)
    return family


def list_families(db: Session, user_id: str) -> list[FamilyCircle]:
    rows = db.scalars(
        select(FamilyCircle)
        .join(FamilyMember, FamilyMember.family_circle_id == FamilyCircle.id)
        .where(FamilyMember.user_id == user_id, FamilyMember.status == "active")
        .order_by(FamilyCircle.created_at)
    ).all()
    return rows


def get_family_for_member(db: Session, family_id: str, user_id: str) -> FamilyCircle:
    family = db.get(FamilyCircle, family_id)
    if family is None:
        raise HTTPException(status_code=404, detail="Family circle not found.")
    if active_member(db, family_id, user_id) is None:
        raise HTTPException(status_code=403, detail="You are not a member of this family circle.")
    return family


def update_family(db: Session, user: User, family_id: str, *, name: str | None, description: str | None) -> FamilyCircle:
    require_admin(db, family_id, user.id)
    family = db.get(FamilyCircle, family_id)
    assert family is not None
    if name is not None:
        family.name = name.strip()
    if description is not None:
        family.description = description.strip()[:240] or None
    db.commit()
    db.refresh(family)
    return family


JOIN_CODE_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"
JOIN_CODE_LENGTH = 8


def _generate_join_code(db: Session) -> str:
    for _ in range(20):
        code = "".join(secrets.choice(JOIN_CODE_ALPHABET) for _ in range(JOIN_CODE_LENGTH))
        taken = db.scalar(select(FamilyInvitation.id).where(FamilyInvitation.join_code == code))
        if taken is None:
            return code
    raise HTTPException(status_code=503, detail="Could not create a join code. Please try again.")


def _ensure_join_code(db: Session, invitation: FamilyInvitation) -> bool:
    if invitation.join_code:
        return False
    invitation.join_code = _generate_join_code(db)
    return True


def _normalize_join_code(value: str) -> str:
    return re.sub(r"[^A-Z0-9]", "", (value or "").upper())


def find_invitation(db: Session, token: str) -> FamilyInvitation | None:
    """Look an invitation up by its long link code or by its short join code."""
    token = (token or "").strip()
    if not token:
        return None
    invitation = db.scalar(select(FamilyInvitation).where(FamilyInvitation.code == token))
    if invitation is not None:
        return invitation
    normalized = _normalize_join_code(token)
    if not normalized:
        return None
    return db.scalar(select(FamilyInvitation).where(FamilyInvitation.join_code == normalized))


def create_invitation(
    db: Session,
    user: User,
    family_id: str,
    *,
    email: str | None,
    role: str,
    expires_hours: int,
) -> FamilyInvitation:
    require_admin(db, family_id, user.id)
    family = db.get(FamilyCircle, family_id)
    assert family is not None
    now = datetime.now(timezone.utc)
    invitation = FamilyInvitation(
        family_circle_id=family.id,
        invited_by_id=user.id,
        code=secrets.token_urlsafe(24),
        join_code=_generate_join_code(db),
        invited_email=(email or "").strip().lower() or None,
        role=role,
        expires_at=now + timedelta(hours=expires_hours),
    )
    db.add(invitation)
    db.commit()
    db.refresh(invitation)
    return invitation


def list_invitations(db: Session, user: User, family_id: str) -> list[FamilyInvitation]:
    require_admin(db, family_id, user.id)
    rows = db.scalars(
        select(FamilyInvitation)
        .where(FamilyInvitation.family_circle_id == family_id)
        .order_by(FamilyInvitation.created_at.desc())
    ).all()
    changed = False
    for invitation in rows:
        changed = _ensure_join_code(db, invitation) or changed
    if changed:
        db.commit()
    return rows


def revoke_invitation(db: Session, user: User, invitation_id: str) -> None:
    invitation = db.get(FamilyInvitation, invitation_id)
    if invitation is None:
        raise HTTPException(status_code=404, detail="Invitation not found.")
    require_admin(db, invitation.family_circle_id, user.id)
    if invitation.accepted_at:
        raise HTTPException(status_code=409, detail="An accepted invitation cannot be revoked.")
    invitation.revoked_at = datetime.now(timezone.utc)
    db.commit()


def invitation_preview(db: Session, code: str, user: User | None = None) -> dict:
    invitation = find_invitation(db, code)
    if invitation is None:
        raise HTTPException(status_code=404, detail="Invitation not found.")
    family = db.get(FamilyCircle, invitation.family_circle_id)
    assert family is not None
    now = datetime.now(timezone.utc)
    status = "valid"
    if invitation.revoked_at:
        status = "revoked"
    elif invitation.accepted_at:
        status = "accepted"
    elif invitation.expires_at <= now:
        status = "expired"
    inviter = user_card(db, invitation.invited_by_id)
    already_member = bool(user and active_member(db, family.id, user.id))
    return {
        "family_id": family.id,
        "family_name": family.name,
        "description": family.description,
        "inviter_name": inviter["display_name"],
        "status": status,
        "expires_at": invitation.expires_at.isoformat(),
        "requires_email": invitation.invited_email is not None,
        "already_member": already_member,
    }


def accept_invitation(db: Session, user: User, code: str) -> FamilyCircle:
    invitation = find_invitation(db, code)
    if invitation is None:
        raise HTTPException(status_code=404, detail="Invitation not found.")
    now = datetime.now(timezone.utc)
    if invitation.revoked_at:
        raise HTTPException(status_code=410, detail="This invitation was revoked.")
    if invitation.expires_at <= now:
        raise HTTPException(status_code=410, detail="This invitation has expired. Ask for a fresh link.")
    if invitation.invited_email and invitation.invited_email.lower() != user.email.lower():
        raise HTTPException(status_code=403, detail="This invitation was sent to a different email address.")
    existing = db.scalar(
        select(FamilyMember).where(
            FamilyMember.family_circle_id == invitation.family_circle_id,
            FamilyMember.user_id == user.id,
        )
    )
    if existing and existing.status == "active":
        if invitation.accepted_at is None:
            invitation.accepted_at = now
            invitation.accepted_by_id = user.id
            db.commit()
        family = db.get(FamilyCircle, invitation.family_circle_id)
        assert family is not None
        return family
    if invitation.accepted_at is not None:
        raise HTTPException(status_code=409, detail="This invitation has already been used.")
    if existing:
        existing.status = "active"
        existing.role = invitation.role
        existing.joined_at = now
    else:
        db.add(
            FamilyMember(
                family_circle_id=invitation.family_circle_id,
                user_id=user.id,
                role=invitation.role,
                status="active",
                joined_at=now,
            )
        )
    invitation.accepted_at = now
    invitation.accepted_by_id = user.id
    ensure_birthday(db, invitation.family_circle_id, user.id)
    family = db.get(FamilyCircle, invitation.family_circle_id)
    assert family is not None
    db.add(
        Notification(
            user_id=invitation.invited_by_id,
            family_circle_id=family.id,
            kind="family",
            title="Family circle update",
            body=f"{user_card(db, user.id)['display_name']} joined {family.name}.",
            action_url=f"/family/{family.id}",
        )
    )
    db.commit()
    return family


def members(db: Session, user: User, family_id: str) -> list[dict]:
    get_family_for_member(db, family_id, user.id)
    rows = db.scalars(
        select(FamilyMember)
        .where(FamilyMember.family_circle_id == family_id, FamilyMember.status == "active")
        .order_by(FamilyMember.joined_at)
    ).all()
    return [member_out(db, row) for row in rows]


def update_member(db: Session, user: User, family_id: str, member_id: str, *, role: str | None, status: str | None) -> dict:
    actor = require_admin(db, family_id, user.id)
    target = db.get(FamilyMember, member_id)
    if target is None or target.family_circle_id != family_id:
        raise HTTPException(status_code=404, detail="Family member not found.")
    if role is not None:
        if target.user_id == user.id and role != "admin":
            admins = db.scalars(
                select(FamilyMember).where(
                    FamilyMember.family_circle_id == family_id,
                    FamilyMember.role == "admin",
                    FamilyMember.status == "active",
                )
            ).all()
            if len(admins) <= 1:
                raise HTTPException(status_code=409, detail="A family circle needs at least one admin.")
        target.role = role
    if status is not None and status != "active":
        if target.user_id == user.id:
            raise HTTPException(status_code=409, detail="Leave the family circle from settings instead of removing yourself.")
        target.status = "removed"
        db.execute(
            MoodCheckin.__table__.update()
            .where(MoodCheckin.user_id == target.user_id, MoodCheckin.family_circle_id == family_id)
            .values(is_current=False)
        )
    elif status == "active":
        target.status = "active"
    db.commit()
    db.refresh(target)
    return member_out(db, target)


def leave_family(db: Session, user: User, family_id: str) -> None:
    member = active_member(db, family_id, user.id)
    if member is None:
        raise HTTPException(status_code=404, detail="You are not an active member of this family circle.")
    others = db.scalars(
        select(FamilyMember).where(
            FamilyMember.family_circle_id == family_id,
            FamilyMember.status == "active",
            FamilyMember.user_id != user.id,
        )
    ).all()
    if not others:
        db.delete(db.get(FamilyCircle, family_id))
        db.commit()
        return
    if member.role == "admin":
        admins = db.scalars(
            select(FamilyMember).where(
                FamilyMember.family_circle_id == family_id,
                FamilyMember.role == "admin",
                FamilyMember.status == "active",
            )
        ).all()
        if len(admins) <= 1:
            raise HTTPException(status_code=409, detail="Make another member an admin before you leave this family circle.")
    member.status = "left"
    db.execute(
        MoodCheckin.__table__.update()
        .where(MoodCheckin.user_id == user.id, MoodCheckin.family_circle_id == family_id)
        .values(is_current=False)
    )
    db.commit()
