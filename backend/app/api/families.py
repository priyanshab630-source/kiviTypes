from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_optional_user, get_profile
from app.core.config import get_settings
from app.db.session import get_db
from app.models.models import User
from app.schemas.schemas import FamilyCreateIn, FamilyMemberUpdateIn, FamilyUpdateIn, InviteIn
from app.services import family_service
from app.services.presenters import family_out, invitation_out, member_out

router = APIRouter(prefix="/api", tags=["families"])
settings = get_settings()


@router.post("/families", status_code=status.HTTP_201_CREATED)
def create_family(payload: FamilyCreateIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    family = family_service.create_family(db, user, payload.name, payload.description)
    profile = get_profile(db, user.id)
    profile.onboarded_at = profile.onboarded_at or datetime.now(timezone.utc)
    db.commit()
    return family_out(db, family, user.id)


@router.get("/families")
def list_families(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return {"items": [family_out(db, f, user.id) for f in family_service.list_families(db, user.id)]}


@router.get("/families/{family_id}")
def get_family(family_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    family = family_service.get_family_for_member(db, family_id, user.id)
    return family_out(db, family, user.id)


@router.patch("/families/{family_id}")
def update_family(family_id: str, payload: FamilyUpdateIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    family = family_service.update_family(db, user, family_id, name=payload.name, description=payload.description)
    return family_out(db, family, user.id)


@router.get("/families/{family_id}/members")
def list_members(family_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return {"items": family_service.members(db, user, family_id)}


@router.patch("/families/{family_id}/members/{member_id}")
def update_member(family_id: str, member_id: str, payload: FamilyMemberUpdateIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return family_service.update_member(db, user, family_id, member_id, role=payload.role, status=payload.status)


@router.post("/families/{family_id}/invite", status_code=status.HTTP_201_CREATED)
def invite(family_id: str, payload: InviteIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    invitation = family_service.create_invitation(
        db, user, family_id, email=str(payload.email) if payload.email else None, role=payload.role, expires_hours=payload.expires_hours
    )
    family = family_service.get_family_for_member(db, family_id, user.id)
    data = invitation_out(invitation, family)
    data["invite_url"] = f"{settings.frontend_url.rstrip('/')}/join/{invitation.code}"
    return data


@router.get("/families/{family_id}/invitations")
def invitations(family_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    family = family_service.get_family_for_member(db, family_id, user.id)
    rows = family_service.list_invitations(db, user, family_id)
    items = []
    for row in rows:
        data = invitation_out(row, family)
        data["invite_url"] = f"{settings.frontend_url.rstrip('/')}/join/{row.code}"
        items.append(data)
    return {"items": items}


@router.delete("/families/{family_id}/invitations/{invitation_id}", status_code=status.HTTP_204_NO_CONTENT)
def revoke_invitation(family_id: str, invitation_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    family_service.revoke_invitation(db, user, invitation_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/families/{family_id}/leave", status_code=status.HTTP_204_NO_CONTENT)
def leave_family(family_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    family_service.leave_family(db, user, family_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/invitations/{code}")
def invitation_preview(code: str, user: User | None = Depends(get_optional_user), db: Session = Depends(get_db)):
    return family_service.invitation_preview(db, code, user)


@router.post("/invitations/{code}/accept")
def accept_invitation(code: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    family = family_service.accept_invitation(db, user, code)
    profile = get_profile(db, user.id)
    profile.onboarded_at = profile.onboarded_at or datetime.now(timezone.utc)
    db.commit()
    return family_out(db, family, user.id)
