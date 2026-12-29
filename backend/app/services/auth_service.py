from __future__ import annotations

import hashlib
import logging
import re
import smtplib
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import (
    TokenError,
    create_access_token,
    decode_access_token,
    hash_password,
    hash_reset_token,
    new_reset_token,
    verify_password,
)
from app.integrations.storage import StorageError, get_storage
from app.models.models import (
    Birthday,
    FamilyCircle,
    FamilyMember,
    MediaAsset,
    PasswordResetToken,
    RevokedToken,
    User,
    UserProfile,
)
from app.services.birthday_service import ensure_birthday

logger = logging.getLogger("dor.auth")
settings = get_settings()
storage = get_storage()
LANGUAGE_RE = re.compile(r"^[a-z]{2,3}(-[A-Za-z]{2,4})?$")


def normalize_email(email: str) -> str:
    return email.strip().lower()


def register(db: Session, *, email: str, password: str, display_name: str, preferred_language: str | None = None) -> tuple[User, str]:
    email = normalize_email(email)
    existing = db.scalar(select(User).where(User.email == email))
    if existing is not None:
        raise HTTPException(status_code=409, detail="An account with this email already exists.")
    user = User(email=email, password_hash=hash_password(password))
    db.add(user)
    db.flush()
    db.add(UserProfile(user_id=user.id, display_name=display_name.strip()[:80], preferred_language=(preferred_language if preferred_language and LANGUAGE_RE.match(preferred_language) else "en-IN")))
    db.commit()
    db.refresh(user)
    token, _, _ = create_access_token(user.id)
    return user, token


def authenticate(db: Session, *, email: str, password: str) -> tuple[User, str]:
    user = db.scalar(select(User).where(User.email == normalize_email(email)))
    if user is None or user.deleted_at is not None or not user.is_active or not verify_password(password, user.password_hash):
        raise HTTPException(status_code=401, detail="Email or password is incorrect.")
    token, _, _ = create_access_token(user.id)
    return user, token


def revoke_token(db: Session, token: str) -> None:
    try:
        payload = decode_access_token(token)
    except TokenError:
        return
    if db.get(RevokedToken, payload["jti"]) is None:
        db.add(
            RevokedToken(
                jti=payload["jti"],
                user_id=payload["sub"],
                expires_at=datetime.fromtimestamp(payload["exp"], tz=timezone.utc),
            )
        )
        db.commit()


def _send_reset_email(to_email: str, raw_token: str) -> bool:
    if not settings.smtp_host:
        return False
    message = EmailMessage()
    message["Subject"] = "Reset your DOR password"
    message["From"] = settings.smtp_from
    message["To"] = to_email
    link = f"{settings.frontend_url.rstrip('/')}/reset-password?token={raw_token}"
    message.set_content(
        "Someone asked to reset the password for your DOR account.\n\n"
        f"Open this link within {settings.reset_token_minutes} minutes:\n{link}\n\n"
        "If this wasn't you, you can ignore this email."
    )
    try:
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=20) as server:
            if settings.smtp_starttls:
                server.starttls()
            if settings.smtp_username:
                server.login(settings.smtp_username, settings.smtp_password or "")
            server.send_message(message)
        return True
    except Exception as exc:
        logger.warning("Password reset email could not be sent: %s", type(exc).__name__)
        return False


def forgot_password(db: Session, email: str) -> str | None:
    user = db.scalar(select(User).where(User.email == normalize_email(email)))
    raw: str | None = None
    if user is not None and user.deleted_at is None:
        raw, token_hash = new_reset_token()
        db.add(
            PasswordResetToken(
                user_id=user.id,
                token_hash=token_hash,
                expires_at=datetime.now(timezone.utc) + timedelta(minutes=settings.reset_token_minutes),
            )
        )
        db.commit()
        sent = _send_reset_email(user.email, raw)
        if not sent:
            logger.info("Password reset requested for %s; configure SMTP or use RESET_TOKEN_ECHO in development.", user.email)
    if raw and (settings.reset_token_echo or settings.debug):
        return raw
    return None


def reset_password(db: Session, token: str, new_password: str) -> None:
    token_hash = hash_reset_token(token)
    row = db.scalar(select(PasswordResetToken).where(PasswordResetToken.token_hash == token_hash))
    now = datetime.now(timezone.utc)
    if row is None or row.used_at is not None or row.expires_at <= now:
        raise HTTPException(status_code=400, detail="This reset link is invalid or has expired.")
    user = db.get(User, row.user_id)
    if user is None:
        raise HTTPException(status_code=400, detail="This reset link is invalid or has expired.")
    user.password_hash = hash_password(new_password)
    row.used_at = now
    db.commit()


def update_profile(db: Session, user: User, profile: UserProfile, payload) -> UserProfile:
    if payload.display_name is not None:
        profile.display_name = payload.display_name.strip()[:80]
    if payload.preferred_language is not None:
        if not LANGUAGE_RE.match(payload.preferred_language):
            raise HTTPException(status_code=422, detail="Use a valid language code such as en-IN or hi-IN.")
        profile.preferred_language = payload.preferred_language
    if payload.timezone is not None:
        try:
            ZoneInfo(payload.timezone)
        except (ZoneInfoNotFoundError, ValueError) as exc:
            raise HTTPException(status_code=422, detail="Use a valid IANA timezone such as Asia/Kolkata.") from exc
        profile.timezone = payload.timezone
    if payload.birthday is not None:
        if payload.birthday > datetime.now(timezone.utc).date():
            raise HTTPException(status_code=422, detail="Birthday cannot be in the future.")
        profile.birthday = payload.birthday
        memberships = db.scalars(
            select(FamilyMember).where(FamilyMember.user_id == user.id, FamilyMember.status == "active")
        ).all()
        for membership in memberships:
            ensure_birthday(db, membership.family_circle_id, user.id)
    if payload.bio is not None:
        profile.bio = payload.bio.strip()[:280] or None
    if payload.avatar_asset_id is not None:
        asset = db.get(MediaAsset, payload.avatar_asset_id)
        if asset is None or asset.deleted_at is not None:
            raise HTTPException(status_code=404, detail="Profile picture not found.")
        if asset.user_id != user.id:
            raise HTTPException(status_code=403, detail="You can only use your own profile picture.")
        if asset.kind not in ("avatar", "image"):
            raise HTTPException(status_code=422, detail="Profile picture must be an image.")
        profile.avatar_asset_id = asset.id
    if payload.mood_reminders_enabled is not None:
        profile.mood_reminders_enabled = payload.mood_reminders_enabled
    if payload.reminder_periods is not None:
        profile.reminder_periods = list(dict.fromkeys(payload.reminder_periods))
    if payload.onboarded:
        profile.onboarded_at = profile.onboarded_at or datetime.now(timezone.utc)
    db.commit()
    db.refresh(profile)
    return profile


def delete_account(db: Session, user: User) -> None:
    memberships = db.scalars(
        select(FamilyMember).where(FamilyMember.user_id == user.id, FamilyMember.status == "active")
    ).all()
    for member in memberships:
        if member.role != "admin":
            continue
        others = db.scalars(
            select(FamilyMember).where(
                FamilyMember.family_circle_id == member.family_circle_id,
                FamilyMember.status == "active",
                FamilyMember.user_id != user.id,
            )
        ).all()
        if others:
            raise HTTPException(
                status_code=409,
                detail="You are the only admin of a family circle with other members. Make another member admin before deleting your account.",
            )
    assets = db.scalars(select(MediaAsset).where(MediaAsset.user_id == user.id)).all()
    for asset in assets:
        try:
            storage.delete(asset.storage_key)
        except StorageError:
            pass
    db.delete(user)
    db.commit()
