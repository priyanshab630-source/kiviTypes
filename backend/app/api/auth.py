from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy.orm import Session

from app.api.deps import bearer, get_current_user
from app.db.session import get_db
from app.models.models import User
from app.schemas.schemas import ForgotPasswordIn, LoginIn, RegisterIn, ResetPasswordIn
from app.services import auth_service
from app.services.presenters import user_me

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/register", status_code=status.HTTP_201_CREATED)
def register(payload: RegisterIn, db: Session = Depends(get_db)):
    user, token = auth_service.register(db, email=str(payload.email), password=payload.password, display_name=payload.display_name, preferred_language=payload.preferred_language)
    return {"access_token": token, "token_type": "bearer", "user": user_me(db, user)}


@router.post("/login")
def login(payload: LoginIn, db: Session = Depends(get_db)):
    user, token = auth_service.authenticate(db, email=str(payload.email), password=payload.password)
    return {"access_token": token, "token_type": "bearer", "user": user_me(db, user)}


@router.post("/logout")
def logout(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if credentials is not None:
        auth_service.revoke_token(db, credentials.credentials)
    return {"message": "You have been signed out."}


@router.get("/me")
def me(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return user_me(db, user)


@router.post("/forgot-password")
def forgot_password(payload: ForgotPasswordIn, db: Session = Depends(get_db)):
    token = auth_service.forgot_password(db, str(payload.email))
    body = {"message": "If an account exists for that email, a reset link has been prepared."}
    if token:
        body["reset_token"] = token
        body["reset_url"] = f"/reset-password?token={token}"
    return body


@router.post("/reset-password")
def reset_password(payload: ResetPasswordIn, db: Session = Depends(get_db)):
    auth_service.reset_password(db, payload.token, payload.new_password)
    return {"message": "Your password has been updated. You can sign in now."}
