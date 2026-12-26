from __future__ import annotations

import uuid
from datetime import datetime, timezone

from fastapi import HTTPException, UploadFile
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.integrations.storage import StorageError, get_storage
from app.models.models import FamilyMember, MediaAsset, User
from app.utils.media import FFmpegUnavailable, extension_for, inspect_upload, normalize_content_type

settings = get_settings()
storage = get_storage()


def _check_family(db: Session, user_id: str, family_id: str | None) -> None:
    if not family_id:
        return
    member = db.query(FamilyMember).filter(
        FamilyMember.family_circle_id == family_id,
        FamilyMember.user_id == user_id,
        FamilyMember.status == "active",
    ).first()
    if member is None:
        raise HTTPException(status_code=403, detail="You are not a member of this family circle.")


def save_media(
    db: Session,
    user: User,
    *,
    data: bytes,
    filename: str,
    content_type: str | None,
    family_id: str | None = None,
    kind: str | None = None,
    is_generated: bool = False,
) -> MediaAsset:
    _check_family(db, user.id, family_id)
    content_type = normalize_content_type(content_type, filename)
    if kind == "avatar":
        if content_type not in ("image/jpeg", "image/png", "image/webp"):
            raise HTTPException(status_code=422, detail="Profile pictures must be JPG, PNG, or WebP images.")
        meta = inspect_upload(data, filename, content_type)
        meta["kind"] = "avatar"
    elif kind == "generated_audio":
        meta = {"kind": "audio", "width": None, "height": None, "duration_seconds": None}
    else:
        try:
            meta = inspect_upload(data, filename, content_type)
        except FFmpegUnavailable as exc:
            raise HTTPException(
                status_code=503,
                detail="The server cannot read audio or video files because ffmpeg is not installed. Install ffmpeg and restart the API.",
            ) from exc
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        if kind and kind not in (meta["kind"], "file"):
            raise HTTPException(status_code=422, detail="The file type does not match the selected media kind.")
    if not data:
        raise HTTPException(status_code=422, detail="The uploaded file is empty.")
    if len(data) > settings.max_upload_mb * 1024 * 1024:
        raise HTTPException(status_code=413, detail=f"Files can be up to {settings.max_upload_mb} MB.")
    extension = extension_for(content_type, filename)
    safe_name = f"{uuid.uuid4()}{extension}"
    if kind == "avatar":
        key = f"users/{user.id}/avatar/{safe_name}"
    elif family_id:
        key = f"families/{family_id}/users/{user.id}/{safe_name}"
    else:
        key = f"users/{user.id}/media/{safe_name}"
    try:
        storage.save(key, data, content_type)
    except StorageError as exc:
        raise HTTPException(status_code=503, detail="Media storage is temporarily unavailable.") from exc
    asset = MediaAsset(
        user_id=user.id,
        family_circle_id=family_id,
        kind=meta["kind"],
        original_filename=(filename or f"upload{extension}")[:255],
        content_type=content_type,
        size_bytes=len(data),
        storage_backend=storage.backend,
        storage_key=key,
        width=meta.get("width"),
        height=meta.get("height"),
        duration_seconds=meta.get("duration_seconds"),
        is_generated=is_generated,
    )
    db.add(asset)
    db.commit()
    db.refresh(asset)
    return asset


def save_generated_audio(db: Session, user: User, *, data: bytes, filename: str, family_id: str | None = None) -> MediaAsset:
    return save_media(
        db,
        user,
        data=data,
        filename=filename,
        content_type="audio/mpeg",
        family_id=family_id,
        kind="generated_audio",
        is_generated=True,
    )


def get_owned_asset(db: Session, user_id: str, asset_id: str) -> MediaAsset:
    asset = db.get(MediaAsset, asset_id)
    if asset is None or asset.deleted_at is not None:
        raise HTTPException(status_code=404, detail="Media file not found.")
    if asset.user_id != user_id:
        raise HTTPException(status_code=403, detail="You can only use your own media.")
    return asset


def delete_asset(db: Session, user: User, asset_id: str) -> None:
    asset = get_owned_asset(db, user.id, asset_id)
    try:
        storage.delete(asset.storage_key)
    except StorageError:
        pass
    asset.deleted_at = datetime.now(timezone.utc)
    db.commit()
