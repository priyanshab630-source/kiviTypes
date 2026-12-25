from __future__ import annotations

import mimetypes

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Response, UploadFile, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.config import get_settings
from app.db.session import get_db
from app.integrations.storage import StorageError, get_storage
from app.models.models import FamilyMember, MediaAsset, User
from app.services import media_service
from app.services.presenters import media_out

router = APIRouter(prefix="/api/media", tags=["media"])
settings = get_settings()
storage = get_storage()


@router.get("/file/{key:path}")
def serve_local_file(key: str, expires: int = Query(...), sig: str = Query(...)):
    if storage.backend != "local":
        raise HTTPException(status_code=404, detail="Not found.")
    if not storage.verify_local(key, expires, sig):
        raise HTTPException(status_code=403, detail="This media link is invalid or has expired.")
    try:
        data = storage.read(key)
    except StorageError as exc:
        raise HTTPException(status_code=404, detail="Media file not found.") from exc
    content_type = mimetypes.guess_type(key)[0] or "application/octet-stream"
    return Response(content=data, media_type=content_type, headers={"Cache-Control": "private, max-age=300"})


@router.post("/upload", status_code=status.HTTP_201_CREATED)
async def upload_media(
    file: UploadFile = File(...),
    family_id: str | None = Form(default=None),
    kind: str | None = Form(default=None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    limit = settings.max_upload_mb * 1024 * 1024
    data = await file.read(limit + 1)
    if len(data) > limit:
        raise HTTPException(status_code=413, detail=f"Files can be up to {settings.max_upload_mb} MB.")
    asset = media_service.save_media(
        db,
        user,
        data=data,
        filename=file.filename or "upload",
        content_type=file.content_type,
        family_id=family_id or None,
        kind=kind or None,
    )
    return media_out(asset)


@router.get("/{asset_id}")
def get_media(asset_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    asset = db.get(MediaAsset, asset_id)
    if asset is None or asset.deleted_at is not None:
        raise HTTPException(status_code=404, detail="Media file not found.")
    if asset.user_id != user.id:
        if not asset.family_circle_id:
            raise HTTPException(status_code=403, detail="You cannot view this media file.")
        member = db.query(FamilyMember).filter(
            FamilyMember.family_circle_id == asset.family_circle_id,
            FamilyMember.user_id == user.id,
            FamilyMember.status == "active",
        ).first()
        if member is None:
            raise HTTPException(status_code=403, detail="You cannot view this media file.")
    return media_out(asset)


@router.delete("/{asset_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_media(asset_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    media_service.delete_asset(db, user, asset_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
