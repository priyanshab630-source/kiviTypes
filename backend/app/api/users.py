from __future__ import annotations

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_profile
from app.db.session import get_db
from app.models.models import User
from app.schemas.schemas import ProfileUpdateIn
from app.services import auth_service
from app.services.presenters import user_me

router = APIRouter(prefix="/api/users", tags=["users"])


@router.get("/me")
def get_me(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return user_me(db, user)


@router.put("/me")
def update_me(payload: ProfileUpdateIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    profile = get_profile(db, user.id)
    auth_service.update_profile(db, user, profile, payload)
    return user_me(db, user)


@router.delete("/me", status_code=status.HTTP_204_NO_CONTENT)
def delete_me(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    auth_service.delete_account(db, user)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
